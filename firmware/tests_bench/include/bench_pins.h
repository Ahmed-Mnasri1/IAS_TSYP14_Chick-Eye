// The pin map of firmware/README.md, for the bench sketches and the firmware.
// edge/tests/test_wiring_docs.py checks that these values agree with the README, the guide and Wokwi.
#pragma once

#include <Arduino.h>

// Pilot parts (docs/hardware/, 2026-11-20)
constexpr int PIN_SDA = 21;       // SHT31, I2C, 3.3 V pull-ups only
constexpr int PIN_SCL = 22;
constexpr int PIN_DHT = 4;        // DHT22 data, 10 k pull-up to 3V3
constexpr int PIN_FAN_PWM = 25;   // fan PWM through the NPN stage (inverted)
constexpr int PIN_TACH = 34;      // fan tachometer, 10 k pull-up to 3V3 (input-only pin)
constexpr int PIN_BATTERY = 39;   // 12 V battery through 47 k / 10 k (input-only pin, ADC1)

// Optional parts, not on the pilot (each has a SPG_HW_* switch in firmware/include/spg_hardware.h)
constexpr int PIN_ONEWIRE = 13;   // DS18B20 reference probe
constexpr int PIN_RELAY = 26;     // relay on the fan's 12 V
constexpr int PIN_MAINS = 33;     // PC817 mains sense
constexpr int PIN_LINK_RX = 16;   // UART2 link to the Pi's TXD (GPIO14), option SPG_LINK_UART2
constexpr int PIN_LINK_TX = 17;   // UART2 link to the Pi's RXD (GPIO15)

// Later option only (not bought, not wired): a SIM800L on UART2. Shares GPIO16/17 with the UART2 link.
constexpr int SIM800L_RX = 16;    // ESP32 receives here: goes to the modem's TXD
constexpr int SIM800L_TX = 17;    // ESP32 sends here: goes to the modem's RXD
constexpr int SIM800L_RST = 18;

constexpr uint8_t SHT31_ADDR_1 = 0x44;
constexpr uint8_t SHT31_ADDR_2 = 0x45;   // only with a second SHT31 (esp32dev_full)

// The relay module is active low: LOW closes the contact.
inline void relay_open() { digitalWrite(PIN_RELAY, HIGH); }
inline void relay_close() { digitalWrite(PIN_RELAY, LOW); }

inline void relay_begin() {
    relay_open();                 // set the level first, so the contact does not click at start-up
    pinMode(PIN_RELAY, OUTPUT);
}

// Board overrides (env esp32dev_lilygo*): the pins above are the DevKitC map.
#ifndef SPG_FAN_PWM_PIN
#define SPG_FAN_PWM_PIN PIN_FAN_PWM
#endif
#ifndef SPG_I2C_SDA
#define SPG_I2C_SDA PIN_SDA
#endif
#ifndef SPG_I2C_SCL
#define SPG_I2C_SCL PIN_SCL
#endif

constexpr int FAN_PWM_CHANNEL = 0;
#ifndef SPG_FAN_PWM_HZ
#define SPG_FAN_PWM_HZ 25000   // 4-pin fans want 25 kHz; a 2-wire fan switched on its ground may prefer ~100 Hz
#endif
constexpr int FAN_PWM_HZ = SPG_FAN_PWM_HZ;
constexpr int FAN_PWM_BITS = 8;

#ifndef SPG_HW_FAN_PWM_INVERTED
#define SPG_HW_FAN_PWM_INVERTED 1   // NPN open-collector stage: see firmware/include/spg_hardware.h
#endif

// A fan switched by a relay module cannot follow PWM (a relay clicks at most a few times a second).
// SPG_FAN_RELAY_CYCLE_MS > 0 replaces the PWM by a slow on/off cycle of that period: 20 % = on for
// 20 % of each cycle (1.2 s out of 6 s), 100 % = always on, 0 % = off. Relay input active HIGH
// (SPG_HW_FAN_PWM_INVERTED=0) or LOW (=1).
#ifndef SPG_FAN_RELAY_CYCLE_MS
#define SPG_FAN_RELAY_CYCLE_MS 0
#endif

#if SPG_FAN_RELAY_CYCLE_MS > 0
#include <esp_timer.h>

static volatile int g_fan_relay_pct = 0;

static void fan_relay_tick(void*) {
    static uint32_t phase_ms = 0;
    phase_ms = (phase_ms + 100) % SPG_FAN_RELAY_CYCLE_MS;
    int pct = g_fan_relay_pct;
    bool on = pct >= 100 || (pct > 0 && phase_ms < static_cast<uint32_t>(pct) * SPG_FAN_RELAY_CYCLE_MS / 100);
    digitalWrite(SPG_FAN_PWM_PIN, (on != static_cast<bool>(SPG_HW_FAN_PWM_INVERTED)) ? HIGH : LOW);
}

inline void fan_pwm_set_pct(int pct) {
    if (pct < 0) pct = 0;
    if (pct > 100) pct = 100;
    g_fan_relay_pct = pct;
}

inline void fan_pwm_begin(int pct) {
    fan_pwm_set_pct(pct);
    digitalWrite(SPG_FAN_PWM_PIN, SPG_HW_FAN_PWM_INVERTED ? HIGH : LOW);   // relay open until the first tick
    pinMode(SPG_FAN_PWM_PIN, OUTPUT);
    esp_timer_create_args_t args = {};
    args.callback = fan_relay_tick;
    args.name = "fan_relay";
    esp_timer_handle_t timer;
    if (esp_timer_create(&args, &timer) == ESP_OK) esp_timer_start_periodic(timer, 100000);   // 100 ms
}
#else
// A 2-wire fan driven through a power stage (IBT-2 / BTS7960, MOSFET module) stalls below some duty.
// SPG_FAN_MIN_DUTY > 0 maps every request above 0 % onto [SPG_FAN_MIN_DUTY, 100] %, so the safety
// layer's 20 % minimum ventilation still turns the fan; 0 % stays off. Find the value with the
// fan_pwm bench sketch (the lowest duty where the fan still starts from standstill).
#ifndef SPG_FAN_MIN_DUTY
#define SPG_FAN_MIN_DUTY 0
#endif

// pct = the duty the fan sees on its PWM pin. With the NPN stage the GPIO is the inverse.
inline void fan_pwm_set_pct(int pct) {
    if (pct < 0) pct = 0;
    if (pct > 100) pct = 100;
    if (pct > 0 && SPG_FAN_MIN_DUTY > 0) pct = SPG_FAN_MIN_DUTY + (pct * (100 - SPG_FAN_MIN_DUTY) + 50) / 100;
    int gpio_pct = SPG_HW_FAN_PWM_INVERTED ? 100 - pct : pct;
    ledcWrite(FAN_PWM_CHANNEL, (gpio_pct * ((1 << FAN_PWM_BITS) - 1)) / 100);
}

inline void fan_pwm_begin(int pct) {
    ledcSetup(FAN_PWM_CHANNEL, FAN_PWM_HZ, FAN_PWM_BITS);
    fan_pwm_set_pct(pct);         // the duty first, then the pin: no full-speed pulse at start-up
    ledcAttachPin(SPG_FAN_PWM_PIN, FAN_PWM_CHANNEL);
}
#endif
