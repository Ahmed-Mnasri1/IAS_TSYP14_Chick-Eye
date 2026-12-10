#include "node.h"

#include <algorithm>

#include <ArduinoJson.h>

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <set>

#include "spg_json.h"

namespace spg {

// ---------------------------------------------------------------------------- time
static long long days_from_civil(int y, unsigned m, unsigned d) {   // H. Hinnant's algorithm
    y -= m <= 2;
    const long long era = (y >= 0 ? y : y - 399) / 400;
    const unsigned yoe = static_cast<unsigned>(y - era * 400);
    const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + static_cast<long long>(doe) - 719468;
}

std::optional<double> parse_iso_utc(const std::string& s) {
    int Y, M, D, h, mi;
    double sec;
    char tail[16] = {0};
    if (std::sscanf(s.c_str(), "%4d-%2d-%2dT%2d:%2d:%lf%15s", &Y, &M, &D, &h, &mi, &sec, tail) < 6) return std::nullopt;
    std::string t(tail);
    if (!(t == "Z" || t == "+00:00" || t.empty())) return std::nullopt;   // the edge always sends UTC
    if (M < 1 || M > 12 || D < 1 || D > 31 || h > 23 || mi > 59 || sec < 0 || sec >= 61) return std::nullopt;
    return static_cast<double>(days_from_civil(Y, M, D)) * 86400.0 + h * 3600.0 + mi * 60.0 + sec;
}

std::string iso_utc(double epoch) {
    long long t = static_cast<long long>(std::floor(epoch));
    long long days = t >= 0 ? t / 86400 : (t - 86399) / 86400;
    long long rem = t - days * 86400;
    // civil_from_days
    long long z = days + 719468;
    const long long era = (z >= 0 ? z : z - 146096) / 146097;
    const unsigned doe = static_cast<unsigned>(z - era * 146097);
    const unsigned yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    long long y = static_cast<long long>(yoe) + era * 400;
    const unsigned doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    const unsigned mp = (5 * doy + 2) / 153;
    const unsigned d = doy - (153 * mp + 2) / 5 + 1;
    const unsigned m = mp + (mp < 10 ? 3 : -9);
    y += m <= 2;
    char b[32];
    std::snprintf(b, sizeof b, "%04lld-%02u-%02uT%02lld:%02lld:%02lldZ", y, m, d, rem / 3600, (rem % 3600) / 60, rem % 60);
    return b;
}

static double r2(double x) { return std::round(x * 100.0) / 100.0; }
static double r1(double x) { return std::round(x * 10.0) / 10.0; }

// ---------------------------------------------------------------------------- node
Node::Node(const NodeConfig& nc, const SafetyConfig& cfg, const AgeCurve& curve, ControllerHal& hal, Send send)
    : nc_(nc), ctl_(nc.zone, cfg, curve, hal, [this](double mono) { return age_days(mono); }), send_(std::move(send)) {}

std::optional<double> Node::wall(double mono) const {
    if (!clock_offset_) return std::nullopt;
    return mono + *clock_offset_;
}

double Node::age_days(double mono) const {
    auto w = wall(mono);
    if (!w) return 0.0;   // unknown date: day-0 targets
    return std::max(0.0, (*w - nc_.placement_epoch) / 86400.0);
}

void Node::start(double mono) {
    ctl_.boot(mono);
    send_msg("status", "{\"online\":true}");
}

void Node::send_msg(const char* leaf, const std::string& payload_json) {
    send_(encode_frame(std::string("{\"t\":\"") + leaf + "\",\"m\":" + payload_json + "}"));
}

void Node::on_line(const std::string& line, double mono) {
    std::string json;
    if (!decode_frame(line, json)) {
        ++bad_;
        return;
    }
    JsonDocument d;
    if (deserializeJson(d, json) || !d["t"].is<const char*>() || !d["m"].is<JsonObjectConst>()) {
        ++bad_;
        return;
    }
    ++ok_;
    std::string t = d["t"].as<const char*>();
    JsonVariantConst m = d["m"];
    if (t == "heartbeat") {
        if (!m["alive"].as<bool>()) return;
        if (m["ts"].is<const char*>())
            if (auto w = parse_iso_utc(m["ts"].as<const char*>())) clock_offset_ = *w - mono;
        ctl_.on_edge_heartbeat(mono, m["cloud_ok"] | true, m["bird_down"] | false);
        edge_seen_ = mono;
    } else if (t == "cmd/agent") {
        ctl_.on_agent_command({m["zone"].as<int>(), m["seq"].as<long>(), num(m["fan_pct"]), m["stage"].as<int>(),
                               num(m["ttl_s"])}, mono);
    } else if (t == "cmd/manual") {
        std::optional<double> pct;
        if (!m["fan_pct"].isNull()) pct = num(m["fan_pct"]);
        ctl_.on_manual_command(m["zone"].as<int>(), m["mode"] | "", pct, m["user"] | "", mono);
    } else if (t == "alarm_ack") {
        if (m["zone"].as<int>() == nc_.zone) ctl_.on_alarm_ack(m["type"] | "");
    } else if (t == "display") {
        double ttl = std::min(std::max(m["ttl_s"].is<double>() ? m["ttl_s"].as<double>() : 8.0, 0.0), 60.0);
        display_ = DisplayMessage{m["l1"] | "", m["l2"] | "", mono + ttl};
    }
}

void Node::loop(double mono) {
    if (last_tick_ && mono - *last_tick_ < nc_.tick_s) return;
    last_tick_ = mono;
    Outputs o = ctl_.tick(mono);
    if (!last_tel_ || mono - *last_tel_ >= nc_.telemetry_s) {
        last_tel_ = mono;
        send_msg("telemetry", telemetry_json(o, mono));
    }
    for (const auto& a : o.alarms) outbox_.push_back(a);
    bool up = edge_seen_ && mono - *edge_seen_ <= nc_.link_timeout_s;
    if (up && !link_up_) {   // edge back: re-send every active alarm not already queued
        std::set<std::string> queued;
        for (const auto& a : outbox_) queued.insert(a.type);
        for (const auto& kv : ctl_.alarms())
            if (kv.second.active && !queued.count(kv.first))
                outbox_.push_back({kv.first, true, kv.second.detail, kv.second.since});
    }
    link_up_ = up;
    if (up) {
        for (const auto& a : outbox_) send_msg("alarm", alarm_json(a, mono));
        outbox_.clear();
    }
    last = o;
}

std::string Node::alarm_json(const AlarmTransition& a, double mono) const {
    JsonDocument d;
    auto w = wall(a.ts);
    d["ts"] = iso_utc(w ? *w : a.ts);
    d["zone"] = nc_.zone;
    d["type"] = a.type;
    d["active"] = a.active;
    d["detail"] = a.detail;
    std::string s;
    serializeJson(d, s);
    return s;
}

std::string Node::telemetry_json(const Outputs& o, double mono) const {
    JsonDocument d;
    auto w = wall(mono);
    d["ts"] = iso_utc(w ? *w : mono);
    d["zone"] = nc_.zone;
    d["mode"] = mode_name(o.mode);
    d["age_days"] = std::round(o.age_days * 1000.0) / 1000.0;
    d["target_c"] = r2(o.target.target_c);
    JsonArray band = d["band_c"].to<JsonArray>();
    band.add(r2(o.target.t_low()));
    band.add(r2(o.target.t_high()));
    JsonArray rhb = d["rh_band_pct"].to<JsonArray>();
    rhb.add(r1(o.target.rh_min));
    rhb.add(r1(o.target.rh_max));
    if (o.t_air) d["t_air_c"] = r2(*o.t_air); else d["t_air_c"] = nullptr;
    if (o.rh) d["rh_pct"] = r1(*o.rh); else d["rh_pct"] = nullptr;
    if (o.t_ref) d["t_ref_c"] = r2(*o.t_ref); else d["t_ref_c"] = nullptr;
    if (o.t_out) d["t_out_c"] = r2(*o.t_out); else d["t_out_c"] = nullptr;
    d["sensor_status"] = o.sensor_status;
    d["fan_request_pct"] = r1(o.requested_pct);
    d["fan_pct"] = r1(o.fan_pct);
    if (o.rpm) d["fan_rpm"] = std::round(*o.rpm); else d["fan_rpm"] = nullptr;
    d["fan_running"] = o.fan_running;
    if (o.mains_ok) d["mains_ok"] = *o.mains_ok; else d["mains_ok"] = nullptr;
    if (o.battery_v) d["battery_v"] = r2(*o.battery_v); else d["battery_v"] = nullptr;
    d["edge_link"] = o.edge_link;
    d["time_synced"] = w.has_value();
    JsonArray ov = d["overrides"].to<JsonArray>();
    for (const auto& s : o.overrides) ov.add(s);
    JsonArray al = d["active_alarms"].to<JsonArray>();
    for (const auto& s : o.active_alarms) al.add(s);
    std::string s;
    serializeJson(d, s);
    return s;
}

}  // namespace spg
