// Number helper: JSON numbers, or hex-float strings ("0x1.8p+3") read back exactly with strtod.
#pragma once

#include <ArduinoJson.h>

#include <cmath>
#include <cstdlib>

namespace spg {

inline double num(JsonVariantConst v) {
    if (v.is<const char*>()) return std::strtod(v.as<const char*>(), nullptr);
    if (v.isNull()) return NAN;
    return v.as<double>();
}

}  // namespace spg
