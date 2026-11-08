// Hardware abstraction layer: the same interfaces as edge/spg/controller/hal.py.
// Real drivers (SHT31/DHT22, PWM fan + tachometer, ACS712, PC817, SIM800L, DS18B20) come in
// Step 12; the native tests use replay drivers.
#pragma once

#include <string>
#include <vector>

namespace spg {

class THSensor {
public:
    virtual ~THSensor() = default;
    virtual const char* id() const = 0;
    // false when the bus read failed (Python: None)
    virtual bool read(double& t_c, double& rh_pct) = 0;
};

class Actuator {
public:
    virtual ~Actuator() = default;
    virtual void set_pct(double pct) = 0;   // 0-100: PWM duty, or relay stages
};

class CurrentSensor {
public:
    virtual ~CurrentSensor() = default;
    virtual bool read_amps(double& amps) = 0;
};

class PowerMonitor {
public:
    virtual ~PowerMonitor() = default;
    virtual bool mains_ok() = 0;
};

class SmsModem {
public:
    virtual ~SmsModem() = default;
    virtual bool send(const std::string& to, const std::string& text) = 0;
};

// Temperature-only probe (proposed D8: DS18B20 on 1-Wire). KPI and context only.
class TempProbe {
public:
    virtual ~TempProbe() = default;
    virtual bool read_c(double& t_c) = 0;
};

struct ControllerHal {
    std::vector<THSensor*> sensors;
    std::vector<Actuator*> fans;          // only the "fan" actuator kind exists
    CurrentSensor* current = nullptr;
    PowerMonitor* power = nullptr;
    SmsModem* sms = nullptr;
    TempProbe* ref_probe = nullptr;       // optional
    TempProbe* outdoor_probe = nullptr;   // optional
};

}  // namespace spg
