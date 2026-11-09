import 'zone_state.dart' show parseTime;

double? _num(Object? v) => v is num ? v.toDouble() : null;

/// farms/{farm}/zones/{z}/history/{bucket}: one 5-minute aggregate.
class HistoryPoint {
  const HistoryPoint({
    required this.start,
    required this.tMean,
    required this.rhMean,
    required this.fanMean,
  });

  final DateTime start;
  final double? tMean;
  final double? rhMean;
  final double? fanMean;

  factory HistoryPoint.fromMap(Map<String, dynamic> d) => HistoryPoint(
        start: parseTime(d['start']) ?? DateTime.fromMillisecondsSinceEpoch(0),
        tMean: _num(d['t_mean']),
        rhMean: _num(d['rh_mean']),
        fanMean: _num(d['fan_mean']),
      );
}
