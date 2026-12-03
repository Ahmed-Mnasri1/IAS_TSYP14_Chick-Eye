#include "spg_config.h"

#include <ArduinoJson.h>

#include <cstdlib>

#include "spg_json.h"

namespace spg {

AgeTarget AgeCurve::at(double day) const {
    AgeTarget t;
    if (points.empty()) return t;
    const AgeTarget* src = nullptr;
    if (day <= points.front().day) src = &points.front();
    else if (day >= points.back().day) src = &points.back();
    if (src) {
        t = *src;
        t.day = day;
        return t;
    }
    for (size_t i = 0; i + 1 < points.size(); ++i) {
        const AgeTarget& a = points[i];
        const AgeTarget& b = points[i + 1];
        if (a.day <= day && day <= b.day) {
            double w = (day - a.day) / (b.day - a.day);
            t.day = day;
            t.target_c = a.target_c + w * (b.target_c - a.target_c);
            t.band_low_c = a.band_low_c + w * (b.band_low_c - a.band_low_c);
            t.band_high_c = a.band_high_c + w * (b.band_high_c - a.band_high_c);
            t.rh_min = a.rh_min + w * (b.rh_min - a.rh_min);
            t.rh_max = a.rh_max + w * (b.rh_max - a.rh_max);
            t.min_vent_pct = a.min_vent_pct + w * (b.min_vent_pct - a.min_vent_pct);
            t.max_fan_pct = a.max_fan_pct + w * (b.max_fan_pct - a.max_fan_pct);
            return t;
        }
    }
    return t;  // unreachable with increasing days
}

bool parse_config(const char* json, SafetyConfig& c, AgeCurve& curve, std::string& err) {
    JsonDocument doc;
    DeserializationError e = deserializeJson(doc, json);
    if (e) {
        err = std::string("config JSON: ") + e.c_str();
        return false;
    }
    JsonVariantConst s = doc["safety"];
    if (s.isNull()) {
        err = "config: no 'safety'";
        return false;
    }
    JsonVariantConst se = s["sensors"];
    c.t_lo = num(se["t_range_c"][0]);
    c.t_hi = num(se["t_range_c"][1]);
    c.rh_lo = num(se["rh_range_pct"][0]);
    c.rh_hi = num(se["rh_range_pct"][1]);
    c.stale_after_s = num(se["stale_after_s"]);
    c.stuck_after_s = num(se["stuck_after_s"]);
    c.max_rate_c_per_min = num(se["max_rate_c_per_min"]);
    c.max_disagreement_c = num(se["max_disagreement_c"]);
    c.degraded_alarm_delay_s = num(se["degraded_alarm_delay_s"]);

    JsonVariantConst li = s["limits"];
    c.cold_lockout_margin_c = num(li["cold_lockout_margin_c"]);
    c.cold_lockout_applies_to_manual = li["cold_lockout_applies_to_manual"].as<bool>();
    c.cold_emergency_margin_c = num(li["cold_emergency_margin_c"]);
    c.heat_emergency_margin_c = num(li["heat_emergency_margin_c"]);
    c.absolute_max_air_c = num(li["absolute_max_air_c"]);
    c.slew_pct_per_min = num(li["slew_pct_per_min"]);

    JsonVariantConst fb = s["fallback"];
    c.return_after_good_cmds = fb["return_after_good_cmds"].as<int>();
    c.fb_on_above_c.clear();
    for (JsonVariantConst v : fb["thermostat"]["on_above_target_c"].as<JsonArrayConst>()) c.fb_on_above_c.push_back(num(v));
    c.fb_hysteresis_c = num(fb["thermostat"]["hysteresis_c"]);
    c.fb_stage_pct.clear();
    for (JsonVariantConst v : fb["thermostat"]["stage_pct"].as<JsonArrayConst>())
        c.fb_stage_pct.push_back(v.isNull() ? -1.0 : num(v));
    if (c.fb_stage_pct.size() != c.fb_on_above_c.size() + 1) {
        err = "config: stage_pct must have one more entry than on_above_target_c";
        return false;
    }

    JsonVariantConst fm = s["fan_monitor"];
    c.running_min_pct = num(fm["running_min_pct"]);
    c.rpm_per_pct = num(fm["rpm_per_pct"]);
    c.min_rpm = num(fm["min_rpm"]);
    c.min_rpm_ratio = num(fm["min_rpm_ratio"]);
    c.fault_delay_s = num(fm["fault_delay_s"]);
    c.stuck_on_rpm = num(fm["stuck_on_rpm"]);
    c.loss_debounce_s = num(s["power"]["loss_debounce_s"]);
    JsonVariantConst bt = s["power"]["battery"];
    c.has_battery_cfg = !bt.isNull();
    if (c.has_battery_cfg) {
        c.batt_low_v = num(bt["low_v"]);
        c.batt_critical_v = num(bt["critical_v"]);
        c.batt_supply_lost_below_v = num(bt["supply_lost_below_v"]);
        c.batt_clear_margin_v = num(bt["clear_margin_v"]);
        c.batt_debounce_s = num(bt["debounce_s"]);
        if (!bt["range_v"].isNull()) {
            c.batt_lo_v = num(bt["range_v"][0]);
            c.batt_hi_v = num(bt["range_v"][1]);
        }
    }

    JsonVariantConst sm = s["sms"];
    c.sms_alarm_types.clear();
    for (JsonVariantConst v : sm["alarm_types"].as<JsonArrayConst>()) c.sms_alarm_types.push_back(v.as<const char*>());
    c.sms_if_unacked_after_s = num(sm["if_unacked_after_s"]);
    c.sms_if_app_unreachable_after_s = num(sm["if_app_unreachable_after_s"]);
    c.sms_repeat_s = num(sm["repeat_s"]);
    c.sms_edge_timeout_s = num(sm["edge_timeout_s"]);
    if (!sm["unavailable_alarm_after_s"].isNull()) c.sms_unavailable_alarm_after_s = num(sm["unavailable_alarm_after_s"]);
    if (!sm["internet_lost_after_s"].isNull()) c.sms_internet_lost_after_s = num(sm["internet_lost_after_s"]);
    c.sms_recipients.clear();
    for (JsonVariantConst v : sm["recipients"].as<JsonArrayConst>()) c.sms_recipients.push_back(v.as<const char*>());

    JsonVariantConst kp = s["kpi_probes"]["range_c"];
    if (!kp.isNull()) {
        c.probe_lo_c = num(kp[0]);
        c.probe_hi_c = num(kp[1]);
    }
    if (!doc["agent_command_ttl_s"].isNull()) c.agent_command_ttl_s = num(doc["agent_command_ttl_s"]);

    curve.points.clear();
    for (JsonVariantConst p : doc["age_curve"].as<JsonArrayConst>()) {
        AgeTarget t;
        t.day = num(p["day"]);
        t.target_c = num(p["target_c"]);
        t.band_low_c = num(p["band_low_c"]);
        t.band_high_c = num(p["band_high_c"]);
        t.rh_min = num(p["rh_min"]);
        t.rh_max = num(p["rh_max"]);
        t.min_vent_pct = num(p["min_vent_pct"]);
        t.max_fan_pct = num(p["max_fan_pct"]);
        if (!curve.points.empty() && t.day <= curve.points.back().day) {
            err = "age_curve: days must increase";
            return false;
        }
        curve.points.push_back(t);
    }
    if (curve.points.empty()) {
        err = "age_curve: no points";
        return false;
    }
    return true;
}

bool is_e164(const std::string& n) {
    if (n.size() < 9 || n.size() > 16 || n[0] != '+' || n[1] < '1' || n[1] > '9') return false;
    for (size_t i = 2; i < n.size(); ++i)
        if (n[i] < '0' || n[i] > '9') return false;
    return true;
}

bool set_sms_recipients(const char* json_array, SafetyConfig& cfg, std::string& err) {
    constexpr size_t kMaxRecipients = 5;   // same limit as spg.config.MAX_SMS_RECIPIENTS
    JsonDocument doc;
    DeserializationError e = deserializeJson(doc, json_array);
    if (e) {
        err = std::string("SMS recipients JSON: ") + e.c_str();
        return false;
    }
    if (!doc.is<JsonArrayConst>()) {
        err = "SMS recipients: expected a JSON array";
        return false;
    }
    std::vector<std::string> out;
    for (JsonVariantConst v : doc.as<JsonArrayConst>()) {
        if (!v.is<const char*>()) {
            err = "SMS recipients: every number must be a string";
            return false;
        }
        std::string n = v.as<const char*>();
        if (!is_e164(n)) {
            err = "SMS recipients: not an international number: " + n;
            return false;
        }
        for (const std::string& seen : out)
            if (seen == n) {
                err = "SMS recipients: listed twice: " + n;
                return false;
            }
        out.push_back(n);
    }
    if (out.empty() || out.size() > kMaxRecipients) {
        err = "SMS recipients: expected 1 to 5 numbers";
        return false;
    }
    cfg.sms_recipients = out;
    return true;
}

}  // namespace spg
