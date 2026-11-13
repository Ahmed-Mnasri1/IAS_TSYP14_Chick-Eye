# Bench tests

One small sketch per subsystem, used by the wiring guide [`docs/wiring/guide.md`](../../docs/wiring/guide.md). The pins are in `include/bench_pins.h`.

```
pio run -d firmware/tests_bench -e <test> -t upload
pio device monitor -b 115200
```

| Test | Checks |
|---|---|
| `i2c_scan` | The two SHT31 answer at 0x44 and 0x45 |
| `sht31` | Temperature and humidity of both SHT31 |
| `ds18b20` | Reference probe |
| `battery` | Battery voltage on GPIO39 |
| `relay` | Relay clicks, active low |
| `fan_pwm` | Fan speed follows PWM |
| `tach` | Speed from the tachometer, 0 when the relay opens |
| `mains` | Mains detection module with mains on and off |
| `gsm` | AT commands and a test SMS |
| `pi_usb_check.py` | USB link, run on the Raspberry Pi with the main firmware |

These sketches compile for the ESP32 but have not run on real hardware yet.
