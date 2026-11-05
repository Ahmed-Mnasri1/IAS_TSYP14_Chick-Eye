# firmware: ESP32 farm controller (not started: waiting for hardware)

Port of `edge/spg/controller/safety.py`, the tested reference, to PlatformIO (Arduino framework).
It keeps the same five HAL interfaces (`edge/spg/controller/hal.py`):

| Interface | Planned part |
|---|---|
| `THSensor` ×2 | SHT31 (I²C, preferred) or DHT22 |
| `FanDriver` | relay (on/off or stages) or MOSFET PWM for a DC fan; AC fans need a relay/contactor |
| `CurrentSensor` | ACS712 (DC) or SCT-013 clamp (AC) |
| `PowerMonitor` | opto-isolated mains sense; ESP32 + modem on a small battery/UPS |
| `SmsModem` | SIM800L / A7670 (needs its own 2 A supply) |

Rules for the port:
* The config subset (`safety.yaml` + `age_curve.yaml` + `timing`) is converted to a header at
  build time, and can be updated over MQTT (retained, versioned). The controller keeps its last
  good config in NVS.
* The same scenarios are replayed as test vectors (PlatformIO native tests) so that the firmware
  and the Python reference agree.
* The watchdog is enabled; the relay defaults to *minimum ventilation* on reset.
