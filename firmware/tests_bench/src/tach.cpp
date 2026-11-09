// Reads the fan speed from the tachometer (2 pulses per turn) at several PWM values, then with
// the relay open: the speed must fall to 0. Use the values to calibrate fan_monitor.rpm_per_pct.
#include "bench_pins.h"

static volatile uint32_t pulses = 0;
static volatile int64_t last_us = 0;

static void IRAM_ATTR on_pulse() {
    int64_t t = esp_timer_get_time();
    if (t - last_us >= 1000) {          // 3000 rpm is one pulse every 10 ms: shorter edges are noise
        last_us = t;
        pulses = pulses + 1;
    }
}

static void measure(const char* label, int seconds) {
    for (int s = 0; s < seconds; ++s) {
        noInterrupts();
        pulses = 0;
        interrupts();
        delay(1000);
        uint32_t n = pulses;
        Serial.printf("%-16s %3u impulsions/s  ->  %5u tr/min\n", label, n, n * 60 / 2);
    }
}

void setup() {
    Serial.begin(115200);
    relay_begin();
    fan_pwm_begin(20);
    pinMode(PIN_TACH, INPUT);           // GPIO34 has no internal pull-up: the 10 k resistor is required
    attachInterrupt(digitalPinToInterrupt(PIN_TACH), on_pulse, FALLING);
}

void loop() {
    relay_close();
    delay(3000);                        // spin-up
    for (int pct : {20, 50, 100}) {
        fan_pwm_set_pct(pct);
        delay(4000);
        char label[16];
        snprintf(label, sizeof label, "PWM %d %%", pct);
        measure(label, 4);
    }
    fan_pwm_set_pct(20);
    relay_open();
    delay(5000);
    measure("relais ouvert", 3);        // expected: 0
    Serial.println();
}
