// Shows what the mains detection module's output does, with mains on and off.
// Some modules give a steady level, others a 50 Hz square wave while mains is present.
#include "bench_pins.h"

static volatile uint32_t edges = 0;

static void IRAM_ATTR on_edge() { edges = edges + 1; }

void setup() {
    Serial.begin(115200);
    pinMode(PIN_MAINS, INPUT_PULLUP);
    attachInterrupt(digitalPinToInterrupt(PIN_MAINS), on_edge, CHANGE);
}

void loop() {
    noInterrupts();
    edges = 0;
    interrupts();
    delay(1000);
    uint32_t n = edges;
    int level = digitalRead(PIN_MAINS);
    if (n > 20) Serial.printf("GPIO33 oscille (%u fronts/s) : signal 50 Hz\n", n);
    else Serial.printf("GPIO33 stable au niveau %s (%u fronts/s)\n", level ? "HAUT" : "BAS", n);
}
