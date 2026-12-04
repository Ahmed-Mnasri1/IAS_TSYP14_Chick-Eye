// The hardware-free parts of the SMS transports: the phone gateway's HTTP messages and the
// SIM800L's AT replies.
#include <ArduinoJson.h>
#include <unity.h>

#include <string>

#include "sms_transport.h"

using namespace spg;

void setUp() {}
void tearDown() {}

void test_gateway_message_has_the_apps_shape() {
    std::string js = gateway_message_json("+21650123456", "SPG zone 1 CRITICAL fan_stopped: \"x\" T=31.2C");
    JsonDocument d;
    TEST_ASSERT_FALSE(deserializeJson(d, js));
    TEST_ASSERT_EQUAL_STRING("SPG zone 1 CRITICAL fan_stopped: \"x\" T=31.2C", d["textMessage"]["text"]);
    TEST_ASSERT_EQUAL(1, (int)d["phoneNumbers"].size());
    TEST_ASSERT_EQUAL_STRING("+21650123456", d["phoneNumbers"][0]);
}

void test_gateway_send_result() {
    TEST_ASSERT_TRUE(gateway_send_ok(200));
    TEST_ASSERT_TRUE(gateway_send_ok(202));
    TEST_ASSERT_FALSE(gateway_send_ok(401));   // wrong login
    TEST_ASSERT_FALSE(gateway_send_ok(400));
    TEST_ASSERT_FALSE(gateway_send_ok(-1));    // no connection (HTTPClient error codes are negative)
}

void test_gateway_health() {
    TEST_ASSERT_TRUE(gateway_health_ok(200, R"({"status":"pass","checks":{}})"));
    TEST_ASSERT_TRUE(gateway_health_ok(200, R"({"status":"warn"})"));
    TEST_ASSERT_FALSE(gateway_health_ok(200, R"({"status":"fail"})"));
    TEST_ASSERT_FALSE(gateway_health_ok(200, "not json"));
    TEST_ASSERT_FALSE(gateway_health_ok(503, R"({"status":"pass"})"));
    TEST_ASSERT_FALSE(gateway_health_ok(-1, ""));
    // phone battery low: the app says fail (HTTP 500) but SMS still leave
    TEST_ASSERT_TRUE(gateway_health_ok(500, R"({"status":"fail","checks":{"battery:level":{"status":"fail"},"connection:status":{"status":"pass"}}})"));
    TEST_ASSERT_FALSE(gateway_health_ok(500, R"({"status":"fail","checks":{"battery:level":{"status":"fail"},"connection:cellular":{"status":"fail"}}})"));
    TEST_ASSERT_FALSE(gateway_health_ok(500, R"({"status":"fail","checks":{"messages:failed":{"status":"fail"}}})"));
    TEST_ASSERT_FALSE(gateway_health_ok(500, R"({"status":"fail"})"));
}

void test_sim800l_registration() {
    TEST_ASSERT_TRUE(sim800l_registered("\r\n+CREG: 0,1\r\n\r\nOK\r\n"));
    TEST_ASSERT_TRUE(sim800l_registered("+CREG: 0,5\r\nOK"));
    TEST_ASSERT_FALSE(sim800l_registered("+CREG: 0,2\r\nOK"));   // searching
    TEST_ASSERT_FALSE(sim800l_registered("+CREG: 0,0\r\nOK"));
    TEST_ASSERT_FALSE(sim800l_registered("ERROR"));
    TEST_ASSERT_FALSE(sim800l_registered(""));
}

void test_sim800l_send_reply_and_text() {
    TEST_ASSERT_TRUE(sim800l_sent("\r\n+CMGS: 12\r\n\r\nOK\r\n"));
    TEST_ASSERT_FALSE(sim800l_sent("\r\n+CMS ERROR: 500\r\n"));
    TEST_ASSERT_FALSE(sim800l_sent("OK"));
    TEST_ASSERT_EQUAL_STRING("a b c", sim800l_safe_text("a\x1A" "b\x1B" "c").c_str());
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_gateway_message_has_the_apps_shape);
    RUN_TEST(test_gateway_send_result);
    RUN_TEST(test_gateway_health);
    RUN_TEST(test_sim800l_registration);
    RUN_TEST(test_sim800l_send_reply_and_text);
    return UNITY_END();
}
