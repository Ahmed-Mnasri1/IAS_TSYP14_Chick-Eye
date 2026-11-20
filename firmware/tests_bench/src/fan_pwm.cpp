// Steps the fan through several speeds. Pilot: no relay, PWM through the NPN stage (inverted in
// bench_pins.h). Build with -DSPG_HW_FAN_PWM_INVERTED=0 only if the PWM wire goes straight to GPIO25.
#include "bench_pins.h"

static const int STEPS[] = {20, 40, 60, 80, 100, 60, 20, 0};

void setup() {
    Serial.begin(115200);
    fan_pwm_begin(20);
    Serial.printf("PWM a 20 %% (etage NPN : %s)\n", SPG_HW_FAN_PWM_INVERTED ? "oui, logique inversee" : "non");
}

void loop() {
    for (int pct : STEPS) {
        fan_pwm_set_pct(pct);
        Serial.printf("PWM %d %%%s\n", pct, pct == 0 ? " (sans relais : le ventilateur peut continuer a tourner)" : "");
        delay(6000);
    }
}
