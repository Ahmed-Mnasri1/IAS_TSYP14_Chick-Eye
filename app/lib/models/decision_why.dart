double? _num(Object? v) => v is num ? v.toDouble() : null;

/// The "Why?" of a fan decision, in figures (decision.why, edge/spg/agent/why.py). The app turns
/// it into one short sentence in the farmer's language (SpgTexts.whySentence).
class DecisionWhy {
  const DecisionWhy({
    required this.rule,
    required this.fanPct,
    this.stage,
    this.prevStage,
    this.tAirC,
    this.feltC,
    this.rhPct,
    this.rhMaxPct,
    this.bandLow,
    this.bandHigh,
    this.ageDays,
    this.thresholdC,
    this.dwellS,
    this.manual = false,
  });

  /// NO_VALID_SENSOR, COLD_MIN_VENT, L3_BEHAVIOUR, DWELL_HOLD, L2_PREDICTED_RISE/FALL,
  /// FELT_T_ABOVE/BELOW_THRESHOLD, HUMIDITY_EXTRA_VENT, IN_BAND_HOLD or HOLD.
  final String rule;
  final double? fanPct;
  final int? stage;
  final int? prevStage;
  final double? tAirC;

  /// The temperature the fan stages act on (air adjusted for humidity).
  final double? feltC;
  final double? rhPct;
  final double? rhMaxPct;
  final double? bandLow;
  final double? bandHigh;
  final double? ageDays;

  /// The step-up or step-down point the rule compared with, when it used one.
  final double? thresholdC;
  final double? dwellS;
  final bool manual;

  /// The temperature shown in the sentence: felt when known, else the air.
  double? get shownC => feltC ?? tAirC;

  static DecisionWhy? from(Object? v) {
    if (v is! Map || v['rule'] is! String) return null;
    final band = v['band_c'];
    final hasBand = band is List && band.length == 2;
    return DecisionWhy(
      rule: v['rule'] as String,
      fanPct: _num(v['fan_pct']),
      stage: v['stage'] is int ? v['stage'] as int : null,
      prevStage: v['prev_stage'] is int ? v['prev_stage'] as int : null,
      tAirC: _num(v['t_air_c']),
      feltC: _num(v['felt_c']),
      rhPct: _num(v['rh_pct']),
      rhMaxPct: _num(v['rh_max_pct']),
      bandLow: hasBand ? _num(band[0]) : null,
      bandHigh: hasBand ? _num(band[1]) : null,
      ageDays: _num(v['age_days']),
      thresholdC: _num(v['threshold_c']),
      dwellS: _num(v['dwell_s']),
      manual: v['manual'] == true,
    );
  }
}
