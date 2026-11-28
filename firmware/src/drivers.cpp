#ifndef SPG_NATIVE
#include "drivers.h"

#include <Wire.h>

#include "bench_pins.h"
#include "dht22.h"

#if SPG_HW_LCD
#include <hd44780.h>
#include <hd44780ioClass/hd44780_I2Cexp.h>
#endif

#ifndef SPG_BATT_CAL
#define SPG_BATT_CAL 1.0   // multimeter / reading, from the `battery` bench sketch
#endif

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

// ---- DHT22 ---------------------------------------------------------------------------------
static portMUX_TYPE g_dht_mux = portMUX_INITIALIZER_UNLOCKED;

void Dht22::begin() {
    pinMode(pin_, INPUT_PULLUP);
    last_try_ms_ = millis();          // the sensor needs ~1 s after power-up
}

// Waits while the line is at `level`; false after timeout_us.
static bool dht_wait_while(int pin, int level, int64_t timeout_us, int64_t& took_us) {
    int64_t t0 = esp_timer_get_time();
    while (digitalRead(pin) == level) {
        if (esp_timer_get_time() - t0 > timeout_us) return false;
    }
    took_us = esp_timer_get_time() - t0;
    return true;
}

bool Dht22::sample(uint8_t frame[5]) {
    for (int i = 0; i < 5; ++i) frame[i] = 0;
    pinMode(pin_, OUTPUT);
    digitalWrite(pin_, LOW);          // start: at least 1 ms low
    delayMicroseconds(1100);
    bool ok = true;
    int64_t us = 0;
    portENTER_CRITICAL(&g_dht_mux);   // ~5 ms: the bit timings are 26-70 us
    pinMode(pin_, INPUT_PULLUP);
    ok = dht_wait_while(pin_, HIGH, 200, us)       // sensor pulls low
         && dht_wait_while(pin_, LOW, 120, us)     // 80 us low
         && dht_wait_while(pin_, HIGH, 120, us);   // 80 us high
    for (int i = 0; ok && i < 40; ++i) {
        ok = dht_wait_while(pin_, LOW, 90, us);    // 50 us low before each bit
        if (ok) ok = dht_wait_while(pin_, HIGH, 110, us);   // 26-28 us = 0, 70 us = 1
        if (ok && us > 45) frame[i / 8] |= static_cast<uint8_t>(0x80 >> (i % 8));
    }
    portEXIT_CRITICAL(&g_dht_mux);
    return ok;
}

bool Dht22::read(double& t_c, double& rh_pct) {
    uint32_t now = millis();
    if (now - last_try_ms_ >= 2000) {    // the DHT22 cannot be sampled faster than every 2 s
        last_try_ms_ = now;
        uint8_t f[5];
        double t = 0, rh = 0;
        if (sample(f) && dht22_decode(f, t, rh)) {
            t_ = t;
            rh_ = rh;
            have_ = true;
            last_ok_ms_ = now;
        }
    }
    if (have_ && now - last_ok_ms_ <= 10000) {
        t_c = t_;
        rh_pct = rh_;
        return true;
    }
    return false;                     // unplugged or failing: the safety layer marks it invalid
}

// ---- Battery --------------------------------------------------------------------------------
void BatteryAdc::begin() { analogSetPinAttenuation(PIN_BATTERY, ADC_11db); }

bool BatteryAdc::read_v(double& v) {
    uint32_t sum = 0;
    for (int i = 0; i < 16; ++i) sum += analogReadMilliVolts(PIN_BATTERY);
    v = battery_volts_from_pin_mv(sum / 16.0, SPG_BATT_R_TOP_KOHM, SPG_BATT_R_BOTTOM_KOHM) * SPG_BATT_CAL;
    return true;                      // an open divider reads ~0 V: power_loss, as a cut 12 V line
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

// ---- Fan: PWM, optional relay -------------------------------------------------------------
void PwmFan::begin(double first_pct) {
    if (relay_) relay_begin();     // relay open: its level is set before the pin becomes an output
    fan_pwm_begin(static_cast<int>(first_pct + 0.5));
}

void PwmFan::set_pct(double pct) {
    if (pct <= 0) {
        if (relay_) {
            relay_open();          // a PWM fan still turns at 0 % duty: only the relay stops it
            closed_ = false;
        }
        fan_pwm_set_pct(0);
        return;
    }
    fan_pwm_set_pct(static_cast<int>(pct + 0.5));
    if (relay_ && !closed_) {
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

// ---- status LCD ----------------------------------------------------------------------------
#if SPG_HW_LCD
static hd44780_I2Cexp lcd;   // auto-locates the PCF8574 (0x20-0x27, 0x38-0x3F) and its pin wiring

bool LcdScreen::begin() {
    int status = lcd.begin(20, 2);   // Wire is already started on GPIO21/22
    ok_ = status == 0;
    if (!ok_) {
        Serial.printf("LCD: none found (hd44780 status %d): the controller runs without it\n", status);
        return false;
    }
    lcd.backlight();
    lcd.clear();
    return true;
}

void LcdScreen::show(const std::string& l1, const std::string& l2) {
    if (!ok_) return;
    const std::string* lines[2] = {&l1, &l2};
    for (int row = 0; row < 2; ++row) {
        if (*lines[row] == shown_[row]) continue;
        lcd.setCursor(0, row);
        lcd.write(reinterpret_cast<const uint8_t*>(lines[row]->data()), lines[row]->size());
        shown_[row] = *lines[row];
    }
}
#else
bool LcdScreen::begin() { return false; }
void LcdScreen::show(const std::string&, const std::string&) {}
#endif

}  // namespace spg
#endif
