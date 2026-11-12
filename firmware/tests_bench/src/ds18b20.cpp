// Reads the DS18B20 reference probe on the 1-Wire bus.
#include <DallasTemperature.h>
#include <OneWire.h>

#include "bench_pins.h"

OneWire bus(PIN_ONEWIRE);
DallasTemperature probes(&bus);

void setup() {
    Serial.begin(115200);
    probes.begin();
}

void loop() {
    probes.begin();     // searches again, so a probe plugged in later is found
    int n = probes.getDeviceCount();
    Serial.printf("sondes trouvees : %d (attendu : 1)\n", n);
    if (n > 0) {
        probes.requestTemperatures();
        float t = probes.getTempCByIndex(0);
        if (t == DEVICE_DISCONNECTED_C) Serial.println("ERREUR : sonde deconnectee");
        else if (t == 85.0f) Serial.println("ERREUR : 85.00 C = valeur de reset, mesure non faite");
        else Serial.printf("temperature : %.2f C\n", t);
    }
    Serial.println();
    delay(2000);
}
