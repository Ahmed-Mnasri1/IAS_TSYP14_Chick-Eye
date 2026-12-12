// ESP32 controller entry point (Arduino). All logic lives in lib/spg_safety (Node,
// SafetyController), which the native tests cover; this file only wires hardware.
//
// Link to the edge (D5): Serial over the board's USB port (CP2102N), 115200 8N1, or UART2 with
// SPG_LINK_UART2 (GPIO16/17, or SPG_LINK_RX_PIN/SPG_LINK_TX_PIN: GPIO13/33 on the LilyGO bench). What is fitted: include/spg_hardware.h (defaults = the pilot parts of
// docs/hardware/: one DHT22, status LCD, fan without relay, battery voltage, no mains sense, no DS18B20). Pins:
// the map in firmware/README.md, as constants in tests_bench/include/bench_pins.h (shared with the
// bench sketches). Drivers: src/drivers.cpp and src/sms_drivers.cpp.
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
#define STR2_(x) #x
#define STR_(x) STR2_(x)

#ifdef SPG_DEMO_CONFIG
#include "spg_config_demo_json.h"   // config/demo.yaml merged in: jury delays (env *_demo)
#else
#include "spg_config_json.h"
#endif
#include "spg_hardware.h"
#include "status_screen.h"
#if __has_include("spg_secrets_local.h")
#include "spg_secrets_local.h"   // git-ignored: real SMS numbers and transport, from config/secrets.local.yaml
#define SPG_HAS_SMS_SECRETS 1
#endif

namespace {

constexpr uint32_t kWdtTimeoutS = 10;

#if SPG_HW_SENSOR1 == SPG_SENSOR1_DHT22
spg::Dht22 s1("s1", SPG_DHT_PIN);
#else
spg::Sht31 s1("s1", SHT31_ADDR_1);
#endif
#if SPG_HW_SENSOR2 == SPG_SENSOR2_SHT31
spg::Sht31 s2("s2", SHT31_ADDR_2);
#elif SPG_HW_SENSOR2 == SPG_SENSOR2_DHT22
spg::Dht22 s2("s2", SPG_DHT_PIN);
#endif
spg::LcdScreen lcd;
spg::StatusScreen screen;
std::optional<double> screen_tick, screen_drawn;
#if SPG_HW_DS18B20
spg::Ds18b20Probe ref_probe(PIN_ONEWIRE);
#endif
spg::PwmFan fan(SPG_HW_RELAY != 0);
#if SPG_HW_TACH
spg::TachInput tach;
#endif
#if SPG_HW_MAINS_SENSE
spg::MainsInput power;
#endif
#if SPG_HW_BATTERY
spg::BatteryAdc battery;
#endif

#if SPG_LINK_UART2
HardwareSerial& edge_link = Serial2;   // to the Pi's UART (GPIO14/15); USB stays for flashing and logs
static_assert(!(SPG_HW_DS18B20 && (SPG_LINK_RX_PIN == PIN_ONEWIRE || SPG_LINK_TX_PIN == PIN_ONEWIRE)),
              "the UART2 link pins clash with the DS18B20 pin");
static_assert(!(SPG_HW_MAINS_SENSE && (SPG_LINK_RX_PIN == PIN_MAINS || SPG_LINK_TX_PIN == PIN_MAINS)),
              "the UART2 link pins clash with the mains sense pin");
#else
HardwareSerial& edge_link = Serial;    // the USB cable to the Pi
#endif
#if defined(SPG_SMS_FORCE_SIM800L)   // later option only (env esp32dev_sim800l): never on the pilot
spg::Sim800lSms sms;
constexpr const char* kSmsBackend = "SIM800L";
#elif defined(SPG_SMS_BACKEND_PHONE_GATEWAY)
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
#if SPG_LINK_UART2
    Serial2.begin(115200, SERIAL_8N1, SPG_LINK_RX_PIN, SPG_LINK_TX_PIN);
#endif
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
    Serial.printf("HW: sensor1=%d sensor2=%d dht_pin=%d i2c=%d/%d fan_pin=%d lcd=%d tach=%d relay=%d mains=%d ds18b20=%d battery=%d "
                  "pwm_inverted=%d link=%s (rx %d, tx %d)\n", SPG_HW_SENSOR1, SPG_HW_SENSOR2, SPG_DHT_PIN, SPG_I2C_SDA, SPG_I2C_SCL, SPG_FAN_PWM_PIN, SPG_HW_LCD, SPG_HW_TACH, SPG_HW_RELAY,
                  SPG_HW_MAINS_SENSE, SPG_HW_DS18B20, SPG_HW_BATTERY, SPG_HW_FAN_PWM_INVERTED,
                  SPG_LINK_UART2 ? "uart2" : "usb", SPG_LINK_UART2 ? SPG_LINK_RX_PIN : -1,
                  SPG_LINK_UART2 ? SPG_LINK_TX_PIN : -1);
    Serial.printf("FAN: %s, config %s\n",
                  SPG_FAN_RELAY_CYCLE_MS > 0 ? "relay on/off cycle " STR_(SPG_FAN_RELAY_CYCLE_MS) " ms" : "PWM",
#ifdef SPG_DEMO_CONFIG
                  "DEMO (config/demo.yaml)");
#else
                  "farm");
