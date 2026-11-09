// Virtual try of the wiring: same pins as firmware/README.md. See docs/wiring/guide.md, section 6.
#include <DallasTemperature.h>
#include <OneWire.h>
#include <Wire.h>

const int PIN_SDA = 21, PIN_SCL = 22, PIN_ONEWIRE = 13, PIN_FAN_PWM = 25, PIN_RELAY = 26;
const int PIN_MAINS = 33, PIN_TACH = 34, PIN_BATTERY = 39, PIN_GSM_RX = 16, PIN_GSM_TX = 17;
const int PWM_CHANNEL = 0;

OneWire bus(PIN_ONEWIRE);
DallasTemperature probe(&bus);
volatile uint32_t pulses = 0;
bool relayClosed = false;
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
  probe.begin();
  digitalWrite(PIN_RELAY, HIGH);       // active low: open at start-up
  pinMode(PIN_RELAY, OUTPUT);
  ledcSetup(PWM_CHANNEL, 25000, 8);
  ledcAttachPin(PIN_FAN_PWM, PWM_CHANNEL);
  pinMode(PIN_TACH, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_TACH), onPulse, FALLING);
  pinMode(PIN_MAINS, INPUT);
  Serial2.begin(9600, SERIAL_8N1, PIN_GSM_RX, PIN_GSM_TX);
}

void loop() {
  scanI2c();

  probe.requestTemperatures();
  Serial.printf("DS18B20 : %.2f C\n", probe.getTempCByIndex(0));

  relayClosed = !relayClosed;
  digitalWrite(PIN_RELAY, relayClosed ? LOW : HIGH);
  duty = duty >= 100 ? 20 : duty + 20;
  ledcWrite(PWM_CHANNEL, duty * 255 / 100);
  Serial.printf("relais %s, PWM %d %%\n", relayClosed ? "ferme" : "ouvert", duty);

  pulses = 0;
  delay(1000);
  Serial.printf("tachymetre : %u tr/min\n", pulses * 60 / 2);

  Serial.printf("secteur : %s\n", digitalRead(PIN_MAINS) ? "present" : "coupe");
  Serial.printf("batterie : %.2f V\n\n", 2.0 * analogReadMilliVolts(PIN_BATTERY) / 1000.0);

  Serial2.print("AT\r");               // visible on the logic analyzer
  delay(1000);
}
