#include "sms_transport.h"

#include <ArduinoJson.h>

namespace spg {

std::string gateway_message_json(const std::string& to, const std::string& text) {
    JsonDocument doc;
    doc["textMessage"]["text"] = text;
    doc["phoneNumbers"].add(to);
    std::string out;
    serializeJson(doc, out);
    return out;
}

bool gateway_send_ok(int http_code) { return http_code >= 200 && http_code < 300; }

bool gateway_health_ok(int http_code, const std::string& body) {
    if (http_code != 200) return false;
    JsonDocument doc;
    if (deserializeJson(doc, body)) return false;
    const char* status = doc["status"] | "";
    return std::string(status) == "pass" || std::string(status) == "warn";
}

bool sim800l_registered(const std::string& reply) {
    size_t p = reply.find("+CREG:");
    if (p == std::string::npos) return false;
    size_t comma = reply.find(',', p);
    if (comma == std::string::npos || comma + 1 >= reply.size()) return false;
    char stat = reply[comma + 1];
    return stat == '1' || stat == '5';
}

bool sim800l_sent(const std::string& reply) {
    return reply.find("+CMGS:") != std::string::npos && reply.find("OK") != std::string::npos;
}

std::string sim800l_safe_text(const std::string& text) {
    std::string out = text;
    for (char& c : out)
        if (c == 0x1A || c == 0x1B) c = ' ';
    return out;
}

}  // namespace spg
