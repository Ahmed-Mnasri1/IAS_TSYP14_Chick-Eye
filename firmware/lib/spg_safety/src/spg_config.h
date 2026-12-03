// Safety configuration and age curve. Port of edge/spg/config.py (AgeCurve) and the subset of
// config/safety.yaml + timing the controller uses. Filled from JSON (spg_config.cpp).
#pragma once

#include <string>
#include <vector>

namespace spg {

struct AgeTarget {
    double day = 0, target_c = 0, band_low_c = 0, band_high_c = 0, rh_min = 0, rh_max = 0,
           min_vent_pct = 0, max_fan_pct = 0;
    double t_low() const { return target_c - band_low_c; }
    double t_high() const { return target_c + band_high_c; }
};

class AgeCurve {
public:
    std::vector<AgeTarget> points;   // .day = point day, increasing
    // Same arithmetic as AgeCurve.at() in Python: clamp outside, linear inside.
    AgeTarget at(double day) const;
};

struct SafetyConfig {
    // sensors
    double t_lo = -10, t_hi = 60, rh_lo = 1, rh_hi = 100;
    double stale_after_s = 60, stuck_after_s = 900, max_rate_c_per_min = 3, max_disagreement_c = 2,
           degraded_alarm_delay_s = 60;
    // limits
    double cold_lockout_margin_c = 1;
    bool cold_lockout_applies_to_manual = true;
    double cold_emergency_margin_c = 4, heat_emergency_margin_c = 5, absolute_max_air_c = 35,
           slew_pct_per_min = 30;
    // fallback thermostat
    int return_after_good_cmds = 2;
    std::vector<double> fb_on_above_c;   // per stage step
    double fb_hysteresis_c = 1;
    std::vector<double> fb_stage_pct;    // < 0 means "minimum ventilation" (null in YAML)
    // fan monitor
    double running_min_pct = 5, rpm_per_pct = 30, min_rpm_ratio = 0.4, min_rpm = 60, fault_delay_s = 20,
           stuck_on_rpm = 450;
    // power
    double loss_debounce_s = 2;
    bool has_battery_cfg = false;   // power.battery present in safety.yaml
    double batt_low_v = 11.1, batt_critical_v = 10.5, batt_supply_lost_below_v = 6, batt_clear_margin_v = 0.3,
           batt_debounce_s = 30, batt_lo_v = 0, batt_hi_v = 20;
    // sms
    std::vector<std::string> sms_alarm_types;
    double sms_if_unacked_after_s = 120, sms_if_app_unreachable_after_s = 30, sms_repeat_s = 1800,
           sms_edge_timeout_s = 90, sms_unavailable_alarm_after_s = 60;
    // the Pi keeps reporting no internet this long -> internet_lost, texted at once (the app is cut off)
    double sms_internet_lost_after_s = 60;
    std::vector<std::string> sms_recipients;
    // KPI probes (DS18B20, proposed D8)
    double probe_lo_c = -40, probe_hi_c = 80;
    // timing
    double agent_command_ttl_s = 120;
};

// Parse {"safety": {...safety.yaml...}, "agent_command_ttl_s": x, "age_curve": [ {...}, ... ]}.
// Numbers may be JSON numbers or hex-float strings ("0x1.8p+3", exact). Returns false + err on error.
bool parse_config(const char* json, SafetyConfig& cfg, AgeCurve& curve, std::string& err);

// International phone number: "+", then 8 to 15 digits, the first not 0.
bool is_e164(const std::string& number);

// Replace cfg.sms_recipients with the real numbers of the git-ignored spg_secrets_local.h (a JSON
// array of 1 to 5 distinct E.164 numbers, generated from config/secrets.local.yaml). On any error
// returns false + err and leaves cfg unchanged.
bool set_sms_recipients(const char* json_array, SafetyConfig& cfg, std::string& err);

}  // namespace spg
