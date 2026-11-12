// ESP32 controller entry point (Arduino). All logic lives in lib/spg_safety (Node,
// SafetyController), which the native tests cover; this file only wires hardware.
//
// Link to the edge (D5): Serial over the board's USB port (CP2102N), 115200 8N1. Pins: the map in
// firmware/README.md, as constants in tests_bench/include/bench_pins.h (shared with the bench
// sketches). Drivers: src/drivers.cpp (sensors, fan, tachometer, mains) and src/sms_drivers.cpp.
// The SMS transport and the real numbers come from the git-ignored spg_secrets_local.h
// (config/secrets.local.yaml); without it no SMS leaves and the controller raises sms_unavailable.
#ifndef SPG_NATIVE
#include <Arduino.h>
#include <Wire.h>
#include <esp_task_wdt.h>

#include "bench_pins.h"
#include "drivers.h"
#include "node.h"
#include "sms_drivers.h"
#include "spg_config_json.h"
#if __has_include("spg_secrets_local.h")
#include "spg_secrets_local.h"   // git-ignored: real SMS numbers and transport, from config/secrets.local.yaml
#define SPG_HAS_SMS_SECRETS 1
#endif

namespace {

constexpr uint32_t kWdtTimeoutS = 10;

spg::Sht31 s1("s1", SHT31_ADDR_1), s2("s2", SHT31_ADDR_2);
spg::Ds18b20Probe ref_probe(PIN_ONEWIRE);
spg::PwmRelayFan fan;
spg::TachInput tach;
spg::MainsInput power;
#if defined(SPG_SMS_BACKEND_PHONE_GATEWAY)
spg::PhoneGatewaySms sms(SPG_WIFI_SSID, SPG_WIFI_PASSWORD, SPG_GATEWAY_HOST, SPG_GATEWAY_PORT, SPG_GATEWAY_USER,
                         SPG_GATEWAY_PASSWORD);
constexpr const char* kSmsBackend = "phone gateway";
#elif defined(SPG_SMS_BACKEND_SIM800L)
spg::Sim800lSms sms;
constexpr const char* kSmsBackend = "SIM800L";
#else
spg::NoSms sms;
constexpr const char* kSmsBackend = "none";
#endif

spg::SafetyConfig cfg;
spg::AgeCurve curve;
spg::ControllerHal hal;
spg::Node* node = nullptr;
spg::LineReader reader;
spg::LoopWatchdog loop_wdt(30.0);

double mono() { return millis() / 1000.0; }

}  // namespace

void setup() {
    // The fan first: relay open and PWM at a low duty before anything can go wrong. node->start()
    // then sets the age's minimum ventilation and closes the relay.
    fan.begin(20);
    Serial.begin(115200);
    esp_task_wdt_init(kWdtTimeoutS, true);   // hardware watchdog: reset if loop() hangs
    esp_task_wdt_add(nullptr);

    std::string err;
    if (!spg::parse_config(SPG_CONFIG_JSON, cfg, curve, err)) {
        Serial.printf("CONFIG ERROR: %s\n", err.c_str());   // fans stay as the hardware defaults them
        for (;;) delay(1000);                               // watchdog resets; config must be fixed
    }
    // The committed header only holds placeholder numbers: never text them from real hardware.
    // A bad list of numbers must not stop the safety loop, so it only costs the SMS.
#ifdef SPG_HAS_SMS_SECRETS
    if (!spg::set_sms_recipients(SPG_SMS_RECIPIENTS_JSON, cfg, err)) {
        Serial.printf("SMS DISABLED: %s\n", err.c_str());
        cfg.sms_recipients.clear();
    }
#else
    cfg.sms_recipients.clear();
    Serial.println("SMS DISABLED: no spg_secrets_local.h (run edge/tools/export_firmware_config.py)");
#endif
    Serial.printf("SMS: %s, %u recipient(s)\n", kSmsBackend, static_cast<unsigned>(cfg.sms_recipients.size()));

    Wire.begin(PIN_SDA, PIN_SCL, 100000);
    Wire.setTimeOut(50);
    ref_probe.begin();
    tach.begin();
    power.begin();
#if defined(SPG_SMS_BACKEND_PHONE_GATEWAY) || defined(SPG_SMS_BACKEND_SIM800L)
    sms.start("spg-sms");
#endif

    hal.sensors = {&s1, &s2};
    hal.fans = {&fan};
    hal.tach = &tach;
    hal.power = &power;
    hal.sms = &sms;
    hal.ref_probe = &ref_probe;
    spg::NodeConfig nc;
    nc.zone = SPG_ZONE;
    nc.placement_epoch = SPG_PLACEMENT_EPOCH;
    nc.tick_s = SPG_TICK_S;
    nc.telemetry_s = SPG_TELEMETRY_S;
    node = new spg::Node(nc, cfg, curve, hal, [](const std::string& f) { Serial.write(f.data(), f.size()); });
    node->start(mono());   // minimum ventilation first
}

void loop() {
    std::string line;
    while (Serial.available()) {
        if (reader.push(static_cast<char>(Serial.read()), line)) node->on_line(line, mono());
    }
    node->loop(mono());
    loop_wdt.feed(mono());
    esp_task_wdt_reset();
    delay(20);
}
#endif
