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
  });

  final DateTime start;
  final double? tMean;
  final double? rhMean;
  final double? fanMean;

  /// The age-curve band at that moment. Absent from buckets older than this field.
  final double? bandLow;
  final double? bandHigh;

  factory HistoryPoint.fromMap(Map<String, dynamic> d) {
    final band = d['band_c'];
    final hasBand = band is List && band.length == 2;
    return HistoryPoint(
      start: parseTime(d['start']) ?? DateTime.fromMillisecondsSinceEpoch(0),
      tMean: _num(d['t_mean']),
      rhMean: _num(d['rh_mean']),
      fanMean: _num(d['fan_mean']),
      bandLow: hasBand ? _num(band[0]) : null,
      bandHigh: hasBand ? _num(band[1]) : null,
    );
  }
}
