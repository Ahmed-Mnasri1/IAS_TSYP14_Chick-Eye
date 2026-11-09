// UART link to the edge box (D5 = wired UART). One message per line:
//     <json>*<CRC16 as 4 upper-case hex digits>\n
// CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) over the JSON bytes. Check value: "123456789" -> 29B1.
// JSON envelope: {"t": "<leaf topic>", "m": {...payload as in shared/schemas...}}
//   ESP32 -> edge: telemetry, alarm, status
//   edge -> ESP32: cmd/agent, cmd/manual, alarm_ack, heartbeat
// Python twin: edge/spg/runtime/serial_link.py (same framing, same test values).
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

namespace spg {

constexpr size_t kMaxFrame = 2048;   // longest line accepted (telemetry is ~700 bytes)

uint16_t crc16_ccitt(const char* data, size_t len);
std::string encode_frame(const std::string& json);
// true and the JSON in `json` if the line (with or without the trailing \n / \r\n) is a valid frame
bool decode_frame(const std::string& line, std::string& json);

// Accumulates UART bytes into lines; drops over-long lines.
class LineReader {
public:
    // returns true when `line` holds a complete line
    bool push(char c, std::string& line);
    size_t dropped() const { return dropped_; }

private:
    std::string buf_;
    bool overflow_ = false;
    size_t dropped_ = 0;
};

// Software watchdog for the main loop (on the ESP32 the hardware task watchdog backs it up).
class LoopWatchdog {
public:
    explicit LoopWatchdog(double timeout_s) : timeout_s_(timeout_s) {}
    void feed(double now) { last_ = now; fed_ = true; }
    bool expired(double now) const { return fed_ && now - last_ > timeout_s_; }

private:
    double timeout_s_;
    double last_ = 0;
    bool fed_ = false;
};

}  // namespace spg
