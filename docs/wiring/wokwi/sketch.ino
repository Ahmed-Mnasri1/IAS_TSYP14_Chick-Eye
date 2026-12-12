// Virtual try of the pilot wiring (docs/hardware/, 2026-11-20): same pins as firmware/README.md.
// See docs/wiring/guide.md, section 6. Wokwi stand-ins: MPU6050 for the SHT31 (I2C scan only),
// LED for the fan PWM, clock generator for the tachometer, potentiometer for the battery divider.
#include <DHTesp.h>
#include <Wire.h>

const int PIN_SDA = 21, PIN_SCL = 22, PIN_DHT = 4, PIN_FAN_PWM = 25, PIN_TACH = 34, PIN_BATTERY = 39;
const int PWM_CHANNEL = 0;

DHTesp dht;
volatile uint32_t pulses = 0;
int duty = 20;

void IRAM_ATTR onPulse() { pulses = pulses + 1; }

void scanI2c() {
  Serial.print("I2C :");
  for (uint8_t addr = 1; addr < 127; ++addr) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) Serial.printf(" 0x%02X", addr);
  }
  Serial.println();
}

void setup() {
  Serial.begin(115200);
  Wire.begin(PIN_SDA, PIN_SCL, 100000);
  dht.setup(PIN_DHT, DHTesp::DHT22);
  ledcSetup(PWM_CHANNEL, 25000, 8);
  ledcAttachPin(PIN_FAN_PWM, PWM_CHANNEL);
  pinMode(PIN_TACH, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_TACH), onPulse, FALLING);
  analogSetPinAttenuation(PIN_BATTERY, ADC_11db);
}

void loop() {
  scanI2c();

  TempAndHumidity th = dht.getTempAndHumidity();
  Serial.printf("DHT22 : %.1f C  %.1f %%HR\n", th.temperature, th.humidity);

  duty = duty >= 100 ? 20 : duty + 20;
  ledcWrite(PWM_CHANNEL, (100 - duty) * 255 / 100);   // NPN stage: inverted, as the firmware
  Serial.printf("PWM ventilateur %d %% (broche %d %%)\n", duty, 100 - duty);

  pulses = 0;
  delay(1000);
  Serial.printf("tachymetre : %u tr/min\n", pulses * 60 / 2);

  // pont 47 k / 10 k : batterie = broche x 5,7
  Serial.printf("batterie : %.2f V\n\n", 5.7 * analogReadMilliVolts(PIN_BATTERY) / 1000.0);
  delay(1500);
}
