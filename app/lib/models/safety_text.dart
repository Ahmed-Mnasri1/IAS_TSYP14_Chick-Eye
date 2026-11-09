/// Why the controller did not apply exactly what was asked, in the farmer's words.
/// The codes are the `overrides` of the telemetry (edge/spg/controller/safety.py).
class SafetyNote {
  const SafetyNote(this.title, this.explanation);

  final String title;
  final String explanation;
}

SafetyNote safetyNote(String code) => switch (code) {
      'COLD_LOCKOUT' => const SafetyNote('Cold lockout',
          'The air is too cold for the chicks, so the fan is held at minimum ventilation.'),
      'HEAT_EMERGENCY' => const SafetyNote('Heat emergency',
          'The air is dangerously hot, so the fan is forced to full speed.'),
      'CLAMP_MIN_VENT' => const SafetyNote('Minimum ventilation',
          'The chicks always need fresh air, so the fan cannot go lower at this age.'),
      'CLAMP_MAX_FAN' => const SafetyNote('Draught limit',
          'Young chicks must not be in a strong draught, so the fan cannot go higher at this age.'),
      'SLEW_LIMIT' => const SafetyNote('Changing gradually',
          'The fan speed changes step by step, and is still on its way.'),
      'NO_SENSOR_HOLD' => const SafetyNote('No valid sensor',
          'No temperature probe can be trusted, so the fan keeps its last speed.'),
      _ => SafetyNote(code.replaceAll('_', ' ').toLowerCase(),
          'A safety rule changed the fan speed.'),
    };
