// Hardware abstraction layer: the same interfaces as edge/spg/controller/hal.py.
// Real drivers: firmware/src/drivers.cpp (SHT31, DHT22, PWM fan with optional relay, tachometer,
// optional PC817 mains sense, optional DS18B20, battery voltage); the native tests use replay drivers.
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

// Speed of the fan from its tachometer output (2 pulses per turn).
class Tachometer {
public:
    virtual ~Tachometer() = default;
    virtual bool read_rpm(double& rpm) = 0;   // false when it cannot be read; 0 for a stopped fan
};

// Mains sense (PC817). Optional: nullptr on the battery-only build -> mains_ok is null.
class PowerMonitor {
public:
    virtual ~PowerMonitor() = default;
    virtual bool mains_ok() = 0;
};

// 12 V battery voltage through a divider on an ADC pin. Optional.
class BatteryMonitor {
public:
    virtual ~BatteryMonitor() = default;
    virtual bool read_v(double& v) = 0;   // false when it cannot be read
};

class SmsModem {
public:
    virtual ~SmsModem() = default;
    virtual bool send(const std::string& to, const std::string& text) = 0;
    // false while no SMS can leave (GSM modem not registered, phone gateway unreachable)
    virtual bool ready() { return true; }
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
    Tachometer* tach = nullptr;
    PowerMonitor* power = nullptr;        // optional (no mains sense on the battery-only build)
    BatteryMonitor* battery = nullptr;    // optional
    SmsModem* sms = nullptr;
    TempProbe* ref_probe = nullptr;       // optional
    TempProbe* outdoor_probe = nullptr;   // optional
};

}  // namespace spg
