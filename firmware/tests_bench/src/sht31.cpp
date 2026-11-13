// Reads both SHT31 and checks the CRC of every measurement. No external library.
#include <Wire.h>

#include "bench_pins.h"

static uint8_t crc8(const uint8_t* data, int len) {
    uint8_t crc = 0xFF;
    for (int i = 0; i < len; ++i) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; ++bit) crc = (crc & 0x80) ? (crc << 1) ^ 0x31 : crc << 1;
    }
    return crc;
}

static bool read_sht31(uint8_t addr, float& t_c, float& rh_pct) {
    Wire.beginTransmission(addr);
    Wire.write(0x24);   // single shot, high repeatability, no clock stretching
    Wire.write(0x00);
    if (Wire.endTransmission() != 0) return false;
    delay(20);
    if (Wire.requestFrom(addr, static_cast<uint8_t>(6)) != 6) return false;
    uint8_t b[6];
    for (auto& v : b) v = Wire.read();
    if (crc8(b, 2) != b[2] || crc8(b + 3, 2) != b[5]) return false;
    t_c = -45.0f + 175.0f * ((b[0] << 8) | b[1]) / 65535.0f;
    rh_pct = 100.0f * ((b[3] << 8) | b[4]) / 65535.0f;
    return true;
}

void setup() {
    Serial.begin(115200);
    Wire.begin(PIN_SDA, PIN_SCL, 100000);
}

void loop() {
    float t1 = 0, h1 = 0, t2 = 0, h2 = 0;
    bool ok1 = read_sht31(SHT31_ADDR_1, t1, h1);
    bool ok2 = read_sht31(SHT31_ADDR_2, t2, h2);
    if (ok1) Serial.printf("s1 (0x44) : %.2f C  %.1f %%HR\n", t1, h1); else Serial.println("s1 (0x44) : ERREUR");
    if (ok2) Serial.printf("s2 (0x45) : %.2f C  %.1f %%HR\n", t2, h2); else Serial.println("s2 (0x45) : ERREUR");
    if (ok1 && ok2) Serial.printf("ecart : %.2f C (doit rester sous 2 C)\n\n", fabs(t1 - t2));
    delay(2000);
}
