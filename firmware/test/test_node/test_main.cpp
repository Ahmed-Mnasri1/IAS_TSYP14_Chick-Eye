// The node (everything main.cpp does except hardware): framing in/out, dispatch, ticking,
// clock sync from the heartbeat, alarm outbox while the edge is away.
#include <unity.h>

#include <ArduinoJson.h>

#include <string>
#include <vector>

#include "node.h"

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
  "sms": {"alarm_types": ["fan_stopped", "power_loss"], "if_unacked_after_s": 120, "if_app_unreachable_after_s": 30,
          "repeat_s": 1800, "edge_timeout_s": 90, "recipients": ["+21600000000"]}
 },
 "agent_command_ttl_s": 120,
 "age_curve": [
  {"day": 0, "target_c": 30, "band_low_c": 1, "band_high_c": 1, "rh_min": 60, "rh_max": 70, "min_vent_pct": 5, "max_fan_pct": 30},
  {"day": 21, "target_c": 22, "band_low_c": 1.5, "band_high_c": 2, "rh_min": 50, "rh_max": 70, "min_vent_pct": 12, "max_fan_pct": 100}
 ]})";

struct Sensor : THSensor {
    double t = 26;
    int n = 0;
    const char* id() const override { return "s"; }
    bool read(double& tc, double& rh) override {
        tc = t + ((++n % 2) ? 0.01 : 0.0);
        rh = 60;
        return true;
    }
};
struct Fan : Actuator {
    double pct = -1;
    void set_pct(double p) override { pct = p; }
};
struct Tach : Tachometer {
    Fan* f;
    bool read_rpm(double& rpm) override {
        rpm = 30 * (f->pct < 0 ? 0 : f->pct);
        return true;
    }
};
struct Pw : PowerMonitor {
    bool ok = true;
    bool mains_ok() override { return ok; }
};

// placement 2026-11-16, so 2026-11-26T12:00:00Z is day 10.5
static const double PLACEMENT = 1794787200.0;   // Python: epoch_of("2026-11-16")

struct Rig {
    SafetyConfig cfg;
    AgeCurve curve;
    Sensor s1, s2;
    Fan fan;
    Tach tach;
    Pw pw;
    ControllerHal hal;
    std::vector<std::string> sent;
    Node* node = nullptr;
    Rig() {
        std::string err;
        TEST_ASSERT_TRUE_MESSAGE(parse_config(CFG, cfg, curve, err), err.c_str());
        tach.f = &fan;
        hal.sensors = {&s1, &s2};
        hal.fans = {&fan};
        hal.tach = &tach;
        hal.power = &pw;
        NodeConfig nc;
        nc.placement_epoch = PLACEMENT;
        node = new Node(nc, cfg, curve, hal, [this](const std::string& f) { sent.push_back(f); });
    }
    ~Rig() { delete node; }
    // frames of one kind, decoded
    std::vector<JsonDocument> of(const char* leaf) {
        std::vector<JsonDocument> out;
        for (const auto& f : sent) {
            std::string j;
            TEST_ASSERT_TRUE(decode_frame(f, j));
            JsonDocument d;
            deserializeJson(d, j);
            if (std::string(d["t"].as<const char*>()) == leaf) {
                JsonDocument m;
                m.set(d["m"]);
                out.push_back(m);
            }
        }
        return out;
    }
    void rx(const std::string& leaf, const std::string& m, double mono) {
        node->on_line(encode_frame("{\"t\":\"" + leaf + "\",\"m\":" + m + "}"), mono);
    }
    void heartbeat(double mono, const char* ts = "2026-11-26T12:00:00Z") {
        rx("heartbeat", std::string("{\"ts\":\"") + ts + "\",\"alive\":true,\"cloud_ok\":true}", mono);
    }
    void run(double from, double to) {
        for (double t = from; t <= to; t += 1) node->loop(t);
    }
};

void setUp() {}
void tearDown() {}

void test_display_message_is_shown_for_its_ttl() {
    Rig r;
    r.node->start(0);
    TEST_ASSERT_FALSE(r.node->display(1).has_value());
    r.rx("display", R"({"l1":"BACKUP SERVER ON","l2":"Pi edge offline","ttl_s":6})", 10);
    auto d = r.node->display(12);
    TEST_ASSERT_TRUE(d.has_value());
    TEST_ASSERT_EQUAL_STRING("BACKUP SERVER ON", d->l1.c_str());
    TEST_ASSERT_EQUAL_STRING("Pi edge offline", d->l2.c_str());
    TEST_ASSERT_FALSE(r.node->display(16.1).has_value());          // ttl over: the usual pages again
    r.rx("display", R"({"l1":"x","l2":"y","ttl_s":9999})", 20);     // capped at 60 s
    TEST_ASSERT_FALSE(r.node->display(81).has_value());
    TEST_ASSERT_EQUAL(0, (int)r.node->frames_bad());
}

