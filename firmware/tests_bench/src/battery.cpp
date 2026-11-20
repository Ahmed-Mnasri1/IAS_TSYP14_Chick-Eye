// Reads the 12 V battery through the 47 k / 10 k divider on GPIO39, as the firmware does.
// Pass: within 0.1 V of a multimeter on the BMS's P+ / P-. Otherwise build the firmware with
// -DSPG_BATT_CAL=<multimeter / reading>.
#include "bench_pins.h"
#include "dht22.h"

void setup() {
    Serial.begin(115200);
    analogSetPinAttenuation(PIN_BATTERY, ADC_11db);
}

void loop() {
    uint32_t sum_mv = 0;
    for (int i = 0; i < 16; ++i) sum_mv += analogReadMilliVolts(PIN_BATTERY);
    double pin_v = sum_mv / 16.0 / 1000.0;
    double vbat = spg::battery_volts_from_pin_mv(sum_mv / 16.0, 47.0, 10.0);
    Serial.printf("broche : %.3f V  batterie : %.2f V (3S : 12,6 V pleine, alerte 11,1 V, critique 10,5 V)\n",
                  pin_v, vbat);
    if (pin_v > 2.6) Serial.println("ATTENTION : plus de 2,6 V sur la broche, verifie le pont diviseur");
    delay(2000);
}
