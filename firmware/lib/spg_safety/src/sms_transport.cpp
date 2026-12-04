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
    // the app answers 200 when healthy and 500 when a check fails
    if (http_code != 200 && http_code != 500) return false;
    JsonDocument doc;
    if (deserializeJson(doc, body)) return false;
    std::string status = doc["status"] | "";
    if (status == "pass" || status == "warn") return true;
    if (status != "fail") return false;
    // a low phone battery fails the app's health but SMS still leave: only the other checks count
    JsonObject checks = doc["checks"].as<JsonObject>();
    if (checks.isNull()) return false;
    bool battery_failed = false;
    for (JsonPair kv : checks) {
        std::string name = kv.key().c_str();
        std::string st = kv.value()["status"] | "";
        if (st != "fail") continue;
        if (name.rfind("battery:", 0) != 0) return false;
        battery_failed = true;
    }
    return battery_failed;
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
