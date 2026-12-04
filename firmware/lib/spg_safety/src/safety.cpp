// Port of edge/spg/controller/safety.py. Keep the order of operations identical: the native
// tests replay the Python reference tick by tick and must agree exactly.
#include "safety.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace spg {

static double clampd(double x, double lo, double hi) { return std::max(lo, std::min(hi, x)); }

static std::string fmt(const char* f, double v) {
    char b[32];
    std::snprintf(b, sizeof b, f, v);
    return b;
}

const char* mode_name(Mode m) {
    switch (m) {
        case Mode::AUTO: return "AUTO";
        case Mode::MANUAL: return "MANUAL";
        default: return "FALLBACK";
    }
}

// ---------------------------------------------------------------------------- SensorValidator
void SensorValidator::update(bool ok, double rt, double rrh, double now) {
    if (!ok) {
        last_fault = "no_reading";
        return;
    }
    std::string f;
    if (!(c_.t_lo <= rt && rt <= c_.t_hi && c_.rh_lo <= rrh && rrh <= c_.rh_hi)) {
        f = "out_of_range";
    } else if (last_ok_ts && now > *last_ok_ts) {
        // against the last *accepted* value (see safety.py)
        double rate = std::fabs(rt - t) / ((now - *last_ok_ts) / 60.0);
        if (rate > c_.max_rate_c_per_min) f = "implausible_jump";
    }
    if (!has_raw_ || rt != raw_t_ || rrh != raw_rh_) {
        unchanged_since_ = now;
    } else if (f.empty() && now - unchanged_since_.value_or(now) >= c_.stuck_after_s) {
        f = "stuck";
    }
    has_raw_ = true;
    raw_t_ = rt;
    raw_rh_ = rrh;
    last_fault = f;
    if (f.empty()) {
        t = rt;
        rh = rrh;
        last_ok_ts = now;
    }
}

bool SensorValidator::valid(double now) const {
    if (!last_ok_ts || now - *last_ok_ts > c_.stale_after_s) return false;
    return last_fault != "stuck";
}

std::string SensorValidator::fault(double now) const {
    if (valid(now)) return last_fault;
    return last_fault.empty() ? "stale" : last_fault;
}

// ---------------------------------------------------------------------------- SafetyController
SafetyController::SafetyController(int zone, const SafetyConfig& cfg, const AgeCurve& curve, ControllerHal& hal,
                                   std::function<double(double)> age_of)
    : zone_(zone), c_(cfg), curve_(curve), hal_(hal), age_of_(std::move(age_of)) {
    for (THSensor* s : hal_.sensors) validators_.emplace_back(s->id(), c_);
}

void SafetyController::boot(double now) {
    double pct = curve_.at(age_of_(now)).min_vent_pct;
    for (Actuator* f : hal_.fans) f->set_pct(pct);
    applied_pct_ = pct;
}

void SafetyController::on_agent_command(const AgentCommand& cmd, double now) {
    last_edge_ts_ = now;
    if (cmd.zone != zone_) return;
    if (agent_cmd_ && cmd.seq <= agent_cmd_->seq) return;   // stale or replayed
    agent_cmd_ = cmd;
    agent_received_at_ = now;
    if (mode_ == Mode::FALLBACK) ++good_cmds_;
}

void SafetyController::on_manual_command(int zone, const std::string& mode, std::optional<double> fan_pct,
                                         const std::string& user, double now) {
    last_edge_ts_ = now;
    if (zone != zone_) return;
    if (mode == "MANUAL" && fan_pct) {
        mode_ = Mode::MANUAL;
        manual_pct_ = *fan_pct;
        manual_user_ = user;
        set_alarm("manual_override", true, now, "manual " + fmt("%.0f", *manual_pct_) + " % by " + user);
    } else if (mode == "AUTO" && mode_ == Mode::MANUAL) {
        manual_pct_.reset();
        mode_ = agent_fresh(now) ? Mode::AUTO : Mode::FALLBACK;
        good_cmds_ = 0;
        set_alarm("manual_override", false, now, "back to automatic by " + user);
    }
}

void SafetyController::on_edge_heartbeat(double now, bool cloud_ok, bool bird_down) {
    bird_down_ = bird_down;
    last_edge_ts_ = now;
    cloud_ok_ = cloud_ok;
    if (cloud_ok) cloud_down_since_.reset();
    else if (!cloud_down_since_) cloud_down_since_ = now;
}

void SafetyController::on_alarm_ack(const std::string& type) {
    auto it = alarms_.find(type);
    if (it != alarms_.end() && it->second.active) it->second.acked = true;
}

