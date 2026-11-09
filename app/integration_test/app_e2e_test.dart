// The farmer's journey on the real app, against the Firebase emulator (real security rules), the
// real bridge and the simulated farm in real time. Start it with `npm run test:app` in firebase/.
// The farm is backend/tests/app_e2e_rig.py, driven through its small HTTP API.
import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:integration_test/integration_test.dart';
import 'package:spg_guardian/main.dart' as app;
import 'package:spg_guardian/services/farm_repository.dart';

const _rig = 'http://127.0.0.1:8099';

Future<void> rig(String path) async {
  final r = await http.get(Uri.parse('$_rig/$path'));
  if (r.statusCode != 200) throw StateError('rig $path: ${r.body}');
}

Future<void> mark(String name) => rig('mark?name=$name&t=${_nowMs()}');

int _nowMs() => DateTime.now().millisecondsSinceEpoch;

Future<void> until(WidgetTester t, bool Function() ok, String what,
    {Duration timeout = const Duration(seconds: 90)}) async {
  final watch = Stopwatch()..start();
  while (!ok()) {
    if (watch.elapsed > timeout) {
      throw TestFailure('timed out after ${timeout.inSeconds} s: $what');
    }
    await t.pump(const Duration(milliseconds: 100));
  }
}

Future<void> untilFound(WidgetTester t, Finder f,
        {Duration timeout = const Duration(seconds: 90)}) =>
    until(t, () => f.evaluate().isNotEmpty, '$f', timeout: timeout);

Future<void> untilGone(WidgetTester t, Finder f,
        {Duration timeout = const Duration(seconds: 90)}) =>
    until(t, () => f.evaluate().isEmpty, 'widget to disappear: ${f.describeMatch(Plurality.one)}',
        timeout: timeout);

Future<void> openTab(WidgetTester t, String label) async {
  await t.tap(find.widgetWithText(NavigationDestination, label));
  await t.pump(const Duration(milliseconds: 500));
}

Future<void> tapKey(WidgetTester t, String key) async {
  await t.tap(find.byKey(Key(key)));
  await t.pump(const Duration(milliseconds: 500));
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('farmer journey', (t) async {
    final banner = find.byKey(const Key('offline_banner'));

    await app.startFirebase();
    await t.pumpWidget(const app.SpgApp());
    await untilFound(t, find.byKey(const Key('email')));

    await t.enterText(find.byKey(const Key('email')), 'farmer@spg.test');
    await t.enterText(find.byKey(const Key('password')), 'farmer-pass-1');
    await tapKey(t, 'sign_in');

    // Live data from the bridge
    await untilFound(t, find.text('AUTO'));
    expect(find.textContaining('°C'), findsWidgets);

    // Manual, then back to automatic
    await openTab(t, 'Control');
    final slider = find.byKey(const Key('fan_slider'));
    final size = t.getSize(slider);
    await t.tapAt(t.getTopLeft(slider) +
        Offset(size.width * 0.7, size.height / 2));
    await t.pump(const Duration(milliseconds: 300));
    await mark('manual_tap');
    await tapKey(t, 'manual_apply');
    await tapKey(t, 'confirm_yes');
    await untilFound(t, find.text('MANUAL'));
    await until(
        t,
        () =>
            find.byKey(const Key('command_status')).evaluate().isNotEmpty &&
            (t.widget<Text>(find.byKey(const Key('command_status'))).data ?? '')
                .startsWith('Applied'),
        'the manual command to be applied');
    await mark('manual_applied');

    await mark('auto_tap');
    await tapKey(t, 'auto_button');
    await tapKey(t, 'confirm_yes');
    await untilFound(t, find.text('AUTO'));
    await mark('auto_applied');

    // The farm loses the internet: real timings, so more than 3 minutes
    await rig('farm_cut');
    await untilFound(t, find.textContaining('Farm offline since'),
        timeout: const Duration(seconds: 260));
    await mark('farm_banner');
    FilledButton applyButton() =>
        t.widget<FilledButton>(find.byKey(const Key('manual_apply')));
    expect(applyButton().onPressed, isNull,
        reason: 'commands must be disabled while the farm is offline');
    await rig('farm_restore');
    await untilGone(t, banner);
    await mark('farm_banner_gone');
    expect(applyButton().onPressed, isNotNull);

    // This phone loses the connection: a command must fail, not wait in a queue
    final db = FirebaseFirestore.instance;
    final uid = (await db.doc('farms/zaghouan-01').get())
        .data()!['members']
        .entries
        .firstWhere((e) => e.value == 'farmer')
        .key as String;
    final repo = FarmRepository(db, farmId: 'zaghouan-01', zone: 1, uid: uid);
    await rig('phone_cut');
    await untilFound(t, find.textContaining('No connection'));
    Object? sendError;
    await t.runAsync(() async {
      try {
        await repo.sendManual(77);
      } on Exception catch (e) {
        sendError = e;
      }
    });
    expect(sendError, isNotNull, reason: 'an offline command must fail');
    await rig('phone_restore');
    await untilGone(t, banner);
    await t.runAsync(() => Future<void>.delayed(const Duration(seconds: 8)));
    final late = await db
        .collection('farms/zaghouan-01/commands')
        .where('fan_pct', isEqualTo: 77)
        .get(const GetOptions(source: Source.server));
    expect(late.docs, isEmpty,
        reason: 'the offline command reached the farm after reconnection');

    // An alert reaches the app, and the farmer answers it
    await rig('fan_fail');
    await openTab(t, 'Alerts');
    final alert = find.text('Fan stopped');
    await untilFound(t, alert, timeout: const Duration(seconds: 150));
    await mark('alert_seen');
    // Other alerts can be open too (the simulated climate and flock raise their own).
    final ackButton = find.descendant(
        of: find.ancestor(of: alert, matching: find.byType(Card)),
        matching: find.text('Acknowledge'));
    await t.tap(ackButton);
    await t.pump(const Duration(milliseconds: 500));
    await untilGone(t, ackButton);
    await rig('fan_fix');

    // History, once a 5-minute bucket has closed
    await openTab(t, 'History');
    final charts = find.byType(LineChart);
    for (var i = 0; i < 20 && charts.evaluate().isEmpty; i++) {
      await t.tap(find.byIcon(Icons.refresh));
      await t.pump(const Duration(seconds: 10));
    }
    expect(charts, findsWidgets);

    await rig('finish');
  }, timeout: const Timeout(Duration(minutes: 20)));
}
