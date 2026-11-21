import 'decision_why.dart';
import 'zone_state.dart' show parseTime;

double? _num(Object? v) => v is num ? v.toDouble() : null;

/// farms/{farm}/zones/{z}/history/{bucket}: one 5-minute aggregate.
class HistoryPoint {
  const HistoryPoint({
    required this.start,
    required this.tMean,
    required this.rhMean,
    required this.fanMean,
    this.bandLow,
    this.bandHigh,
    this.feltErrorMean,
    this.birds,
    this.activity,
    this.huddling,
    this.atWalls,
    this.why,
    this.changed = false,
  });

  /// The fan decision of the bucket: its last stage change, else its last decision.
  final DecisionWhy? why;

  /// The fan stage changed during these 5 minutes.
  final bool changed;

  final DateTime start;
  final double? tMean;
  final double? rhMean;
  final double? fanMean;
  final double? feltErrorMean;

  /// The age-curve band at that moment. Absent from buckets older than this field.
  final double? bandLow;
  final double? bandHigh;

  /// Vision means over the bucket, when the vision was valid (null otherwise).
  final double? birds;
  final double? activity;
  final double? huddling;
  final double? atWalls;

  /// Air temperature inside the band, when both are known.
  bool? get inBand => tMean == null || bandLow == null || bandHigh == null
      ? null
      : tMean! >= bandLow! && tMean! <= bandHigh!;

  factory HistoryPoint.fromMap(Map<String, dynamic> d) {
    final band = d['band_c'];
    final hasBand = band is List && band.length == 2;
    return HistoryPoint(
      start: parseTime(d['start']) ?? DateTime.fromMillisecondsSinceEpoch(0),
      tMean: _num(d['t_mean']),
      rhMean: _num(d['rh_mean']),
      fanMean: _num(d['fan_mean']),
      feltErrorMean: _num(d['felt_error_mean']),
      bandLow: hasBand ? _num(band[0]) : null,
      bandHigh: hasBand ? _num(band[1]) : null,
      birds: _num(d['birds_mean']),
      activity: _num(d['activity_mean']),
      huddling: _num(d['huddling_mean']),
      atWalls: _num(d['at_walls_mean']),
      why: DecisionWhy.from(d['why']),
      changed: d['changed'] == true,
    );
  }
}
