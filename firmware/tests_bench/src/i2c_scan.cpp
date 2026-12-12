// Lists every device on the I2C bus. Pilot (docs/hardware/): one SHT31 at 0x44. A second SHT31 at 0x45
// is optional (build esp32dev_full).
#include <Wire.h>

#include "bench_pins.h"

void setup() {
    Serial.begin(115200);
    Wire.begin(PIN_SDA, PIN_SCL, 100000);
}

void loop() {
    bool first = false, second = false;
    int found = 0;
    Serial.println("\nScan I2C...");
    for (uint8_t addr = 1; addr < 127; ++addr) {
        Wire.beginTransmission(addr);
        if (Wire.endTransmission() == 0) {
            Serial.printf("  trouve : 0x%02X\n", addr);
            first |= addr == SHT31_ADDR_1;
            second |= addr == SHT31_ADDR_2;
            ++found;
        }
    }
    Serial.printf("%d appareil(s). 0x44 : %s, 0x45 (facultatif) : %s\n", found, first ? "OK" : "ABSENT",
                  second ? "OK" : "absent");
    Serial.println(first && found == (second ? 2 : 1) ? "RESULTAT : OK" : "RESULTAT : A VERIFIER");
    delay(3000);
}