Outputs SafetyController::tick(double now) {
    if (!boot_ts_) boot_ts_ = now;
    std::optional<double> dt;
    if (last_tick_) dt = now - *last_tick_;
    last_tick_ = now;
    const AgeTarget tgt = curve_.at(age_of_(now));
    Outputs o;
    o.age_days = age_of_(now);
    o.target = tgt;

    // 1. sensors
    for (size_t i = 0; i < validators_.size(); ++i) {
        double t = 0, rh = 0;
        bool ok = hal_.sensors[i]->read(t, rh);
        validators_[i].update(ok, t, rh, now);
    }
    std::vector<const SensorValidator*> valid;
    for (const auto& v : validators_)
        if (v.valid(now)) valid.push_back(&v);
    std::optional<double> t_air, rh;
    std::string status;
    double spread = 0;
    if (valid.empty()) {
        status = "failed";
    } else {
        double st = 0, srh = 0;
        for (auto* v : valid) st += v->t;
        for (auto* v : valid) srh += v->rh;
        t_air = st / valid.size();
        rh = srh / valid.size();
        double mx = valid[0]->t, mn = valid[0]->t;
        for (auto* v : valid) {
            mx = std::max(mx, v->t);
            mn = std::min(mn, v->t);
        }
        spread = mx - mn;
        bool degraded = valid.size() < validators_.size() || spread > c_.max_disagreement_c;
        for (auto* v : valid)
            if (v->last_fault == "out_of_range" || v->last_fault == "implausible_jump") degraded = true;
        status = degraded ? "degraded" : "ok";
    }
    std::string detail = sensor_detail(now);
    if (!valid.empty() && status == "degraded" && valid.size() > 1)
        detail += " (probes " + fmt("%.1f", spread) + " C apart)";
    set_alarm("sensor_failure", status == "failed", now, detail);
    if (status == "degraded") {
        if (!degraded_since_) degraded_since_ = now;
    } else {
        degraded_since_.reset();
    }
    set_alarm("sensor_degraded", degraded_since_ && now - *degraded_since_ >= c_.degraded_alarm_delay_s, now, detail);

    // 2. mode -> requested %
    std::vector<std::string>& ovr = o.overrides;
    if (mode_ != Mode::MANUAL) {
        bool fresh = agent_fresh(now);
        if (mode_ == Mode::AUTO && !fresh) {
            mode_ = Mode::FALLBACK;
            good_cmds_ = 0;
        } else if (mode_ == Mode::FALLBACK && fresh && good_cmds_ >= c_.return_after_good_cmds) {
            mode_ = Mode::AUTO;
        }
    }
    bool in_fb_alarm = mode_ == Mode::FALLBACK && now - *boot_ts_ > c_.agent_command_ttl_s &&
                       !alarm_active("sensor_failure");
    set_alarm("fallback_mode", in_fb_alarm, now, "agent silent: plain thermostat in charge");

    double requested;
    if (mode_ == Mode::MANUAL) {
        requested = *manual_pct_;
    } else if (status == "failed") {
        requested = std::max(tgt.min_vent_pct, applied_pct_ ? *applied_pct_ : tgt.min_vent_pct);
        ovr.push_back("NO_SENSOR_HOLD");
    } else if (mode_ == Mode::AUTO) {
        requested = agent_cmd_->fan_pct;
    } else {
        requested = thermostat(*t_air, tgt);
    }

    // 3. hard limits
    double pct = requested;
    if (pct < tgt.min_vent_pct) {
        pct = tgt.min_vent_pct;
        ovr.push_back("CLAMP_MIN_VENT");
    }
    if (pct > tgt.max_fan_pct) {
        pct = tgt.max_fan_pct;
        ovr.push_back("CLAMP_MAX_FAN");
    }
    bool heat_emergency = false;
    if (t_air) {
        double ta = *t_air;
        bool cold_lock = ta < tgt.target_c - c_.cold_lockout_margin_c;
        if (cold_lock && (mode_ != Mode::MANUAL || c_.cold_lockout_applies_to_manual)) {
            if (pct > tgt.min_vent_pct) {
                pct = tgt.min_vent_pct;
                ovr.push_back("COLD_LOCKOUT");
            }
        }
        heat_emergency = hysteretic(
            "heat_emergency",
            ta > tgt.target_c + c_.heat_emergency_margin_c || ta > c_.absolute_max_air_c,
            ta < std::min(tgt.target_c + c_.heat_emergency_margin_c, c_.absolute_max_air_c) - 1.0);
        set_alarm("heat_emergency", heat_emergency, now,
                  "air " + fmt("%.1f", ta) + " C, target " + fmt("%.1f", tgt.target_c) + " C");
        bool cold_emergency = hysteretic("cold_emergency", ta < tgt.target_c - c_.cold_emergency_margin_c,
                                         ta > tgt.target_c - c_.cold_emergency_margin_c + 1.0);
        set_alarm("cold_emergency", cold_emergency, now,
                  "air " + fmt("%.1f", ta) + " C, target " + fmt("%.1f", tgt.target_c) +
                      " C: fans at minimum; heating is outside this system, check the farm's heating");
        if (heat_emergency) {
            pct = 100.0;
            ovr.push_back("HEAT_EMERGENCY");
        }
    }
    if (dt && applied_pct_ && !heat_emergency) {
        double max_delta = c_.slew_pct_per_min * *dt / 60.0;
        if (std::fabs(pct - *applied_pct_) > max_delta) {
            pct = *applied_pct_ + clampd(pct - *applied_pct_, -max_delta, max_delta);
            ovr.push_back("SLEW_LIMIT");
        }
    }
    pct = clampd(pct, 0.0, 100.0);

    // 4. actuate and supervise
    for (Actuator* f : hal_.fans) f->set_pct(pct);
    applied_pct_ = pct;
    // No mains sense fitted: mains_ok is null (unknown), never a power_loss from the mains.
    std::optional<bool> mains_ok;
    if (hal_.power) mains_ok = hal_.power->mains_ok();
    std::optional<double> batt = battery_v();
    std::optional<double> rpm;
    double measured_rpm = 0;
    if (hal_.tach && hal_.tach->read_rpm(measured_rpm)) rpm = measured_rpm;
    o.fan_running = supervise_fan(pct, rpm, mains_ok, batt, now);
    supervise_battery(batt, now);
    supervise_edge(mains_ok.value_or(true), now);
    supervise_sms(now);
    supervise_internet(now);
    supervise_bird(now);

    // 5. SMS for critical alarms
    o.sms = send_sms(now, t_air, rh);

    o.mode = mode_;
    o.requested_pct = clampd(requested, 0, 100);
    o.fan_pct = pct;
    o.t_air = t_air;
    o.rh = rh;
    o.rpm = rpm;
    o.sensor_status = status;
    o.mains_ok = mains_ok;
    o.battery_v = batt;
    o.edge_link = last_edge_ts_ && now - *last_edge_ts_ <= c_.sms_edge_timeout_s;
    o.t_ref = probe(hal_.ref_probe);
    o.t_out = probe(hal_.outdoor_probe);
    for (const auto& kv : alarms_)
        if (kv.second.active) o.active_alarms.push_back(kv.first);   // std::map: already sorted
    o.alarms.swap(out_alarms_);
    return o;
}

