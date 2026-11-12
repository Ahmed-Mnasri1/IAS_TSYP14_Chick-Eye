#ifndef SPG_NATIVE
#include "sms_drivers.h"

#include <HTTPClient.h>
#include <WiFi.h>

#include <cstring>

#include "bench_pins.h"
#include "sms_transport.h"

namespace spg {

namespace {
constexpr uint32_t kHealthEveryMs = 30000;   // check the phone or the modem twice a minute
constexpr int kAttempts = 3;                 // per SMS, 5 s apart
constexpr uint16_t kHttpTimeoutMs = 5000;
}  // namespace

// ---- queue + background task ---------------------------------------------------------------
void AsyncSms::start(const char* task_name) {
    queue_ = xQueueCreate(8, sizeof(Msg));
    // Core 0, away from loop() on core 1; the safety loop's watchdog never waits for an SMS.
    xTaskCreatePinnedToCore(task_main, task_name, 8192, this, 1, nullptr, 0);
}

bool AsyncSms::send(const std::string& to, const std::string& text) {
    if (!queue_) return false;
    Msg m{};
    strncpy(m.to, to.c_str(), sizeof m.to - 1);
    strncpy(m.text, text.c_str(), sizeof m.text - 1);
    bool queued = xQueueSend(queue_, &m, 0) == pdTRUE;
    return queued && ready_.load();   // false is logged with the SMS: it may still leave later
}

void AsyncSms::task_main(void* self) { static_cast<AsyncSms*>(self)->run(); }

void AsyncSms::run() {
    setup_link();
    ready_ = health();
    uint32_t last_check = millis();
    Msg m;
    for (;;) {
        if (xQueueReceive(queue_, &m, pdMS_TO_TICKS(1000)) == pdTRUE) {
            bool ok = false;
            for (int i = 0; i < kAttempts && !ok; ++i) {
                if (i) vTaskDelay(pdMS_TO_TICKS(5000));
                ok = deliver(m.to, m.text);
            }
            ready_ = ok;   // a failed SMS is dropped after 3 attempts; the alarm tells the farmer
            last_check = millis();
        }
        if (millis() - last_check >= kHealthEveryMs) {
            ready_ = health();
            last_check = millis();
        }
    }
}

// ---- phone gateway (SMS Gateway for Android, local server) ---------------------------------
void PhoneGatewaySms::setup_link() {
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(ssid_, wifi_password_);
    for (int i = 0; i < 100 && WiFi.status() != WL_CONNECTED; ++i) vTaskDelay(pdMS_TO_TICKS(100));
}

String PhoneGatewaySms::base_url() {
    // "auto": the phone shares its own hotspot, so it is the network's gateway.
    String host = strcmp(host_, "auto") == 0 ? WiFi.gatewayIP().toString() : String(host_);
    return "http://" + host + ":" + String(port_);
}

bool PhoneGatewaySms::health() {
    if (WiFi.status() != WL_CONNECTED) {
        WiFi.reconnect();
        return false;
    }
    HTTPClient http;
    http.setTimeout(kHttpTimeoutMs);
    http.setConnectTimeout(kHttpTimeoutMs);
    if (!http.begin(base_url() + "/health")) return false;
    http.setAuthorization(user_, password_);   // harmless if the app does not ask for it
    int code = http.GET();
    String body = code > 0 ? http.getString() : String();
    http.end();
    return gateway_health_ok(code, body.c_str());
}

bool PhoneGatewaySms::deliver(const char* to, const char* text) {
    if (WiFi.status() != WL_CONNECTED) return false;
    HTTPClient http;
    http.setTimeout(kHttpTimeoutMs);
    http.setConnectTimeout(kHttpTimeoutMs);
    if (!http.begin(base_url() + "/message")) return false;
    http.setAuthorization(user_, password_);
    http.addHeader("Content-Type", "application/json");
    std::string body = gateway_message_json(to, text);
    int code = http.POST(reinterpret_cast<uint8_t*>(&body[0]), body.size());
    http.end();
    return gateway_send_ok(code);
}

// ---- SIM800L on Serial2 (as the gsm bench sketch) ------------------------------------------
String Sim800lSms::command(const char* cmd, uint32_t wait_ms, const char* until) {
    while (Serial2.available()) Serial2.read();
    Serial2.print(cmd);
    Serial2.print("\r");
    String reply;
    uint32_t start = millis();
    while (millis() - start < wait_ms) {
        while (Serial2.available()) reply += static_cast<char>(Serial2.read());
        if (reply.indexOf(until) >= 0 || reply.indexOf("ERROR") >= 0) break;
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    return reply;
}

void Sim800lSms::setup_link() {
    pinMode(PIN_GSM_RST, INPUT);     // released: the modem keeps its own level on this pin
    Serial2.begin(9600, SERIAL_8N1, PIN_GSM_RX, PIN_GSM_TX);
    vTaskDelay(pdMS_TO_TICKS(5000)); // the modem needs a few seconds after power-up
    command("AT", 1000);
    command("AT+CMGF=1", 1000);      // text mode
}

bool Sim800lSms::health() {
    return sim800l_registered(command("AT+CREG?", 2000).c_str());
}

bool Sim800lSms::deliver(const char* to, const char* text) {
    command("AT+CMGF=1", 1000);
    String cmd = String("AT+CMGS=\"") + to + "\"";
    String prompt = command(cmd.c_str(), 5000, ">");
    if (prompt.indexOf('>') < 0) return false;
    Serial2.print(sim800l_safe_text(text).c_str());
    Serial2.write(0x1A);             // Ctrl-Z ends the message
    String reply;
    uint32_t start = millis();
    while (millis() - start < 60000) {   // up to 60 s on a weak network
        while (Serial2.available()) reply += static_cast<char>(Serial2.read());
        if (sim800l_sent(reply.c_str()) || reply.indexOf("ERROR") >= 0) break;
        vTaskDelay(pdMS_TO_TICKS(50));
    }
    return sim800l_sent(reply.c_str());
}

}  // namespace spg
#endif
