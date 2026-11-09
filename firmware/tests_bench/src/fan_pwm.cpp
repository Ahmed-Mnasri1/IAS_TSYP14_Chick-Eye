// Steps the fan through several speeds. PWM goes to minimum before the relay closes, as at boot.
#include "bench_pins.h"

static const int STEPS[] = {20, 40, 60, 80, 100, 60, 20};

void setup() {
    Serial.begin(115200);
    relay_begin();
    fan_pwm_begin(20);
    delay(100);
    relay_close();
    Serial.println("PWM a 20 %, puis relais ferme");
}

void loop() {
    for (int pct : STEPS) {
        fan_pwm_set_pct(pct);
        Serial.printf("PWM %d %%\n", pct);
        delay(6000);
    }
}
