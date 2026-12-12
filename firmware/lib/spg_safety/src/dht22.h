// Pure helpers for the drivers of the battery-only pilot (docs/hardware/, 2026-11-20), kept in the
// library so the native tests cover them: DHT22 frame decoding and the battery divider.
#pragma once

#include <cstdint>

namespace spg {

// The 5 bytes a DHT22 / AM2302 sends: RH x10 (16 bits), T x10 (15 bits + sign bit), checksum.
// false on a bad checksum, an all-zero frame (data line held low) or impossible values.
inline bool dht22_decode(const uint8_t b[5], double& t_c, double& rh_pct) {
    if (static_cast<uint8_t>(b[0] + b[1] + b[2] + b[3]) != b[4]) return false;
    if ((b[0] | b[1] | b[2] | b[3] | b[4]) == 0) return false;
    double rh = ((b[0] << 8) | b[1]) / 10.0;
    double t = (((b[2] & 0x7F) << 8) | b[3]) / 10.0;
    if (b[2] & 0x80) t = -t;
    if (rh > 100.0 || t < -40.0 || t > 80.0) return false;
    t_c = t;
    rh_pct = rh;
    return true;
}

// Battery volts from the millivolts at the ADC pin, for a divider r_top (battery side) over r_bottom.
inline double battery_volts_from_pin_mv(double pin_mv, double r_top, double r_bottom) {
    return pin_mv / 1000.0 * (r_top + r_bottom) / r_bottom;
}

}  // namespace spg
