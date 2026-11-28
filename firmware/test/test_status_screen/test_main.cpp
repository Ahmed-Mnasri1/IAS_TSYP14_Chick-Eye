// The status LCD's text (status_screen.h): page rotation, alarm override, widths, missing values.
#include <unity.h>

#include <string>

#include "status_screen.h"

using namespace spg;

void setUp() {}
void tearDown() {}

static Outputs normal() {
    Outputs o;
    o.mode = Mode::AUTO;
    o.t_air = 31.24;
    o.rh = 62.4;
    o.age_days = 7.6;
    o.target.target_c = 32.0;
    o.target.min_vent_pct = 20;
    o.fan_pct = 45;
    o.rpm = 2650;
    o.battery_v = 11.83;
    o.sensor_status = "ok";
    o.edge_link = true;
    return o;
}

static ScreenExtras synced() {
    ScreenExtras x;
    x.time_synced = true;
    x.sms_enabled = true;
    return x;
}

static void eq(const char* want, const std::string& got) {
    TEST_ASSERT_EQUAL_UINT(kLcdCols, got.size());
    TEST_ASSERT_EQUAL_STRING(fit_line(want).c_str(), got.c_str());
}

void test_fit_line_pads_cuts_and_cleans() {
    TEST_ASSERT_EQUAL_STRING("ab                  ", fit_line("ab").c_str());
    TEST_ASSERT_EQUAL_STRING("01234567890123456789", fit_line("0123456789012345678901234").c_str());
    TEST_ASSERT_EQUAL_STRING("a?b                 ", fit_line("a\nb").c_str());
}

void test_before_the_first_tick() {
    StatusScreen s;
    ScreenLines l = s.render(nullptr, synced(), 0);
    eq("Guardian starting", l.l1);
    eq("min ventilation", l.l2);
}

void test_the_four_pages_rotate() {
    StatusScreen s(4.0);
    Outputs o = normal();
    ScreenLines p0 = s.render(&o, synced(), 1.0);
    eq("T 31.2C  RH 62%  D07", p0.l1);
    eq("Set 32.0C  AUTO", p0.l2);
    ScreenLines p1 = s.render(&o, synced(), 5.0);
    eq("Fan 45%   2650 rpm", p1.l1);
    eq("Min 20%    tach ok", p1.l2);
    ScreenLines p2 = s.render(&o, synced(), 9.0);
    eq("Batt 11.8V   ok", p2.l1);
    eq("SMS ok", p2.l2);
    ScreenLines p3 = s.render(&o, synced(), 13.0);
    eq("Pi link ok", p3.l1);
    eq("Alarms: none", p3.l2);
    eq("T 31.2C  RH 62%  D07", s.render(&o, synced(), 17.0).l1);   // back to the start
}

void test_missing_values_and_unknown_date() {
    StatusScreen s;
    Outputs o = normal();
    o.t_air.reset();
    o.rh.reset();
    o.sensor_status = "failed";
    ScreenExtras x = synced();
    x.time_synced = false;
    ScreenLines l = s.render(&o, x, 0);
    eq("T --.-C  RH --%  D??", l.l1);
    eq("Probe FAILED  AUTO", l.l2);
    o.rpm.reset();
    eq("Fan 45%   no tach", s.render(&o, x, 4.0).l1);
    o.battery_v.reset();
    eq("Batt --.-V   ok", s.render(&o, x, 8.0).l1);
}

void test_sms_states() {
    StatusScreen s;
    Outputs o = normal();
    ScreenExtras x = synced();
    x.sms_enabled = false;
    eq("SMS DISABLED", s.render(&o, x, 8.0).l2);
    x.sms_enabled = true;
    eq("SMS ok", s.render(&o, x, 8.0).l2);
}

void test_sms_page_after_a_send() {
    StatusScreen s(4.0);
    Outputs t = normal();
    t.sms.push_back({"+21600000000", "heat_emergency", "txt", "new", false, 90.0});
    s.on_tick(t, 90.0);                       // a failed send does not count
    Outputs o = normal();
    eq("SMS ok", s.render(&o, synced(), 296.0).l2);
    t.sms[0].ok = true;
    s.on_tick(t, 100.0);
    eq("SMS ok  sent 3m", s.render(&o, synced(), 296.0).l2);   // slot 74 = the SMS page, 196 s later
}

void test_alarms_replace_the_rotation() {
    StatusScreen s(4.0);
    Outputs o = normal();
    o.t_air = 37.4;
    o.fan_pct = 100;
    o.active_alarms = {"battery_low", "heat_emergency"};
    o.battery_v = 11.0;
    ScreenLines a = s.render(&o, synced(), 0.0);
    eq("!! battery_low", a.l1);
    eq("Batt 11.0V  SMS on", a.l2);
    ScreenLines b = s.render(&o, synced(), 4.0);
    eq("!! heat_emergency", b.l1);
    eq("T 37.4C   Fan 100%", b.l2);
    o.active_alarms = {"sms_unavailable"};
    eq("SMS unavailable", s.render(&o, synced(), 0.0).l2);
    o.active_alarms = {"edge_silent"};
    eq("Pi link LOST", s.render(&o, synced(), 0.0).l2);
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_fit_line_pads_cuts_and_cleans);
    RUN_TEST(test_before_the_first_tick);
    RUN_TEST(test_the_four_pages_rotate);
    RUN_TEST(test_missing_values_and_unknown_date);
    RUN_TEST(test_sms_states);
    RUN_TEST(test_sms_page_after_a_send);
    RUN_TEST(test_alarms_replace_the_rotation);
    return UNITY_END();
}
