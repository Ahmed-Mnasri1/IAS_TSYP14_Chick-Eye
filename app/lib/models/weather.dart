import 'zone_state.dart' show parseTime;

double? _num(Object? v) => v is num ? v.toDouble() : null;

/// farms/{farm}/weather/current: tomorrow's forecast at the farm (Open-Meteo, fetched by the edge
/// every 3 h) and its heat/cold advisory. Advice only: the fan control never uses it.
class WeatherInfo {
  const WeatherInfo({
    required this.date,
    required this.tMin,
    required this.tMax,
    required this.advisories,
    required this.fetchedAt,
    this.stale = false,
  });

  /// Tomorrow, as YYYY-MM-DD in the farm's time.
  final String? date;
  final double? tMin;
  final double? tMax;

  /// heat and/or cold.
  final List<String> advisories;

  /// When the edge last reached Open-Meteo. Without internet the forecast stays, getting older.
  final DateTime? fetchedAt;

  /// The edge's own verdict (older than 6 h when it wrote the report).
  final bool stale;

  /// A forecast is old when the edge said so, or when it is older than [after] now (the edge
  /// itself may have been unable to report since).
  bool isOld(DateTime now, {Duration after = const Duration(hours: 6)}) =>
      stale || (fetchedAt != null && now.difference(fetchedAt!) > after);

  bool get hasForecast => tMin != null && tMax != null;

  static WeatherInfo? fromMap(Map<String, dynamic>? d) => d == null
      ? null
      : WeatherInfo(
          date: d['date'] as String?,
          tMin: _num(d['t_min_c']),
          tMax: _num(d['t_max_c']),
          advisories: [
            for (final a in d['advisories'] as List? ?? const [])
              if (a is String) a,
          ],
          fetchedAt: parseTime(d['fetched_at']),
          stale: d['stale'] == true,
        );
}
