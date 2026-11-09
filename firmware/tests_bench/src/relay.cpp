// Closes and opens the relay every 2 seconds. Expected: a click, and continuity COM-NO when closed.
#include "bench_pins.h"

void setup() {
    Serial.begin(115200);
    relay_begin();
}

void loop() {
    relay_close();
    Serial.println("relais FERME (IN1 = 0, COM relie a NO)");
    delay(2000);
    relay_open();
    Serial.println("relais OUVERT (IN1 = 1, COM separe de NO)");
    delay(2000);
}
