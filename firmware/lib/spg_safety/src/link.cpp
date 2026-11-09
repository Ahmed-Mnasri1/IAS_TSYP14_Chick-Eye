#include "link.h"

#include <cstdio>
#include <cstdlib>

namespace spg {

uint16_t crc16_ccitt(const char* data, size_t len) {
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < len; ++i) {
        crc ^= static_cast<uint16_t>(static_cast<uint8_t>(data[i])) << 8;
        for (int b = 0; b < 8; ++b) crc = (crc & 0x8000) ? static_cast<uint16_t>((crc << 1) ^ 0x1021) : static_cast<uint16_t>(crc << 1);
    }
    return crc;
}

std::string encode_frame(const std::string& json) {
    char tail[8];
    std::snprintf(tail, sizeof tail, "*%04X\n", crc16_ccitt(json.data(), json.size()));
    return json + tail;
}

bool decode_frame(const std::string& line, std::string& json) {
    size_t end = line.size();
    while (end > 0 && (line[end - 1] == '\n' || line[end - 1] == '\r')) --end;
    if (end < 6 || line[end - 5] != '*') return false;
    char hex[5] = {line[end - 4], line[end - 3], line[end - 2], line[end - 1], 0};
    for (int i = 0; i < 4; ++i) {
        char c = hex[i];
        bool ok = (c >= '0' && c <= '9') || (c >= 'A' && c <= 'F');
        if (!ok) return false;
    }
    uint16_t want = static_cast<uint16_t>(std::strtoul(hex, nullptr, 16));
    size_t n = end - 5;
    if (crc16_ccitt(line.data(), n) != want) return false;
    json.assign(line, 0, n);
    return true;
}

bool LineReader::push(char c, std::string& line) {
    if (c == '\n') {
        if (overflow_) {
            overflow_ = false;
            buf_.clear();
            ++dropped_;
            return false;
        }
        line.swap(buf_);
        buf_.clear();
        return true;
    }
    if (overflow_) return false;
    if (buf_.size() >= kMaxFrame) {
        overflow_ = true;
        return false;
    }
    buf_.push_back(c);
    return false;
}

}  // namespace spg
