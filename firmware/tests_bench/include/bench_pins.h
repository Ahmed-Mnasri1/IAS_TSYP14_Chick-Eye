// The pin map of firmware/README.md, for the bench sketches.
// edge/tests/test_wiring_docs.py checks that these values agree with the README and Wokwi.
#pragma once

#include <Arduino.h>

constexpr int PIN_SDA = 21;
constexpr int PIN_SCL = 22;
constexpr int PIN_ONEWIRE = 13;
constexpr int PIN_FAN_PWM = 25;
constexpr int PIN_RELAY = 26;
constexpr int PIN_MAINS = 33;
constexpr int PIN_TACH = 34;
constexpr int PIN_BATTERY = 39;
constexpr int PIN_GSM_RX = 16;   // ESP32 receives here: goes to the modem's TXD
constexpr int PIN_GSM_TX = 17;   // ESP32 sends here: goes to the modem's RXD
constexpr int PIN_GSM_RST = 18;

constexpr uint8_t SHT31_ADDR_1 = 0x44;
constexpr uint8_t SHT31_ADDR_2 = 0x45;

// The relay module is active low: LOW closes the contact.
inline void relay_open() { digitalWrite(PIN_RELAY, HIGH); }
inline void relay_close() { digitalWrite(PIN_RELAY, LOW); }

inline void relay_begin() {
    relay_open();                 // set the level first, so the contact does not click at start-up
    pinMode(PIN_RELAY, OUTPUT);
}

constexpr int FAN_PWM_CHANNEL = 0;
constexpr int FAN_PWM_HZ = 25000;
constexpr int FAN_PWM_BITS = 8;

inline void fan_pwm_set_pct(int pct) {
    ledcWrite(FAN_PWM_CHANNEL, (pct * ((1 << FAN_PWM_BITS) - 1)) / 100);
}

inline void fan_pwm_begin(int pct) {
    ledcSetup(FAN_PWM_CHANNEL, FAN_PWM_HZ, FAN_PWM_BITS);
    ledcAttachPin(PIN_FAN_PWM, FAN_PWM_CHANNEL);
    fan_pwm_set_pct(pct);
}
