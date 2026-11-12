// Real drivers for the HAL of lib/spg_safety/src/hal.h, taken from the bench sketches in
// firmware/tests_bench/ (same pins: tests_bench/include/bench_pins.h, checked against the README by
// edge/tests/test_wiring_docs.py). None of them blocks the safety loop for more than ~50 ms.
#pragma once
#ifndef SPG_NATIVE

#include <Arduino.h>
#include <DallasTemperature.h>
#include <OneWire.h>

#include "hal.h"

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

// 4-wire PWM fan (25 kHz) behind a relay. begin() opens the relay and sets the PWM to the minimum
// before anything else; the relay closes only after the PWM has its value (as the bench sketch).
class PwmRelayFan : public Actuator {
public:
    void begin(double first_pct);
    void set_pct(double pct) override;

private:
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