// ---------------------------------------------------------------------------- helpers
bool SafetyController::agent_fresh(double now) const {
    return agent_cmd_ && now - agent_received_at_ <= std::min(agent_cmd_->ttl_s, c_.agent_command_ttl_s);
}

double SafetyController::thermostat(double t_air, const AgeTarget& tgt) {
    const auto& on = c_.fb_on_above_c;
    double e = t_air - tgt.target_c;
    while (fb_stage_ < on.size() && e > on[fb_stage_]) ++fb_stage_;
    while (fb_stage_ > 0 && e < on[fb_stage_ - 1] - c_.fb_hysteresis_c) --fb_stage_;
    double p = c_.fb_stage_pct[fb_stage_];
    return p < 0 ? tgt.min_vent_pct : std::max(p, tgt.min_vent_pct);
}

bool SafetyController::alarm_active(const std::string& name) const {
    auto it = alarms_.find(name);
    return it != alarms_.end() && it->second.active;
}

bool SafetyController::hysteretic(const std::string& name, bool set_cond, bool reset_cond) const {
    bool active = alarm_active(name);
    if (!active && set_cond) return true;
    if (active && reset_cond) return false;
    return active;
}

std::optional<double> SafetyController::battery_v() {
    double v = 0;
    if (!hal_.battery || !hal_.battery->read_v(v)) return std::nullopt;
    if (v < c_.batt_lo_v || v > c_.batt_hi_v) return std::nullopt;
    return v;
}

