// Screenshots of every screen, light and dark, in Chrome. The screens are the real app, fed with
// demo data on a fake database: no farm or Firebase needed. Run with tool/screenshots.ps1.
import 'dart:math' as math;

import 'package:fake_cloud_firestore/fake_cloud_firestore.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:spg_guardian/screens/home_screen.dart';
import 'package:spg_guardian/screens/login_screen.dart';
import 'package:spg_guardian/services/farm_repository.dart';
import 'package:spg_guardian/theme/app_theme.dart';

const _farm = 'farms/demo';

String _iso(DateTime t) => t.toUtc().toIso8601String();

Map<String, dynamic> _state(
  DateTime now, {
  String mode = 'AUTO',
  double air = 27.6,
  double rh = 66,
  double fan = 45,
  double request = 45,
  double error = 1.9,
  List<String> overrides = const [],
  String? why,
}) => {
  'mode': mode,
  'age_days': 8.0,
  'target_c': 27.0,
  'band_c': [26.0, 28.5],
  't_air_c': air,
  'rh_pct': rh,
  'sensor_status': 'ok',
  'fan_request_pct': request,
  'fan_pct': fan,
  'fan_running': true,
  'mains_ok': true,
  'overrides': overrides,
  'active_alarms': <String>[],
  'decision': {
    'ts': _iso(now),
    'error_c': error,
    'explanation':
        why ??
        'Age 8.0 d: target 27.0 C (band 26.0-28.5). Air 27.6 C, RH 66 % -> felt 28.9, '
            'error +1.9 C. Stay at stage 2 (45 %): no stage change needed.',
  },
  'edge_seen_at': _iso(now),
};

Map<String, dynamic> _event(
  String id,
  String type,
  String priority,
  String state,
  Duration ago,
  String text,
  DateTime now,
) {
  final at = _iso(now.subtract(ago));
  return {
    'id': id,
    'type': type,
    'priority': priority,
    'state': state,
    'onset_at': at,
    'detected_at': at,
    'alerted_at': at,
    'delivered_at': at,
    'diagnosis': {'cause': type, 'text': text},
    'verdict': {'value': 'none'},
  };
}

Future<FakeFirebaseFirestore> _db(
  DateTime now,
  Map<String, dynamic> state, {
  bool alerts = true,
  bool history = true,
}) async {
  final db = FakeFirebaseFirestore();
  await db.doc(_farm).set({
    'members': {'farmer': 'farmer', 'team': 'team'},
  });
  await db.doc('$_farm/zones/1/state/current').set(state);
  if (alerts) {
    await db
        .doc('$_farm/events/a')
        .set(
          _event(
            'a',
            'fan_stopped',
            'critical',
            'ACTIVE_UNACK',
            const Duration(minutes: 4),
            'The fan is commanded on but draws no current.',
            now,
          ),
        );
    await db
        .doc('$_farm/events/b')
        .set(
          _event(
            'b',
            'heat_stress',
            'high',
            'ACTIVE_ACK',
            const Duration(minutes: 47),
            'Felt temperature is 2.4 C above the band.',
            now,
          ),
        );
    await db
        .doc('$_farm/events/c')
        .set(
          _event(
            'c',
            'sensor_degraded',
            'medium',
            'CLOSED',
            const Duration(hours: 9),
            'The two probes disagreed by 2.3 C.',
            now,
          ),
        );
    await db.doc('$_farm/events/d').set({
      ..._event(
        'd',
        'health_alert',
        'medium',
        'ACTIVE_UNACK',
        const Duration(minutes: 2),
        'Bird isolated while the zone was active.',
        now,
      ),
      'observed': {
        'bird_box': [620, 340, 96, 104],
        'frame_wh': [1296, 972],
        'track_id': 42,
        'confidence': 0.87,
        'alert_type': 'isolated',
      },
      'media': {'clip_url': 'sim://clips/zone1/track42.mp4'},
    });
  }
  if (history) {
    for (var i = 0; i < 288; i++) {
      final t = now.subtract(Duration(minutes: 5 * (287 - i)));
      final wave = math.sin(i / 288 * 2 * math.pi - 1.4);
      await db.doc('$_farm/zones/1/history/$i').set({
        'start': _iso(t),
        't_mean': 27.2 + 1.5 * wave + 0.15 * math.sin(i * 0.9),
        'rh_mean': 62 - 8 * wave + math.sin(i * 0.7),
        'fan_mean': (35 + 30 * wave).clamp(20.0, 100.0),
        'band_c': [26.0, 28.5],
      });
    }
  }
  return db;
}

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  Future<void> settle(WidgetTester t, [int frames = 12]) async {
    for (var i = 0; i < frames; i++) {
      await t.pump(const Duration(milliseconds: 100));
    }
  }

  for (final (name, mode) in [
    ('light', ThemeMode.light),
    ('dark', ThemeMode.dark),
  ]) {
    testWidgets('screenshots $name', (t) async {
      final now = DateTime.now().toUtc();
      Future<void> show(Widget home) async {
        await t.pumpWidget(
          MaterialApp(
            key: UniqueKey(),
            debugShowCheckedModeBanner: false,
            theme: SpgTheme.light,
            darkTheme: SpgTheme.dark,
            themeMode: mode,
            home: home,
          ),
        );
        await settle(t);
      }

      Future<void> shot(String screen) async {
        await settle(t, 6);
        await binding.takeScreenshot('${screen}_$name');
      }

      Widget home(
        FakeFirebaseFirestore db, {
        String uid = 'farmer',
        DateTime? clock,
      }) => HomeScreen(
        repo: FarmRepository(db, farmId: 'demo', zone: 1, uid: uid),
        clock: () => clock ?? DateTime.now(),
        onSignOut: () {},
      );

      Future<void> tab(String label) async {
        await t.tap(find.widgetWithText(NavigationDestination, label));
        await settle(t);
      }

      await show(LoginScreen(signIn: (e, p) async {}));
      await shot('01_login');

      await show(home(await _db(now, _state(now))));
      await shot('02_live');
      await t.drag(find.byType(ListView).first, const Offset(0, -700));
      await settle(t);
      await shot('03_live_scrolled');
      await tab('Alerts');
      await shot('04_alerts');
      await tab('Farm');
      await shot('05_farm_devices');
      await tab('History');
      await settle(t, 20);
      await shot('06_history');

      final limited = _state(
        now,
        mode: 'MANUAL',
        fan: 52,
        request: 80,
        error: 0.4,
        overrides: const ['CLAMP_MAX_FAN'],
      );
      await show(home(await _db(now, limited, alerts: false, history: false)));
      await tab('Control');
      await shot('06_control');
      await t.tap(find.byKey(const Key('manual_apply')));
      await settle(t);
      await shot('07_control_confirm');
      await t.tap(find.byKey(const Key('confirm_no')));
      await settle(t);

      await show(
        home(
          await _db(now, _state(now), alerts: false, history: false),
          uid: 'team',
        ),
      );
      await tab('Control');
      await shot('08_control_team_locked');

      final later = now.add(const Duration(minutes: 12));
      await show(
        home(
          await _db(now, _state(now), alerts: false, history: false),
          clock: later,
        ),
      );
      await shot('09_offline');
      await tab('Alerts');
      await shot('10_alerts_empty');
      await tab('History');
      await settle(t, 20);
      await shot('11_history_empty');
    }, timeout: const Timeout(Duration(minutes: 8)));
  }
}
