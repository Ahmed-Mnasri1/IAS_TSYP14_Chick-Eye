// Unit tests of firmware-only behaviour (not in the Python reference): boot to minimum
// ventilation, plus a few safety rules checked directly on the C++ port.
#include <unity.h>

#include <string>

#include "safety.h"
#include "spg_config_json.h"   // generated from config/*.yaml

using namespace spg;

static const char* CFG = R"({
 "safety": {
  "sensors": {"t_range_c": [-10, 60], "rh_range_pct": [1, 100], "stale_after_s": 60, "stuck_after_s": 900,
              "max_rate_c_per_min": 3.0, "max_disagreement_c": 2.0, "degraded_alarm_delay_s": 60},
  "limits": {"cold_lockout_margin_c": 1.0, "cold_lockout_applies_to_manual": true, "cold_emergency_margin_c": 4.0,
             "heat_emergency_margin_c": 5.0, "absolute_max_air_c": 35.0, "slew_pct_per_min": 30},
  "fallback": {"return_after_good_cmds": 2,
               "thermostat": {"on_above_target_c": [1.0, 2.0, 3.0, 4.0, 5.0], "hysteresis_c": 1.0,
                              "stage_pct": [null, 30, 45, 60, 80, 100]}},
  "fan_monitor": {"running_min_pct": 5, "rpm_per_pct": 30, "min_rpm_ratio": 0.4, "min_rpm": 60, "fault_delay_s": 20,
                  "stuck_on_rpm": 450},
  "power": {"loss_debounce_s": 2},
  "sms": {"alarm_types": ["fan_stopped", "power_loss", "sensor_failure", "heat_emergency", "cold_emergency", "edge_silent"],
          "if_unacked_after_s": 120, "if_app_unreachable_after_s": 30, "repeat_s": 1800, "edge_timeout_s": 90,
          "recipients": ["+21600000000"]},
  "kpi_probes": {"range_c": [-40, 80]}
 },
 "agent_command_ttl_s": 120,
 "age_curve": [
  {"day": 0, "target_c": 30, "band_low_c": 1, "band_high_c": 1, "rh_min": 60, "rh_max": 70, "min_vent_pct": 5, "max_fan_pct": 30},
  {"day": 21, "target_c": 22, "band_low_c": 1.5, "band_high_c": 2, "rh_min": 50, "rh_max": 70, "min_vent_pct": 12, "max_fan_pct": 100}
 ]})";

struct Sensor : THSensor {
    double t = 26, rh = 60;
    int n = 0;
    const char* id() const override { return "s"; }
    bool read(double& tc, double& r) override {
        tc = t + ((++n % 2) ? 0.01 : 0.0);   // tiny noise: not "stuck"
        r = rh;
        return true;
    }
};
struct Fan : Actuator {
    double pct = -1;
    void set_pct(double p) override { pct = p; }
};
struct Tach : Tachometer {
    Fan* f;
    bool stalled = false;
    bool read_rpm(double& rpm) override {
        rpm = stalled ? 0 : 30 * (f->pct < 0 ? 0 : f->pct);
        return true;
    }
};
struct Pw : PowerMonitor {
    bool mains_ok() override { return true; }
};
struct Modem : SmsModem {
    bool up = true;
    bool send(const std::string&, const std::string&) override { return up; }
    bool ready() override { return up; }
};
struct Probe : TempProbe {
    double v = 25;
    bool read_c(double& t) override {
        t = v;
        return true;
    }
};

struct Rig {
    SafetyConfig cfg;
    AgeCurve curve;
    Sensor s1, s2;
    Fan fan;
    Tach tach;
    Pw pw;
    Probe probe;
    Modem modem;
    ControllerHal hal;
    double age = 10.5;
    SafetyController* ctl = nullptr;
    Rig() {
        std::string err;
        TEST_ASSERT_TRUE_MESSAGE(parse_config(CFG, cfg, curve, err), err.c_str());
        tach.f = &fan;
        hal.sensors = {&s1, &s2};
        hal.fans = {&fan};
        hal.tach = &tach;
        hal.power = &pw;
        hal.ref_probe = &probe;
        hal.sms = &modem;
        ctl = new SafetyController(1, cfg, curve, hal, [this](double) { return age; });
    }
    ~Rig() { delete ctl; }
    void temp(double t) { s1.t = s2.t = t; }
};

void setUp() {}
void tearDown() {}

void test_age_curve_interpolates() {
    Rig r;
    const AgeTarget t = r.curve.at(10.5);
    TEST_ASSERT_DOUBLE_WITHIN(1e-12, 26.0, t.target_c);
    TEST_ASSERT_DOUBLE_WITHIN(1e-12, 8.5, t.min_vent_pct);
    TEST_ASSERT_DOUBLE_WITHIN(1e-12, 30.0, r.curve.at(-1).target_c);    // clamped
    TEST_ASSERT_DOUBLE_WITHIN(1e-12, 22.0, r.curve.at(40).target_c);
}

