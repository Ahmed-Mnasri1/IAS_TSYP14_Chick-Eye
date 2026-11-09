import 'package:flutter/material.dart';
import 'package:spg_guardian/theme/app_theme.dart';

final t0 = DateTime.utc(2026, 11, 9, 10);

/// The app's theme, with the endless animations (fan, skeleton) off so that pumpAndSettle ends.
/// That is also what a phone set to "remove animations" gets.
Widget testApp(Widget home, {ThemeData? theme}) => MaterialApp(
      theme: theme ?? SpgTheme.light,
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context).copyWith(disableAnimations: true),
        child: child!,
      ),
      home: home,
    );

String iso(DateTime t) => t.toUtc().toIso8601String();

/// The document the Firebase bridge writes to zones/{z}/state/current.
Map<String, dynamic> stateDoc({
  required DateTime seenAt,
  String mode = 'AUTO',
  double? tAir = 27.1,
  double? rh = 60.0,
  double fan = 30.0,
  double? request,
  List<String> overrides = const [],
  double? errorC,
  List<String> alarms = const [],
}) =>
    {
      'ts': iso(seenAt),
      'zone': 1,
      'mode': mode,
      'age_days': 8.0,
      'target_c': 27.0,
      'band_c': [26.0, 28.0],
      't_air_c': tAir,
      'rh_pct': rh,
      'sensor_status': 'ok',
      'fan_request_pct': request ?? fan,
      'fan_pct': fan,
      'fan_current_a': 0.6,
      'fan_running': true,
      'mains_ok': true,
      'overrides': overrides,
      'active_alarms': alarms,
      'decision': {
        'ts': iso(seenAt),
        'stage': 2,
        'fan_pct': fan,
        'error_c': errorC,
        'explanation': 'In band, holding stage 2',
        'ac_mode': null,
      },
      'edge_seen_at': iso(seenAt),
    };

/// The shared event record (shared/schemas/event.schema.json).
Map<String, dynamic> eventDoc(
  String id, {
  String type = 'fan_stopped',
  String priority = 'critical',
  String state = 'ACTIVE_UNACK',
  DateTime? detectedAt,
  DateTime? alertedAt,
  DateTime? deliveredAt,
  String verdict = 'none',
}) {
  final detected = detectedAt ?? t0;
  return {
    'id': id,
    'zone': 1,
    'type': type,
    'priority': priority,
    'state': state,
    'source': 'controller',
    'onset_at': iso(detected),
    'detected_at': iso(detected),
    'alerted_at': alertedAt == null ? null : iso(alertedAt),
    'delivered_at': deliveredAt == null ? null : iso(deliveredAt),
    'acked_at': null,
    'acked_by': null,
    'cleared_at': null,
    'observed': <String, dynamic>{},
    'diagnosis': {'cause': 'fan', 'text': 'The fan is not turning.'},
    'actions': <Map<String, dynamic>>[],
    'outcome': {'status': 'pending'},
    'verdict': {'value': verdict, 'by': null, 'at': null, 'comment': null},
    'updated_at': iso(detected),
  };
}
