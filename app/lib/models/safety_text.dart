import '../l10n/l10n.dart';

/// Why the controller did not apply exactly what was asked, in the farmer's words.
/// The codes are the `overrides` of the telemetry (edge/spg/controller/safety.py).
class SafetyNote {
  const SafetyNote(this.title, this.explanation);

  final String title;
  final String explanation;
}

SafetyNote safetyNote(String code, [AppLocalizations? l10n]) {
  final l = l10n ?? english;
  return switch (code) {
    'COLD_LOCKOUT' => SafetyNote(l.safetyColdLockoutTitle, l.safetyColdLockout),
    'HEAT_EMERGENCY' => SafetyNote(l.safetyHeatEmergencyTitle, l.safetyHeatEmergency),
    'CLAMP_MIN_VENT' => SafetyNote(l.safetyMinVentTitle, l.safetyMinVent),
    'CLAMP_MAX_FAN' => SafetyNote(l.safetyMaxFanTitle, l.safetyMaxFan),
    'SLEW_LIMIT' => SafetyNote(l.safetySlewTitle, l.safetySlew),
    'NO_SENSOR_HOLD' => SafetyNote(l.safetyNoSensorTitle, l.safetyNoSensor),
    // a rule this app does not know yet: its code in English, a generic title otherwise
    _ => SafetyNote(l.isArabic ? l.safetyOtherTitle : code.replaceAll('_', ' ').toLowerCase(), l.safetyOther),
  };
}