void test_boot_sets_minimum_ventilation_before_any_reading() {
    Rig r;
    r.ctl->boot(0);
    TEST_ASSERT_DOUBLE_WITHIN(1e-12, 8.5, r.fan.pct);                   // min vent at day 10.5
    TEST_ASSERT_EQUAL_STRING("FALLBACK", mode_name(r.ctl->mode()));     // no agent yet
}

void test_falls_back_when_agent_goes_silent() {
    Rig r;
    double now = 0;
    for (int i = 0; i < 3; ++i) {
        r.ctl->on_agent_command({1, i + 1, 40, 2, 120}, now);
        r.ctl->tick(now += 5);
    }
    TEST_ASSERT_EQUAL_STRING("AUTO", mode_name(r.ctl->mode()));
    while (now < 15 + 121) r.ctl->tick(now += 5);
    TEST_ASSERT_EQUAL_STRING("FALLBACK", mode_name(r.ctl->mode()));
}

void test_cold_lockout_also_caps_manual() {
    Rig r;
    r.temp(24.0);                                       // 2 C under the 26 C target
    r.ctl->on_manual_command(1, "MANUAL", 80.0, "ala", 0);
    Outputs o;
    for (double now = 5; now < 300; now += 5) o = r.ctl->tick(now);
    TEST_ASSERT_EQUAL_STRING("MANUAL", mode_name(o.mode));
    TEST_ASSERT_DOUBLE_WITHIN(1e-9, 8.5, o.fan_pct);
}

void test_heat_emergency_forces_full_fan() {
    Rig r;
    r.temp(32.0);                                       // target 26 + 5 = 31
    Outputs o = r.ctl->tick(5);
    TEST_ASSERT_DOUBLE_WITHIN(1e-9, 100.0, o.fan_pct);
}

void test_ds18b20_reset_value_is_rejected() {
    Rig r;
    TEST_ASSERT_TRUE(r.ctl->tick(5).t_ref.has_value());
    r.probe.v = 85.0;
    TEST_ASSERT_FALSE(r.ctl->tick(10).t_ref.has_value());
}

static bool has_alarm(const Outputs& o, const char* name) {
    for (const auto& a : o.active_alarms)
        if (a == name) return true;
    return false;
}

void test_stalled_tachometer_raises_fan_stopped() {
    Rig r;
    double now = 0;
    int seq = 0;
    Outputs o;
    auto run = [&](int ticks) {
        for (int i = 0; i < ticks; ++i) {
            r.ctl->on_agent_command({1, ++seq, 40, 2, 120}, now);
            o = r.ctl->tick(now += 5);
        }
    };
    run(24);
    TEST_ASSERT_TRUE(o.fan_running);
    TEST_ASSERT_TRUE(o.rpm.has_value());
    TEST_ASSERT_FALSE(has_alarm(o, "fan_stopped"));
    r.tach.stalled = true;
    run(2);                                             // 10 s: under the 20 s fault delay
    TEST_ASSERT_FALSE(o.fan_running);
    TEST_ASSERT_FALSE(has_alarm(o, "fan_stopped"));
    run(4);
    TEST_ASSERT_TRUE(has_alarm(o, "fan_stopped"));
}

void test_silent_edge_box_sends_an_sms_at_the_timeout() {
    Rig r;
    double now = 0;
    size_t sms = 0;
    Outputs o;
    r.ctl->on_edge_heartbeat(0, true);
    while (now < 85) {
        o = r.ctl->tick(now += 5);
        sms += o.sms.size();
    }
    TEST_ASSERT_FALSE(has_alarm(o, "edge_silent"));
    TEST_ASSERT_EQUAL(0, (int)sms);
    while (now < 100) {
        o = r.ctl->tick(now += 5);
        sms += o.sms.size();
    }
    TEST_ASSERT_TRUE(has_alarm(o, "edge_silent"));
    TEST_ASSERT_EQUAL(1, (int)sms);
    r.ctl->on_edge_heartbeat(now, true);
    o = r.ctl->tick(now += 5);
    TEST_ASSERT_FALSE(has_alarm(o, "edge_silent"));
}

void test_bad_config_is_refused() {
    SafetyConfig c;
    AgeCurve a;
    std::string err;
    TEST_ASSERT_FALSE(parse_config("{", c, a, err));
    TEST_ASSERT_FALSE(parse_config("{\"agent_command_ttl_s\": 1}", c, a, err));
}

