// What is physically fitted on the controller. The defaults are the pilot (docs/hardware/, 2026-11-20,
// updated 2026-11-28): 3S Li-ion 12 V pack + BMS, one DHT22 as the only probe, a 20x2 I2C status
// LCD, a 4-pin PWM fan with no relay, no mains sense, no DS18B20, battery voltage measured. Other builds override these with
// -D flags in firmware/platformio.ini (env esp32dev_full = the earlier mains-powered design).
//
// Pins: tests_bench/include/bench_pins.h (the map of firmware/README.md).
#pragma once

#define SPG_SENSOR1_SHT31 1   // an SHT31 at 0x44
#define SPG_SENSOR1_DHT22 2   // a DHT22 / AM2302 on SPG_DHT_PIN

#define SPG_SENSOR2_NONE 0
#define SPG_SENSOR2_SHT31 1   // a second SHT31 at 0x45
#define SPG_SENSOR2_DHT22 2   // a DHT22 / AM2302 on SPG_DHT_PIN

// Control probe s1. The pilot runs on the DHT22 alone (2026-11-28: the SHT31 is left out, see
// docs/wiring/pilot_wiring.html). Env esp32dev_sht31 puts an SHT31 back as s1 with the DHT22 as s2.
#ifndef SPG_HW_SENSOR1
#define SPG_HW_SENSOR1 SPG_SENSOR1_DHT22
#endif

// Second T/RH probe, fused with s1 (mean of the valid ones, "degraded" if they disagree by more than
// sensors.max_disagreement_c). With none, as on the pilot, a single failure = no sensor: the
// controller holds the last fan % (never under minimum ventilation) and raises sensor_failure.
#ifndef SPG_HW_SENSOR2
#define SPG_HW_SENSOR2 SPG_SENSOR2_NONE
#endif

#if SPG_HW_SENSOR1 == SPG_SENSOR1_DHT22 && SPG_HW_SENSOR2 == SPG_SENSOR2_DHT22
#error "two DHT22 need two pins: only SPG_DHT_PIN exists"
#endif

// DHT22 data pin. GPIO4 on the DevKitC (PIN_DHT in bench_pins.h). On LilyGO boards GPIO4 may drive
// their own screen: env esp32dev_lilygo moves the DHT22 to GPIO27.
#ifndef SPG_DHT_PIN
#define SPG_DHT_PIN PIN_DHT
#endif

// 20x2 status LCD with a PCF8574 I2C backpack on the I2C pins (GPIO21/22), library hd44780
// (hd44780_I2Cexp: finds the address and the backpack wiring itself). Display only: if it is
// missing or fails, the controller runs exactly the same. Text: lib/spg_safety/src/status_screen.h.
#ifndef SPG_HW_LCD
#define SPG_HW_LCD 1
#endif

// Relay on the fan's 12 V (GPIO26). Without it the fan cannot be stopped, only slowed down: the
// safety layer never asks for less than minimum ventilation (20 %), so nothing is lost in normal
// use, but fan_stuck_on can never be raised and a fan stuck at full speed cannot be cut.
#ifndef SPG_HW_RELAY
#define SPG_HW_RELAY 0
#endif

// Fan tachometer on GPIO34. 0 = a 2-wire fan (no TACH wire): the controller cannot check the fan's
// speed, so fan_stopped and fan_stuck_on are never raised and the fan counts as running while it is
// commanded on. With a 2-wire fan, also build with SPG_HW_FAN_PWM_INVERTED=0 (env esp32dev_2wire).
#ifndef SPG_HW_TACH
#define SPG_HW_TACH 1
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

// UART2 link pins: GPIO16/17 on the DevKitC (PIN_LINK_RX/TX). The LilyGO bench board uses GPIO13/33
// (env esp32dev_lilygo_2wire, tested 2026-11-30 against the Pi's pins 8/10, GND on pin 14): free
// there because it has no DS18B20 and no mains sense (main.cpp refuses to build if they clash).
#ifndef SPG_LINK_RX_PIN
#define SPG_LINK_RX_PIN PIN_LINK_RX   // receives from the Pi's TXD (GPIO14, header pin 8)
#endif
#ifndef SPG_LINK_TX_PIN
#define SPG_LINK_TX_PIN PIN_LINK_TX   // sends to the Pi's RXD (GPIO15, header pin 10)
#endif

#if SPG_LINK_UART2 && (defined(SPG_SMS_BACKEND_SIM800L) || defined(SPG_SMS_FORCE_SIM800L))
#error "SPG_LINK_UART2 and the SIM800L both use Serial2: choose one"
#endif
