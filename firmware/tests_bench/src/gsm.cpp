// Talks to the GSM modem. Everything typed in the serial monitor goes to the modem as an AT command.
//   reset                         pulses the RST line
//   sms +216XXXXXXXX Bonjour      sends a test SMS
#include "bench_pins.h"

static void relay_modem(uint32_t ms) {
    uint32_t start = millis();
    while (millis() - start < ms) {
        while (Serial2.available()) Serial.write(Serial2.read());
        delay(1);
    }
}

static void at(const char* cmd, uint32_t wait_ms = 1000) {
    Serial.printf("\n> %s\n", cmd);
    Serial2.print(cmd);
    Serial2.print("\r");
    relay_modem(wait_ms);
}

static void reset_modem() {
    Serial.println("\nRST a 0 pendant 200 ms");
    pinMode(PIN_GSM_RST, OUTPUT);
    digitalWrite(PIN_GSM_RST, LOW);
    delay(200);
    pinMode(PIN_GSM_RST, INPUT);     // released: the modem keeps its own level on this pin
}

static void send_sms(const String& number, const String& text) {
    at("AT+CMGF=1");
    String cmd = "AT+CMGS=\"" + number + "\"";
    Serial.printf("\n> %s\n", cmd.c_str());
    Serial2.print(cmd + "\r");
    relay_modem(1000);               // the modem answers with the ">" prompt
    Serial2.print(text);
    Serial2.write(0x1A);             // Ctrl-Z ends the message
    Serial.println("\nEnvoi... (reponse attendue : +CMGS: puis OK, jusqu'a 60 s)");
    relay_modem(60000);
}

static void diagnostics() {
    at("AT");            // expected: OK
    at("ATI");           // modem model
    at("AT+CPIN?");      // expected: +CPIN: READY
    at("AT+CSQ");        // signal: first number 10 or more is usable, 99 is no signal
    at("AT+CREG?");      // second number 1 (home) or 5 (roaming) is registered
    at("AT+COPS?");      // operator
}

void setup() {
    Serial.begin(115200);
    Serial.setTimeout(100);
    pinMode(PIN_GSM_RST, INPUT);
    Serial2.begin(9600, SERIAL_8N1, PIN_GSM_RX, PIN_GSM_TX);
    delay(5000);                     // the modem needs a few seconds after power-up
    diagnostics();
    Serial.println("\nTape une commande AT, ou : reset, ou : sms +216XXXXXXXX texte");
}

void loop() {
    relay_modem(10);
    if (!Serial.available()) return;
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.isEmpty()) return;
    if (line == "reset") {
        reset_modem();
    } else if (line.startsWith("sms ")) {
        int space = line.indexOf(' ', 4);
        if (space < 0) Serial.println("Format : sms +216XXXXXXXX texte");
        else send_sms(line.substring(4, space), line.substring(space + 1));
    } else {
        at(line.c_str(), 2000);
    }
}
