#include "status_screen.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace spg {

namespace {

std::string fmt(const char* f, double v) {
    char b[32];
    std::snprintf(b, sizeof b, f, v);
    return b;
}

bool has(const Outputs& o, const char* name) {
    return std::find(o.active_alarms.begin(), o.active_alarms.end(), name) != o.active_alarms.end();
}

std::string temp(const std::optional<double>& t) { return t ? fmt("%.1fC", *t) : "--.-C"; }
std::string pct(double p) { return fmt("%.0f%%", p); }

std::string ago(double s) {
    if (s < 60) return fmt("%.0fs", s);
    if (s < 3600) return fmt("%.0fm", std::floor(s / 60));
    return fmt("%.0fh", std::floor(s / 3600));
}

}  // namespace

std::string fit_line(const std::string& s) {
    std::string r = s.substr(0, kLcdCols);
    for (char& c : r)
        if (static_cast<unsigned char>(c) < 0x20 || static_cast<unsigned char>(c) > 0x7E) c = '?';
    r.resize(kLcdCols, ' ');
    return r;
}

void StatusScreen::on_tick(const Outputs& o, double now) {
    for (const auto& s : o.sms)
        if (s.ok) last_sms_ = now;
}

std::string StatusScreen::sms_state(const Outputs& o, const ScreenExtras& x, double now) const {
    if (!x.sms_enabled) return "SMS DISABLED";
    if (has(o, "sms_unavailable")) return "SMS unavailable";
    if (last_sms_) return "SMS ok  sent " + ago(now - *last_sms_);
    return "SMS ok";
}

ScreenLines StatusScreen::page(int n, const Outputs& o, const ScreenExtras& x, double now) const {
    switch (n) {
        case 0: {   // climate
            std::string rh = o.rh ? fmt("%.0f%%", *o.rh) : "--%";
            std::string day = x.time_synced ? fmt("D%02.0f", std::floor(o.age_days)) : "D??";
            std::string l2 = o.sensor_status == "failed" ? "Probe FAILED"
                             : o.sensor_status == "degraded" ? "Probe degraded"
                                                             : "Set " + fmt("%.1fC", o.target.target_c);
            return {fit_line("T " + temp(o.t_air) + "  RH " + rh + "  " + day),
                    fit_line(l2 + "  " + mode_name(o.mode))};
        }
        case 1: {   // fan
            std::string rpm = o.rpm ? fmt("%.0f rpm", *o.rpm) : "no tach";
            std::string tach = !o.rpm ? "" : has(o, "fan_stopped") ? "tach LOW" : "tach ok";
            return {fit_line("Fan " + pct(o.fan_pct) + "   " + rpm),
                    fit_line("Min " + pct(o.target.min_vent_pct) + "    " + tach)};
        }
        case 2: {   // battery and SMS
            std::string state = has(o, "battery_critical") ? "CRITICAL"
                                : has(o, "battery_low")     ? "LOW"
                                : has(o, "power_loss")      ? "12V LOST"
                                                            : "ok";
            std::string v = o.battery_v ? fmt("%.1fV", *o.battery_v) : "--.-V";
            return {fit_line("Batt " + v + "   " + state), fit_line(sms_state(o, x, now))};
        }
        default: {   // link
            size_t n_alarms = o.active_alarms.size();
            return {fit_line(o.edge_link ? "Pi link ok" : "Pi link LOST"),
                    fit_line(n_alarms ? "Alarms: " + std::to_string(n_alarms) : "Alarms: none")};
        }
    }
}

ScreenLines StatusScreen::alarm_page(const std::string& name, const Outputs& o, const ScreenExtras& x,
                                     double now) const {
    std::string l2;
    if (name == "battery_low" || name == "battery_critical" || name == "power_loss")
        l2 = "Batt " + (o.battery_v ? fmt("%.1fV", *o.battery_v) : std::string("--.-V")) + "  " +
             (x.sms_enabled ? "SMS on" : "SMS off");
    else if (name == "fan_stopped" || name == "fan_stuck_on")
        l2 = "Fan " + pct(o.fan_pct) + "  " + (o.rpm ? fmt("%.0f rpm", *o.rpm) : std::string("no tach"));
    else if (name.rfind("sensor_", 0) == 0)
        l2 = "Probe " + o.sensor_status;
    else if (name == "edge_silent" || name == "edge_down")
        l2 = "Pi link LOST";
    else if (name == "sms_unavailable")
        l2 = sms_state(o, x, now);
    else if (name == "internet_lost")
        l2 = std::string("No internet  ") + (x.sms_enabled ? "SMS on" : "SMS off");
    else if (name == "bird_down")
        l2 = std::string("Chick down  ") + (x.sms_enabled ? "SMS on" : "SMS off");
    else
        l2 = "T " + temp(o.t_air) + "   Fan " + pct(o.fan_pct);
    return {fit_line("!! " + name), fit_line(l2)};
}

ScreenLines StatusScreen::render(const Outputs* o, const ScreenExtras& x, double now) const {
    if (!o) return {fit_line("Guardian starting"), fit_line("min ventilation")};
    long slot = static_cast<long>(std::floor(std::max(0.0, now) / page_s_));
    if (!o->active_alarms.empty()) {
        const auto& a = o->active_alarms;
        return alarm_page(a[static_cast<size_t>(slot) % a.size()], *o, x, now);
    }
    return page(static_cast<int>(slot % 4), *o, x, now);
}

}  // namespace spg