bool SafetyController::supervise_fan(double pct, std::optional<double> rpm, std::optional<bool> mains_ok,
                                     std::optional<double> battery_v, double now) {
    // power: the mains (if a mains sense is fitted) or the 12 V battery line (if its voltage is measured)
    bool mains_lost = mains_ok.has_value() && !*mains_ok;
    bool supply_lost = c_.has_battery_cfg && battery_v && *battery_v < c_.batt_supply_lost_below_v;
    if (mains_lost || supply_lost) {
        if (!mains_bad_since_) mains_bad_since_ = now;
    } else {
        mains_bad_since_.reset();
    }
    bool power_loss = mains_bad_since_ && now - *mains_bad_since_ >= c_.loss_debounce_s;
    std::string what = mains_lost ? "mains lost" : "12 V supply lost (battery, BMS or fuse)";
    set_alarm("power_loss", power_loss, now, power_loss ? what + ": fans cannot run" : "power back");

    if (!hal_.tach) {
        // 2-wire fan, no tachometer: its speed cannot be checked. It counts as running when commanded
        // on, and fan_stopped / fan_stuck_on can never be raised. (Same rule as safety.py.)
        fan_low_since_.reset();
        fan_on_since_.reset();
        set_alarm("fan_stopped", false, now, "no tachometer fitted");
        set_alarm("fan_stuck_on", false, now, "no tachometer fitted");
        return pct >= c_.running_min_pct && !power_loss;
    }
    double expected = c_.rpm_per_pct * pct;
    bool running = rpm && *rpm >= c_.min_rpm_ratio * expected && *rpm >= c_.min_rpm;
    if (pct >= c_.running_min_pct && !running && !power_loss) {
        if (!fan_low_since_) fan_low_since_ = now;
    } else {
        fan_low_since_.reset();
    }
    bool stopped = fan_low_since_ && now - *fan_low_since_ >= c_.fault_delay_s;
    set_alarm("fan_stopped", stopped, now,
              "fan commanded " + fmt("%.0f", pct) + " % but tachometer reads " + (rpm ? fmt("%.0f", *rpm) : "n/a") + " rpm");
    if (pct < c_.running_min_pct && rpm && *rpm > c_.stuck_on_rpm) {
        if (!fan_on_since_) fan_on_since_ = now;
    } else {
        fan_on_since_.reset();
    }
    set_alarm("fan_stuck_on", fan_on_since_ && now - *fan_on_since_ >= c_.fault_delay_s, now,
              "fan turns while commanded off");
    return running;
}

// The 3S pack's own BMS cuts off far too late (about 2.5-3.0 V per cell) and then everything stops
// without a word: warn while there is still time to recharge or swap it.
void SafetyController::supervise_battery(std::optional<double> v, double now) {
    if (!v || !c_.has_battery_cfg || *v < c_.batt_supply_lost_below_v) return;
    const std::pair<const char*, double> levels[] = {{"battery_critical", c_.batt_critical_v},
                                                     {"battery_low", c_.batt_low_v}};
    for (const auto& lv : levels) {
        std::string name = lv.first;
        double limit = lv.second;
        if (*v < limit) {
            if (!batt_low_since_.count(name)) batt_low_since_[name] = now;
        } else {
            batt_low_since_.erase(name);
        }
        bool active = alarm_active(name);
        if (!active) {
            auto it = batt_low_since_.find(name);
            active = it != batt_low_since_.end() && now - it->second >= c_.batt_debounce_s;
        } else if (*v > limit + c_.batt_clear_margin_v) {
            active = false;
        }
        set_alarm(name, active, now,
                  active ? "battery " + fmt("%.2f", *v) + " V (limit " + fmt("%.1f", limit) + " V): recharge it"
                         : "battery " + fmt("%.2f", *v) + " V");
    }
}

// A power cut stops the Pi too, and already has its own alarm: the wait starts again when the
// mains return, which also leaves the Pi time to boot.
void SafetyController::supervise_edge(bool mains_ok, double now) {
    if (!mains_ok) mains_off_at_ = now;
    double heard = *boot_ts_;
    if (last_edge_ts_) heard = std::max(heard, *last_edge_ts_);
    if (mains_off_at_) heard = std::max(heard, *mains_off_at_);
    double silent = now - heard;
    bool active = silent > c_.sms_edge_timeout_s;
    set_alarm("edge_silent", active, now, active ? "no message from the edge box for " + fmt("%.0f", silent) + " s" : "edge box back");
}

// No SMS can leave. The safety loop goes on; the edge pushes this alarm to the app.
void SafetyController::supervise_sms(double now) {
    if (!hal_.sms || hal_.sms->ready()) sms_down_since_.reset();
    else if (!sms_down_since_) sms_down_since_ = now;
    double down = sms_down_since_ ? now - *sms_down_since_ : 0.0;
    bool active = sms_down_since_ && down >= c_.sms_unavailable_alarm_after_s;
    set_alarm("sms_unavailable", active, now, active ? "no SMS can be sent for " + fmt("%.0f", down) + " s" : "SMS available again");
}

