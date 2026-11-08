// UART framing (D5) and the loop watchdog. The golden values are shared with the Python twin
// (edge/tests/test_serial_link.py): both sides must produce and accept the same bytes.
#include <unity.h>

#include <string>

#include "link.h"

using namespace spg;

static const char* HB = "{\"t\":\"heartbeat\",\"m\":{\"alive\":true,\"cloud_ok\":false}}";
static const char* MAN = "{\"t\":\"cmd/manual\",\"m\":{\"mode\":\"MANUAL\",\"fan_pct\":40,\"user\":\"ala\"}}";

void setUp() {}
void tearDown() {}

void test_crc_check_value() { TEST_ASSERT_EQUAL_HEX16(0x29B1, crc16_ccitt("123456789", 9)); }

void test_golden_frames() {
    TEST_ASSERT_EQUAL_STRING((std::string(HB) + "*B0D8\n").c_str(), encode_frame(HB).c_str());
    TEST_ASSERT_EQUAL_STRING((std::string(MAN) + "*EE3D\n").c_str(), encode_frame(MAN).c_str());
}

void test_decode_round_trip_and_crlf() {
    std::string j;
    TEST_ASSERT_TRUE(decode_frame(encode_frame(MAN), j));
    TEST_ASSERT_EQUAL_STRING(MAN, j.c_str());
    TEST_ASSERT_TRUE(decode_frame(std::string(HB) + "*B0D8\r\n", j));
    TEST_ASSERT_EQUAL_STRING(HB, j.c_str());
}

void test_decode_rejects_corruption() {
    std::string j, f = encode_frame(MAN);
    std::string flipped = f;
    flipped[20] ^= 0x01;                                            // one bit in the payload
    TEST_ASSERT_FALSE(decode_frame(flipped, j));
    TEST_ASSERT_FALSE(decode_frame(std::string(MAN) + "*ee3d\n", j));   // lower-case hex
    TEST_ASSERT_FALSE(decode_frame(std::string(MAN) + "\n", j));        // no CRC
    TEST_ASSERT_FALSE(decode_frame("*29B1\n", j));                      // too short
    TEST_ASSERT_FALSE(decode_frame(std::string(MAN) + "*EE3\n", j));    // truncated CRC
}

void test_line_reader_splits_and_drops_overlong_lines() {
    LineReader r;
    std::string line, got;
    for (char c : std::string("ab\ncd\n"))
        if (r.push(c, line)) got += line + "|";
    TEST_ASSERT_EQUAL_STRING("ab|cd|", got.c_str());
    for (size_t i = 0; i < kMaxFrame + 10; ++i) TEST_ASSERT_FALSE(r.push('x', line));
    TEST_ASSERT_FALSE(r.push('\n', line));                         // the long line is dropped...
    TEST_ASSERT_EQUAL(1, r.dropped());
    for (char c : std::string("ok\n"))
        if (r.push(c, line)) TEST_ASSERT_EQUAL_STRING("ok", line.c_str());   // ...and the next one is fine
}

void test_loop_watchdog() {
    LoopWatchdog w(10.0);
    TEST_ASSERT_FALSE(w.expired(1000));                             // not armed before the first feed
    w.feed(100);
    TEST_ASSERT_FALSE(w.expired(110));
    TEST_ASSERT_TRUE(w.expired(110.5));
    w.feed(111);
    TEST_ASSERT_FALSE(w.expired(120));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_crc_check_value);
    RUN_TEST(test_golden_frames);
    RUN_TEST(test_decode_round_trip_and_crlf);
    RUN_TEST(test_decode_rejects_corruption);
    RUN_TEST(test_line_reader_splits_and_drops_overlong_lines);
    RUN_TEST(test_loop_watchdog);
    return UNITY_END();
}