#endif

    Wire.begin(SPG_I2C_SDA, SPG_I2C_SCL, 100000);
    Wire.setTimeOut(50);
#if SPG_HW_TACH
    tach.begin();
#endif
#if SPG_HW_SENSOR1 == SPG_SENSOR1_DHT22
    s1.begin();
#endif
#if SPG_HW_SENSOR2 == SPG_SENSOR2_DHT22
    s2.begin();
#endif
#if SPG_HW_LCD
    if (lcd.begin()) {
        spg::ScreenLines l = screen.render(nullptr, {}, 0);
        lcd.show(l.l1, l.l2);
    }
#endif
#if SPG_HW_DS18B20
    ref_probe.begin();
#endif
#if SPG_HW_MAINS_SENSE
    power.begin();
#endif
#if SPG_HW_BATTERY
    battery.begin();
#endif
#if defined(SPG_SMS_BACKEND_PHONE_GATEWAY) || defined(SPG_SMS_BACKEND_SIM800L) || defined(SPG_SMS_FORCE_SIM800L)
    sms.start("spg-sms");
#endif

#if SPG_HW_SENSOR2 == SPG_SENSOR2_NONE
    hal.sensors = {&s1};
#else
    hal.sensors = {&s1, &s2};
#endif
    hal.fans = {&fan};
#if SPG_HW_TACH
    hal.tach = &tach;   // otherwise nullptr: a 2-wire fan, its speed is not checked
#endif
    hal.sms = &sms;
#if SPG_HW_MAINS_SENSE
    hal.power = &power;   // otherwise nullptr: mains_ok is null, no power_loss from the mains
#endif
#if SPG_HW_BATTERY
    hal.battery = &battery;
#endif
#if SPG_HW_DS18B20
    hal.ref_probe = &ref_probe;   // otherwise t_ref_c is null: KPIs use the control probes
#endif
    spg::NodeConfig nc;
    nc.zone = SPG_ZONE;
    nc.placement_epoch = SPG_PLACEMENT_EPOCH;
    nc.tick_s = SPG_TICK_S;
    nc.telemetry_s = SPG_TELEMETRY_S;
    node = new spg::Node(nc, cfg, curve, hal, [](const std::string& f) { edge_link.write(f.data(), f.size()); });
    node->start(mono());   // minimum ventilation first
}

void loop() {
    std::string line;
    while (edge_link.available()) {
        if (reader.push(static_cast<char>(edge_link.read()), line)) node->on_line(line, mono());
    }
    node->loop(mono());
#if SPG_HW_LCD
    // The screen: once per tick for the SMS memory, redrawn every second (only changed lines are sent).
    double now = mono();
    if (node->last && node->last_tick() != screen_tick) {
        screen_tick = node->last_tick();
        screen.on_tick(*node->last, now);
    }
    if (lcd.ok() && (!screen_drawn || now - *screen_drawn >= 1.0)) {
        screen_drawn = now;
        spg::ScreenExtras x;
        x.time_synced = node->wall(now).has_value();
        x.sms_enabled = !cfg.sms_recipients.empty();
        spg::ScreenLines l = screen.render(node->last ? &*node->last : nullptr, x, now);
        // the edge's message (fan change, chick down, no vision, backup server) over the usual pages, but
        // never over a dead link: without the Pi the screen says so itself
        if (auto d = node->display(now); d && node->link_up()) l = {spg::fit_line(d->l1), spg::fit_line(d->l2)};
        lcd.show(l.l1, l.l2);
    }
#endif
    loop_wdt.feed(mono());
    esp_task_wdt_reset();
    delay(20);
}
#endif
