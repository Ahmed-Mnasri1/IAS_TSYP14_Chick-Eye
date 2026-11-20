// What is physically fitted on the controller. The defaults are the parts we buy for the pilot
// (materiels/, 2026-11-20): 3S Li-ion 12 V pack + BMS, one SHT31 + one DHT22, a 4-pin PWM fan with
// no relay, no mains sense, no DS18B20, battery voltage measured. Other builds override these with
// -D flags in firmware/platformio.ini (env esp32dev_full = the earlier mains-powered design).
//
// Pins: tests_bench/include/bench_pins.h (the map of firmware/README.md).
#pragma once

#define SPG_SENSOR2_NONE 0
#define SPG_SENSOR2_SHT31 1   // a second SHT31 at 0x45
#define SPG_SENSOR2_DHT22 2   // a DHT22 / AM2302 on PIN_DHT

// Second T/RH probe, fused with the SHT31 like two probes (mean of the valid ones, "degraded" if
// they disagree by more than sensors.max_disagreement_c). With none, a single failure = no sensor.
#ifndef SPG_HW_SENSOR2
#define SPG_HW_SENSOR2 SPG_SENSOR2_DHT22
#endif

// Relay on the fan's 12 V (GPIO26). Without it the fan cannot be stopped, only slowed down: the
// safety layer never asks for less than minimum ventilation (20 %), so nothing is lost in normal
// use, but fan_stuck_on can never be raised and a fan stuck at full speed cannot be cut.
#ifndef SPG_HW_RELAY
#define SPG_HW_RELAY 0
#endif

// PC817 mains sense (GPIO33). Without it mains_ok is null and there is no power_loss from the
// mains; on the battery-only build the battery voltage gives power_loss (12 V line lost) instead.
#ifndef SPG_HW_MAINS_SENSE
#define SPG_HW_MAINS_SENSE 0
#endif

// DS18B20 reference probe (GPIO13, D8). KPIs only: without it t_ref_c is null and the KPIs use the
// control probes (and say so). Regulation is unchanged.
#ifndef SPG_HW_DS18B20
#define SPG_HW_DS18B20 0
#endif

// 12 V battery voltage on GPIO39 through a divider: battery_low, battery_critical, power_loss.
#ifndef SPG_HW_BATTERY
#define SPG_HW_BATTERY 1
#endif
#ifndef SPG_BATT_R_TOP_KOHM
#define SPG_BATT_R_TOP_KOHM 47.0      // battery + side
#endif
#ifndef SPG_BATT_R_BOTTOM_KOHM
#define SPG_BATT_R_BOTTOM_KOHM 10.0   // GND side: 12.6 V gives 2.21 V at the pin
#endif

// Fan PWM through an NPN transistor (open collector, see docs/wiring/guide.md): the logic is
// inverted, so the firmware writes 100 - duty. 0 = GPIO25 wired straight to the fan's PWM pin, only
// if that pin measures 3.3 V or less when left open.
#ifndef SPG_HW_FAN_PWM_INVERTED
#define SPG_HW_FAN_PWM_INVERTED 1
#endif

// Link to the Pi. 0 = the USB cable (D5, default). 1 = UART2 on GPIO16/17 to the Pi's own UART
// (GPIO14/15, 3.3 V), when the USB cable would join the buck's 5 V and the power bank's 5 V
// (no diode on the board's USB VBUS: see the guide). Excludes the SIM800L option (same pins).
#ifndef SPG_LINK_UART2
#define SPG_LINK_UART2 0
#endif

#if SPG_LINK_UART2 && (defined(SPG_SMS_BACKEND_SIM800L) || defined(SPG_SMS_FORCE_SIM800L))
#error "SPG_LINK_UART2 and the SIM800L both use GPIO16/17: choose one"
#endif
