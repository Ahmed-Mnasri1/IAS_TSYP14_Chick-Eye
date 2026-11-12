// SMS transports for the ESP32. Chosen at build time by the git-ignored spg_secrets_local.h
// (config/secrets.local.yaml `sms.backend`, written by edge/tools/export_firmware_config.py):
//   phone_gateway  an Android phone running "SMS Gateway for Android" in local-server mode; the ESP32
//                  joins the phone's Wi-Fi hotspot and posts each SMS to it over HTTP (prototype)
//   sim800l        a GSM module on Serial2 (pins in firmware/README.md), kept for later
//   none           no SMS: ready() is false, so the controller raises sms_unavailable
//
// send() never blocks the safety loop: it queues the SMS and a background task delivers it (HTTP
// timeouts, or the 60 s a GSM module may take). ready() says whether the last health check or
// delivery worked; the controller raises sms_unavailable when it stays false.
#pragma once
#ifndef SPG_NATIVE

#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>

#include <atomic>

#include "hal.h"

namespace spg {

class AsyncSms : public SmsModem {
public:
    virtual ~AsyncSms() = default;
    void start(const char* task_name);
    bool send(const std::string& to, const std::string& text) override;
    bool ready() override { return ready_.load(); }

protected:
    virtual void setup_link() {}                       // in the task, before the first message
    virtual bool deliver(const char* to, const char* text) = 0;
    virtual bool health() = 0;                         // also reconnects when needed
    std::atomic<bool> ready_{false};

private:
    struct Msg {
        char to[20];
        char text[200];
    };
    static void task_main(void* self);
    void run();
    QueueHandle_t queue_ = nullptr;
};

class PhoneGatewaySms : public AsyncSms {
public:
    PhoneGatewaySms(const char* ssid, const char* wifi_password, const char* host, uint16_t port,
                    const char* user, const char* password)
        : ssid_(ssid), wifi_password_(wifi_password), host_(host), port_(port), user_(user), password_(password) {}

protected:
    void setup_link() override;
    bool deliver(const char* to, const char* text) override;
    bool health() override;

private:
    String base_url();
    const char *ssid_, *wifi_password_, *host_;
    uint16_t port_;
    const char *user_, *password_;
};

class Sim800lSms : public AsyncSms {
protected:
    void setup_link() override;
    bool deliver(const char* to, const char* text) override;
    bool health() override;

private:
    String command(const char* cmd, uint32_t wait_ms, const char* until = "OK");
};

class NoSms : public SmsModem {
public:
    bool send(const std::string&, const std::string&) override { return false; }
    bool ready() override { return false; }
};

}  // namespace spg

#endif
