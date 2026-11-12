#ifndef SPG_NATIVE
#include "drivers.h"

#include <Wire.h>

#include "bench_pins.h"

#ifndef SPG_MAINS_PRESENT_LEVEL
#define SPG_MAINS_PRESENT_LEVEL LOW
#endif

namespace spg {

// ---- SHT31 ---------------------------------------------------------------------------------
static uint8_t crc8(const uint8_t* data, int len) {
    uint8_t crc = 0xFF;
    for (int i = 0; i < len; ++i) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; ++bit) crc = (crc & 0x80) ? (crc << 1) ^ 0x31 : crc << 1;
    }
    return crc;
}

bool Sht31::read(double& t_c, double& rh_pct) {
    Wire.beginTransmission(addr_);
    Wire.write(0x24);   // single shot, high repeatability, no clock stretching
    Wire.write(0x00);
    if (Wire.endTransmission() != 0) return false;
    delay(20);          // measurement takes up to 15 ms
    if (Wire.requestFrom(addr_, static_cast<uint8_t>(6)) != 6) return false;
    uint8_t b[6];
    for (auto& v : b) v = Wire.read();
    if (crc8(b, 2) != b[2] || crc8(b + 3, 2) != b[5]) return false;
    t_c = -45.0 + 175.0 * ((b[0] << 8) | b[1]) / 65535.0;
    rh_pct = 100.0 * ((b[3] << 8) | b[4]) / 65535.0;
    return true;
}

// ---- DS18B20 -------------------------------------------------------------------------------
void Ds18b20Probe::begin() {
    dt_.begin();
    dt_.setWaitForConversion(false);   // requestTemperatures() returns at once
    last_search_ms_ = millis();
}

bool Ds18b20Probe::read_c(double& t_c) {
    uint32_t now = millis();
    if (pending_ && now - requested_ms_ >= 800) {
        float v = dt_.getTempCByIndex(0);
        pending_ = false;
        if (v != DEVICE_DISCONNECTED_C) {
            last_c_ = v;           // 85.0 (the power-on value) is rejected by the safety controller
            last_ok_ms_ = now;
            have_ = true;
        }
    }
    if (!pending_) {
        if (dt_.getDeviceCount() == 0 && now - last_search_ms_ >= 10000) {
            dt_.begin();           // a probe plugged in later is found within 10 s
            dt_.setWaitForConversion(false);
            last_search_ms_ = now;
        }
        if (dt_.getDeviceCount() > 0) {
            dt_.requestTemperatures();
            requested_ms_ = now;
            pending_ = true;
        }
    }
    if (have_ && now - last_ok_ms_ <= 15000) {
        t_c = last_c_;
        return true;
    }
    return false;                  // unplugged or failing for 15 s: reported as null
}

// ---- Fan: PWM + relay ----------------------------------------------------------------------
void PwmRelayFan::begin(double first_pct) {
    relay_begin();                 // relay open: its level is set before the pin becomes an output
    fan_pwm_begin(static_cast<int>(first_pct + 0.5));
}

void PwmRelayFan::set_pct(double pct) {
    if (pct <= 0) {
        relay_open();              // a PWM fan still turns at 0 % duty: only the relay stops it
        closed_ = false;
        fan_pwm_set_pct(0);
        return;
    }
    fan_pwm_set_pct(static_cast<int>(pct + 0.5));
    if (!closed_) {
        relay_close();             // after the PWM has its value
        closed_ = true;
    }
}

// ---- Tachometer ----------------------------------------------------------------------------
static volatile uint32_t g_tach_pulses = 0;
static volatile int64_t g_tach_last_us = 0;

static void IRAM_ATTR on_tach() {
    int64_t t = esp_timer_get_time();
    if (t - g_tach_last_us >= 1000) {   // 3000 rpm is one pulse every 10 ms: shorter edges are noise
        g_tach_last_us = t;
        g_tach_pulses = g_tach_pulses + 1;
    }
}

void TachInput::begin() {
    pinMode(PIN_TACH, INPUT);
    attachInterrupt(digitalPinToInterrupt(PIN_TACH), on_tach, FALLING);
    last_ms_ = millis();
}

bool TachInput::read_rpm(double& rpm) {
    uint32_t now = millis();
    uint32_t elapsed = now - last_ms_;
    if (elapsed < 500) {           // read again too soon: keep the last value
        rpm = last_rpm_;
        return true;
    }
    noInterrupts();
    uint32_t n = g_tach_pulses;
    g_tach_pulses = 0;
    interrupts();
    last_ms_ = now;
    last_rpm_ = n * 60000.0 / (2.0 * elapsed);   // 2 pulses per turn
    rpm = last_rpm_;
    return true;
}

// ---- Mains ---------------------------------------------------------------------------------
static volatile int64_t g_mains_edge_us = -1000000;

static void IRAM_ATTR on_mains_edge() { g_mains_edge_us = esp_timer_get_time(); }

void MainsInput::begin() {
    pinMode(PIN_MAINS, INPUT_PULLUP);
    attachInterrupt(digitalPinToInterrupt(PIN_MAINS), on_mains_edge, CHANGE);
}

bool MainsInput::mains_ok() {
    if (esp_timer_get_time() - g_mains_edge_us < 100000) return true;   // 50 Hz edges: every 10 ms
    return digitalRead(PIN_MAINS) == SPG_MAINS_PRESENT_LEVEL;
}

}  // namespace spg
#endif
