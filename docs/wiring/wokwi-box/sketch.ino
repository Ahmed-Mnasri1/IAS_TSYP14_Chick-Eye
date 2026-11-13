// Chick-Eye demo box, virtual try in Wokwi (https://wokwi.com). Same pins as docs/wiring/guide.md,
// plus the heater relay on GPIO27 and the 12 V sense on GPIO33 (prototype-list.md, section 3).
//
// A tiny stand-alone thermostat, to see the wiring react. It is NOT the real firmware
// (firmware/src/main.cpp holds the real safety rules).
//   Click the DS18B20 and change its temperature:
//     below 24 C  -> heater relay ON (red LED), fan at minimum
//     24 to 28 C  -> heater OFF, fan at minimum (20 %)
//     above 28 C  -> heater OFF, fan at 100 %
//   Flip the slide switch to cut the "12 V": the serial monitor prints a power-cut alarm.
// Stand-ins: the two MPU6050 take the SHT31 places on the I2C bus (0x68 / 0x69 instead of 0x44 / 0x45),
// the clock generator plays the fan tachometer (100 Hz = 3000 rpm), LEDs play the fan and the heater.
#include <DallasTemperature.h>
#include <OneWire.h>
#include <Wire.h>

const int PIN_SDA = 21, PIN_SCL = 22, PIN_ONEWIRE = 13, PIN_FAN_PWM = 25;
const int PIN_RELAY_FAN = 26, PIN_RELAY_HEAT = 27, PIN_SENSE_12V = 33, PIN_TACH = 34;
const float HEAT_BELOW_C = 24.0, FAN_FULL_ABOVE_C = 28.0;
const int FAN_MIN_PCT = 20;

OneWire bus(PIN_ONEWIRE);
DallasTemperature probe(&bus);
volatile uint32_t pulses = 0;

void IRAM_ATTR onPulse() { pulses = pulses + 1; }

void fanPwm(int pct) {
  int duty = pct * 255 / 100;
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(PIN_FAN_PWM, duty);
#else
  ledcWrite(0, duty);
#endif
}

void relay(int pin, bool on) { digitalWrite(pin, on ? LOW : HIGH); }   // modules are active low

void setup() {
  Serial.begin(115200);
  Wire.begin(PIN_SDA, PIN_SCL, 100000);
  probe.begin();
  for (int pin : {PIN_RELAY_FAN, PIN_RELAY_HEAT}) {
    digitalWrite(pin, HIGH);           // both relays open at start-up
    pinMode(pin, OUTPUT);
  }
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(PIN_FAN_PWM, 25000, 8);
#else
  ledcSetup(0, 25000, 8);
  ledcAttachPin(PIN_FAN_PWM, 0);
#endif
  pinMode(PIN_TACH, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_TACH), onPulse, FALLING);
  pinMode(PIN_SENSE_12V, INPUT);

  Serial.print("I2C devices (SHT31 stand-ins):");
  for (uint8_t addr = 1; addr < 127; ++addr) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) Serial.printf(" 0x%02X", addr);
  }
  Serial.println();
}

void loop() {
  probe.requestTemperatures();
  float t = probe.getTempCByIndex(0);
  bool power = digitalRead(PIN_SENSE_12V);

  bool heat = power && t < HEAT_BELOW_C;
  int fan = !power ? 0 : (t > FAN_FULL_ABOVE_C ? 100 : FAN_MIN_PCT);
  relay(PIN_RELAY_HEAT, heat);
  relay(PIN_RELAY_FAN, fan > 0);
  fanPwm(fan);

  pulses = 0;
  delay(1000);
  Serial.printf("T %.1f C | heater %s | fan %d %% | tach %u rpm | 12 V %s\n", t, heat ? "ON" : "off", fan,
                pulses * 60 / 2, power ? "present" : "CUT -> ALARM");
}