// The Pi is alive but reports that the cloud cannot be reached: the farmer's app sees nothing any
// more, so the ESP32 tells the farmer by SMS (it reaches the phone gateway without internet). A
// silent Pi is edge_silent instead.
void SafetyController::supervise_internet(double now) {
    bool edge_alive = last_edge_ts_ && now - *last_edge_ts_ <= c_.sms_edge_timeout_s;
    double down = cloud_down_since_ ? now - *cloud_down_since_ : 0.0;
    bool active = edge_alive && cloud_down_since_ && down >= c_.sms_internet_lost_after_s;
    set_alarm("internet_lost", active, now,
              active ? "farm box offline for " + fmt("%.0f", down) + " s, the app cannot be reached: alerts come by SMS"
                     : "internet back, the app is reachable again");
}

// The camera saw a chick down (flipped) and the farmer has not acknowledged it in the app: the edge says
// so in its heartbeat. Texted like any SMS alarm: at once if listed and the app is unreachable after
// if_app_unreachable_after_s, otherwise after if_unacked_after_s. Acknowledged in the app = flag cleared.
void SafetyController::supervise_bird(double now) {
    bool edge_alive = last_edge_ts_ && now - *last_edge_ts_ <= c_.sms_edge_timeout_s;
    set_alarm("bird_down", bird_down_ && edge_alive, now,
              bird_down_ ? "chick down (flipped) seen by the camera, check the pen" : "chick alert acknowledged");
}

void SafetyController::set_alarm(const std::string& name, bool active, double now, const std::string& detail) {
    Alarm& a = alarms_[name];
    if (active == a.active) return;
    a.active = active;
    a.detail = detail;
    if (active) {
        a.since = now;
        a.acked = false;
        a.last_sms.reset();
        a.last_sms_ok = true;
    }
    out_alarms_.push_back({name, active, detail, now});
}

std::string SafetyController::sensor_detail(double now) const {
    std::string s;
    for (size_t i = 0; i < validators_.size(); ++i) {
        if (i) s += ", ";
        std::string f = validators_[i].fault(now);
        s += validators_[i].id + ":" + (f.empty() ? "ok" : f);
    }
    return s;
}

std::vector<SmsSent> SafetyController::send_sms(double now, std::optional<double> t_air, std::optional<double> rh) {
    std::vector<SmsSent> sent;
    bool edge_down = !last_edge_ts_ || now - *last_edge_ts_ > c_.sms_edge_timeout_s;
    bool app_unreachable = edge_down || !cloud_ok_;
    for (const std::string& name : c_.sms_alarm_types) {
        auto it = alarms_.find(name);
        if (it == alarms_.end() || !it->second.active || it->second.acked) continue;
        Alarm& a = it->second;
        double age = now - a.since;
        // edge_silent and internet_lost have already waited their delay, and nobody can acknowledge
        // them in the app, which is exactly what they report
        bool due = name == "edge_silent" || name == "internet_lost" || age >= c_.sms_if_unacked_after_s ||
                   (app_unreachable && age >= c_.sms_if_app_unreachable_after_s);
        // a failed attempt (phone gateway not reachable yet) is retried soon, not after repeat_s
        double wait = a.last_sms_ok ? c_.sms_repeat_s : kSmsRetryS;
        if (!due || (a.last_sms && now - *a.last_sms < wait)) continue;
        std::string text = "SPG zone " + std::to_string(zone_) + " CRITICAL " + name + ": " + a.detail +
                           ". T=" + (t_air ? fmt("%.1f", *t_air) + "C" : "n/a") +
                           " RH=" + (rh ? fmt("%.0f", *rh) + "%" : "n/a");
        const char* reason = edge_down ? "edge_down" : (!cloud_ok_ ? "no_internet" : "unacked");
        bool any_ok = false;
        for (const std::string& to : c_.sms_recipients) {
            bool ok = hal_.sms && hal_.sms->send(to, text);
            any_ok = any_ok || ok;
            sent.push_back({to, name, text, reason, ok, now});
        }
        a.last_sms = now;
        a.last_sms_ok = any_ok;
    }
    return sent;
}

std::optional<double> SafetyController::probe(TempProbe* p) {
    if (!p) return std::nullopt;
    double v = 0;
    // a DS18B20 reads exactly 85.0 C after a power-on reset or a failed conversion
    if (!p->read_c(v) || v == 85.0 || !(c_.probe_lo_c <= v && v <= c_.probe_hi_c)) return std::nullopt;
    return v;
}

}  // namespace spg
