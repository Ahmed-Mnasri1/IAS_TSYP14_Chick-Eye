// Reads the battery voltage through the 100 k / 100 k divider on GPIO39.
#include "bench_pins.h"

void setup() {
    Serial.begin(115200);
    analogSetPinAttenuation(PIN_BATTERY, ADC_11db);
}

void loop() {
    uint32_t sum_mv = 0;
    for (int i = 0; i < 32; ++i) sum_mv += analogReadMilliVolts(PIN_BATTERY);
    float vbat = 2.0f * (sum_mv / 32) / 1000.0f;
    Serial.printf("batterie : %.2f V (attendu entre 3.0 et 4.2 V)\n", vbat);
    delay(2000);
}