void test_iso_round_trip() {
    TEST_ASSERT_EQUAL_STRING("2026-11-26T12:00:00Z", iso_utc(*parse_iso_utc("2026-11-26T12:00:00Z")).c_str());
    TEST_ASSERT_DOUBLE_WITHIN(1e-9, PLACEMENT, *parse_iso_utc("2026-11-16T00:00:00+00:00"));
    TEST_ASSERT_FALSE(parse_iso_utc("2026-11-26T12:00:00+01:00").has_value());   // UTC only
    TEST_ASSERT_FALSE(parse_iso_utc("yesterday").has_value());
}

void test_start_boots_to_min_vent_and_announces_itself() {
    Rig r;
    r.node->start(0);
    TEST_ASSERT_DOUBLE_WITHIN(1e-9, 5.0, r.fan.pct);         // day-0 min vent (date unknown yet)
    auto st = r.of("status");
    TEST_ASSERT_EQUAL(1, st.size());
    TEST_ASSERT_TRUE(st[0]["online"].as<bool>());
}

void test_telemetry_every_10_s_with_schema_fields() {
    Rig r;
    r.node->start(0);
    r.run(0, 30);
    auto tel = r.of("telemetry");
    TEST_ASSERT_EQUAL(4, tel.size());                          // t = 0, 10, 20, 30
    const char* required[] = {"ts", "zone", "mode", "age_days", "target_c", "t_air_c", "rh_pct", "sensor_status",
                              "fan_request_pct", "fan_pct", "fan_rpm", "fan_running", "mains_ok", "overrides"};
    for (const char* k : required) TEST_ASSERT_FALSE_MESSAGE(tel[0][k].isUnbound(), k);
    TEST_ASSERT_FALSE(tel[0]["time_synced"].as<bool>());
    TEST_ASSERT_EQUAL_STRING("FALLBACK", tel[0]["mode"]);
}

void test_heartbeat_sets_the_clock_and_the_age() {
    Rig r;
    r.node->start(0);
    r.heartbeat(100);
    r.run(100, 100);
    auto tel = r.of("telemetry");
    TEST_ASSERT_TRUE(tel.back()["time_synced"].as<bool>());
    TEST_ASSERT_EQUAL_STRING("2026-11-26T12:00:00Z", tel.back()["ts"]);
    TEST_ASSERT_DOUBLE_WITHIN(1e-9, 10.5, tel.back()["age_days"].as<double>());
    TEST_ASSERT_DOUBLE_WITHIN(1e-9, 26.0, tel.back()["target_c"].as<double>());
}

void test_agent_commands_take_the_node_to_auto() {
    Rig r;
    r.node->start(0);
    r.heartbeat(0);
    for (int i = 1; i <= 3; ++i)
        r.rx("cmd/agent", "{\"zone\":1,\"seq\":" + std::to_string(i) + ",\"fan_pct\":40,\"stage\":2,\"ttl_s\":120}", i);
    r.run(5, 20);
    TEST_ASSERT_EQUAL_STRING("AUTO", mode_name(r.node->controller().mode()));
}

void test_corrupt_or_foreign_frames_are_ignored_and_counted() {
    Rig r;
    r.node->start(0);
    std::string f = encode_frame("{\"t\":\"cmd/manual\",\"m\":{\"zone\":1,\"mode\":\"MANUAL\",\"fan_pct\":90,\"user\":\"x\"}}");
    f[15] ^= 0x01;
    r.node->on_line(f, 1);
    r.node->on_line("hello\n", 1);
    r.rx("cmd/manual", "{\"zone\":2,\"mode\":\"MANUAL\",\"fan_pct\":90,\"user\":\"x\"}", 1);   // other zone
    r.run(1, 20);
    TEST_ASSERT_EQUAL(2, r.node->frames_bad());
    TEST_ASSERT_EQUAL_STRING("FALLBACK", mode_name(r.node->controller().mode()));
}

void test_alarms_wait_for_the_edge_then_active_ones_are_resent() {
    Rig r;
    r.node->start(0);
    r.pw.ok = false;                                           // power cut before the edge is heard
    r.run(0, 20);
    TEST_ASSERT_EQUAL(0, r.of("alarm").size());                // edge unknown: queued
    r.heartbeat(21);
    r.run(21, 30);
    auto al = r.of("alarm");
    TEST_ASSERT_TRUE(al.size() >= 1);
    bool power = false;
    for (auto& a : al) power |= std::string(a["type"].as<const char*>()) == "power_loss" && a["active"].as<bool>();
    TEST_ASSERT_TRUE(power);
    TEST_ASSERT_TRUE(r.node->link_up());
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_iso_round_trip);
    RUN_TEST(test_start_boots_to_min_vent_and_announces_itself);
    RUN_TEST(test_telemetry_every_10_s_with_schema_fields);
    RUN_TEST(test_display_message_is_shown_for_its_ttl);
    RUN_TEST(test_heartbeat_sets_the_clock_and_the_age);
    RUN_TEST(test_agent_commands_take_the_node_to_auto);
    RUN_TEST(test_corrupt_or_foreign_frames_are_ignored_and_counted);
    RUN_TEST(test_alarms_wait_for_the_edge_then_active_ones_are_resent);
    return UNITY_END();
}
