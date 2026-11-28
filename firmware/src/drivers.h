// Real drivers for the HAL of lib/spg_safety/src/hal.h, taken from the bench sketches in
// firmware/tests_bench/ (same pins: tests_bench/include/bench_pins.h, checked against the README by
// edge/tests/test_wiring_docs.py). None of them blocks the safety loop for more than ~50 ms.
#pragma once
#ifndef SPG_NATIVE

#include <Arduino.h>
#include <DallasTemperature.h>
#include <OneWire.h>

#include <string>

#include "hal.h"
#include "spg_hardware.h"

namespace spg {

// SHT31 on I2C, single shot, high repeatability, CRC checked. No external library.
class Sht31 : public THSensor {
public:
    Sht31(const char* id, uint8_t addr) : id_(id), addr_(addr) {}
    const char* id() const override { return id_; }
    bool read(double& t_c, double& rh_pct) override;

private:
    const char* id_;
    uint8_t addr_;
};

// DHT22 / AM2302 on one GPIO (10 k pull-up to 3V3, powered from 3V3). Bit-banged, no library:
// ~5 ms with interrupts off per read. It may be sampled every 2 s at most: a read sooner returns
// the last good frame while it is under 10 s old. Frame decoding: lib/spg_safety/src/dht22.h.
class Dht22 : public THSensor {
public:
    Dht22(const char* id, int pin) : id_(id), pin_(pin) {}
    void begin();
    const char* id() const override { return id_; }
    bool read(double& t_c, double& rh_pct) override;

private:
    bool sample(uint8_t frame[5]);
    const char* id_;
    int pin_;
    uint32_t last_try_ms_ = 0, last_ok_ms_ = 0;
    bool have_ = false;
    double t_ = 0, rh_ = 0;
};

// 12 V battery voltage through a divider on an ADC1 pin (GPIO39). 16 samples averaged; the ESP32's
// eFuse calibration is applied by analogReadMilliVolts. Check against a multimeter at the bench
// (`battery` sketch) and set SPG_BATT_CAL if they differ by more than 0.1 V.
class BatteryAdc : public BatteryMonitor {
public:
    void begin();
    bool read_v(double& v) override;
};

// DS18B20 reference probe (KPIs only). The conversion takes 750 ms, so it runs in the background:
// each read returns the last finished conversion and starts the next one.
class Ds18b20Probe : public TempProbe {
public:
    explicit Ds18b20Probe(int pin) : bus_(pin), dt_(&bus_) {}
    void begin();
    bool read_c(double& t_c) override;

private:
    OneWire bus_;
    DallasTemperature dt_;
    bool pending_ = false, have_ = false;
    uint32_t requested_ms_ = 0, last_ok_ms_ = 0, last_search_ms_ = 0;
    float last_c_ = 0;
};

// 4-wire PWM fan (25 kHz), with an optional relay on its 12 V (SPG_HW_RELAY). With the relay,
// begin() opens it and sets the PWM first; it closes only after the PWM has its value. Without it
// the fan cannot be stopped: 0 % only slows it to its own minimum (most PWM fans keep turning).
class PwmFan : public Actuator {
public:
    explicit PwmFan(bool has_relay) : relay_(has_relay) {}
    void begin(double first_pct);
    void set_pct(double pct) override;

private:
    bool relay_;
    bool closed_ = false;
};

// Tachometer: 2 pulses per turn on an input with a 10 k pull-up (GPIO34 has no internal one).
// Speed = pulses since the last read over the time since then.
class TachInput : public Tachometer {
public:
    void begin();
    bool read_rpm(double& rpm) override;

private:
    uint32_t last_ms_ = 0;
    double last_rpm_ = 0;
};

// 20x2 status LCD on a PCF8574 I2C backpack (SPG_HW_LCD). Display only: show() rewrites only a line
// that changed (~20 ms per line at 100 kHz), and does nothing if begin() found no screen.
class LcdScreen {
public:
    bool begin();
    void show(const std::string& l1, const std::string& l2);
    bool ok() const { return ok_; }

private:
    bool ok_ = false;
    std::string shown_[2];
};

// Mains detection (PC817 module). Some modules give a 50 Hz square wave while mains is present,
// others a steady level: mains counts as present on recent edges, or on the "present" level
// (SPG_MAINS_PRESENT_LEVEL, LOW by default: check it with the `mains` bench sketch).
class MainsInput : public PowerMonitor {
public:
    void begin();
    bool mains_ok() override;
};

}  // namespace spg

#endif
