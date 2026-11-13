// The parts of the SMS transports that need no hardware, so the native tests can cover them.
// The drivers that use them (Wi-Fi, HTTP, Serial2) are in firmware/src/sms_drivers.cpp.
#pragma once

#include <string>

namespace spg {

// --- Android phone running "SMS Gateway for Android" in local-server mode ---------------------
// POST http://<phone>:<port>/message with HTTP Basic auth (user and password shown in the app).
std::string gateway_message_json(const std::string& to, const std::string& text);
// The app answers 200, 201 or 202 when it has taken the message.
bool gateway_send_ok(int http_code);
// GET /health: 200 with {"status": "pass" | "warn" | "fail", ...}. Only "fail" is not ready.
bool gateway_health_ok(int http_code, const std::string& body);

// --- SIM800L GSM module (AT commands on Serial2) ----------------------------------------------
// Reply to AT+CREG?: "+CREG: <n>,<stat>"; stat 1 (home) or 5 (roaming) means registered.
bool sim800l_registered(const std::string& reply);
// The modem answers "+CMGS: <ref>" then "OK" once the SMS has left.
bool sim800l_sent(const std::string& reply);
// Text mode cannot carry a Ctrl-Z (ends the message) or ESC (cancels it): replaced by spaces.
std::string sim800l_safe_text(const std::string& text);

}  // namespace spg
