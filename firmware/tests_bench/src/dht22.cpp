// Reads the DHT22 every 2.5 s with the firmware's own timing and decoder, next to the SHT31.
// Pass: plausible values, less than 2 C from the SHT31, and under 5 % failed reads.
#include <Wire.h>

#include "bench_pins.h"
#include "dht22.h"

static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
static int ok_reads = 0, failed_reads = 0;

static bool wait_while(int level, int64_t timeout_us, int64_t& took) {
    int64_t t0 = esp_timer_get_time();
    while (digitalRead(PIN_DHT) == level)
        if (esp_timer_get_time() - t0 > timeout_us) return false;
    took = esp_timer_get_time() - t0;
    return true;
}

static bool sample(uint8_t f[5]) {
    for (int i = 0; i < 5; ++i) f[i] = 0;
    pinMode(PIN_DHT, OUTPUT);
    digitalWrite(PIN_DHT, LOW);
    delayMicroseconds(1100);
    int64_t us = 0;
    portENTER_CRITICAL(&mux);
    pinMode(PIN_DHT, INPUT_PULLUP);
    bool ok = wait_while(HIGH, 200, us) && wait_while(LOW, 120, us) && wait_while(HIGH, 120, us);
    for (int i = 0; ok && i < 40; ++i) {
        ok = wait_while(LOW, 90, us);
        if (ok) ok = wait_while(HIGH, 110, us);
        if (ok && us > 45) f[i / 8] |= static_cast<uint8_t>(0x80 >> (i % 8));
    }
    portEXIT_CRITICAL(&mux);
    return ok;
}

static bool read_sht31(float& t, float& rh) {
    Wire.beginTransmission(SHT31_ADDR_1);
    Wire.write(0x24);
    Wire.write(0x00);
    if (Wire.endTransmission() != 0) return false;
    delay(20);
    if (Wire.requestFrom(SHT31_ADDR_1, static_cast<uint8_t>(6)) != 6) return false;
    uint8_t b[6];
    for (auto& v : b) v = Wire.read();
    t = -45.0f + 175.0f * ((b[0] << 8) | b[1]) / 65535.0f;
    rh = 100.0f * ((b[3] << 8) | b[4]) / 65535.0f;
    return true;
}

void setup() {
    Serial.begin(115200);
    pinMode(PIN_DHT, INPUT_PULLUP);
    Wire.begin(PIN_SDA, PIN_SCL, 100000);
    delay(1500);   // the DHT22 needs about 1 s after power-up
}

void loop() {
    uint8_t f[5];
    double t = 0, rh = 0;
    bool ok = sample(f) && spg::dht22_decode(f, t, rh);
    if (ok) ++ok_reads; else ++failed_reads;
    float ts = 0, hs = 0;
    bool sht = read_sht31(ts, hs);
    if (ok) Serial.printf("DHT22 : %.1f C  %.1f %%HR", t, rh); else Serial.print("DHT22 : ERREUR");
    if (sht) Serial.printf("   SHT31 : %.2f C  %.1f %%HR", ts, hs);
    if (ok && sht) Serial.printf("   ecart : %.2f C (doit rester sous 2 C)", fabs(t - ts));
    Serial.printf("   echecs : %d / %d\n", failed_reads, ok_reads + failed_reads);
    delay(2500);
}
