// ESP32 controller entry point (Arduino). All logic lives in lib/spg_safety (Node,
// SafetyController), which the native tests cover; this file only wires hardware.
//
// Link to the Pi (D5): Serial over the board's USB port (CP2102N), 115200 8N1. Serial2 is left
// for the GSM modem (GPIO16, GPIO17). The pin map is in firmware/README.md.
// Real drivers (SHT31 x2, DHT22, PWM fan + tachometer, PC817, GSM modem, DS18B20) are
// ROADMAP Step 12. Until then the stub drivers report "no reading", so the controller holds
// minimum ventilation and raises sensor_failure: the safe state.
#ifndef SPG_NATIVE
#include <Arduino.h>
#include <esp_task_wdt.h>

#include "node.h"
#include "spg_config_json.h"
#if __has_include("spg_secrets_local.h")
#include "spg_secrets_local.h"   // git-ignored: real SMS numbers, from config/secrets.local.yaml
#define SPG_HAS_SMS_SECRETS 1
#endif

namespace {

constexpr uint32_t kWdtTimeoutS = 10;

// ---- stub drivers: replaced in Step 12 ------------------------------------------------
struct StubTH : spg::THSensor {
    const char* name;
    explicit StubTH(const char* n) : name(n) {}
    const char* id() const override { return name; }
    bool read(double&, double&) override { return false; }
};
struct StubFan : spg::Actuator {
    void set_pct(double) override {}
};
struct StubTach : spg::Tachometer {
    bool read_rpm(double&) override { return false; }
};
struct StubPower : spg::PowerMonitor {
    bool mains_ok() override { return true; }
};
struct StubSms : spg::SmsModem {
    bool send(const std::string&, const std::string&) override { return false; }
};

StubTH s1("s1"), s2("s2");
StubFan fan;
StubTach tach;
StubPower power;
StubSms sms;

spg::SafetyConfig cfg;
spg::AgeCurve curve;
spg::ControllerHal hal;
spg::Node* node = nullptr;
spg::LineReader reader;
spg::LoopWatchdog loop_wdt(30.0);

double mono() { return millis() / 1000.0; }

}  // namespace

void setup() {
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
    hal.sensors = {&s1, &s2};
    hal.fans = {&fan};
    hal.tach = &tach;
    hal.power = &power;
    hal.sms = &sms;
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