void test_generated_farm_config_parses() {
    SafetyConfig c;
    AgeCurve a;
    std::string err;
    TEST_ASSERT_TRUE_MESSAGE(parse_config(SPG_CONFIG_JSON, c, a, err), err.c_str());
    TEST_ASSERT_TRUE(a.points.size() >= 2);
    TEST_ASSERT_EQUAL(6, (int)c.sms_alarm_types.size());
    TEST_ASSERT_DOUBLE_WITHIN(1e-12, 120.0, c.agent_command_ttl_s);
    TEST_ASSERT_DOUBLE_WITHIN(1e-12, 80.0, c.probe_hi_c);
}

void test_committed_header_holds_only_placeholder_numbers() {
    SafetyConfig c;
    AgeCurve a;
    std::string err;
    TEST_ASSERT_TRUE_MESSAGE(parse_config(SPG_CONFIG_JSON, c, a, err), err.c_str());
    TEST_ASSERT_TRUE(!c.sms_recipients.empty());
    for (const std::string& n : c.sms_recipients)
        TEST_ASSERT_EQUAL_STRING_LEN_MESSAGE("+2160000000", n.c_str(), 11, n.c_str());
}

void test_real_sms_numbers_replace_the_placeholders() {
    SafetyConfig c;
    c.sms_recipients = {"+21600000000"};
    std::string err;
    TEST_ASSERT_TRUE_MESSAGE(set_sms_recipients(R"(["+21650123456","+21698765432","+33612345678"])", c, err),
                             err.c_str());
    TEST_ASSERT_EQUAL(3, (int)c.sms_recipients.size());
    TEST_ASSERT_EQUAL_STRING("+21650123456", c.sms_recipients[0].c_str());   // list order kept
    TEST_ASSERT_EQUAL_STRING("+33612345678", c.sms_recipients[2].c_str());
}

void test_bad_sms_numbers_are_refused_and_leave_the_config_unchanged() {
    const char* bad[] = {
        "[",                                       // not JSON
        R"({"a": 1})",                             // not an array
        "[]",                                      // nobody to text
        R"(["+1","+2","+3","+4","+5","+6"])",      // too many (and too short)
        R"(["21650123456"])",                      // no +
        R"(["+216 50 123 456"])",                  // spaces
        R"(["+0216501234"])",                      // leading 0
        R"(["+2165012345678901"])",                // too long
        R"([21650123456])",                        // a number, not a string
        R"(["+21650123456","+21650123456"])",      // twice
    };
    for (const char* json : bad) {
        SafetyConfig c;
        c.sms_recipients = {"+21600000000"};
        std::string err;
        TEST_ASSERT_FALSE_MESSAGE(set_sms_recipients(json, c, err), json);
        TEST_ASSERT_FALSE(err.empty());
        TEST_ASSERT_EQUAL(1, (int)c.sms_recipients.size());
        TEST_ASSERT_EQUAL_STRING("+21600000000", c.sms_recipients[0].c_str());
    }
}

void test_unreachable_sms_raises_an_alarm_and_regulation_goes_on() {
    Rig r;
    double now = 0;
    Outputs o;
    auto run = [&](double until) {
        while (now < until) {
            r.ctl->on_edge_heartbeat(now, true);
            o = r.ctl->tick(now += 5);
        }
    };
    run(60);
    double pct = o.fan_pct;
    r.modem.up = false;                 // phone gateway unreachable, or modem not registered
    run(110);                           // 50 s down
    TEST_ASSERT_FALSE(has_alarm(o, "sms_unavailable"));
    run(130);                           // 70 s down
    TEST_ASSERT_TRUE(has_alarm(o, "sms_unavailable"));
    TEST_ASSERT_DOUBLE_WITHIN(1e-9, pct, o.fan_pct);
    r.modem.up = true;
    run(140);
    TEST_ASSERT_FALSE(has_alarm(o, "sms_unavailable"));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_age_curve_interpolates);
    RUN_TEST(test_boot_sets_minimum_ventilation_before_any_reading);
    RUN_TEST(test_falls_back_when_agent_goes_silent);
    RUN_TEST(test_cold_lockout_also_caps_manual);
    RUN_TEST(test_heat_emergency_forces_full_fan);
    RUN_TEST(test_ds18b20_reset_value_is_rejected);
    RUN_TEST(test_stalled_tachometer_raises_fan_stopped);
    RUN_TEST(test_silent_edge_box_sends_an_sms_at_the_timeout);
    RUN_TEST(test_bad_config_is_refused);
    RUN_TEST(test_generated_farm_config_parses);
    RUN_TEST(test_unreachable_sms_raises_an_alarm_and_regulation_goes_on);
    RUN_TEST(test_committed_header_holds_only_placeholder_numbers);
    RUN_TEST(test_real_sms_numbers_replace_the_placeholders);
    RUN_TEST(test_bad_sms_numbers_are_refused_and_leave_the_config_unchanged);
    return UNITY_END();
}
