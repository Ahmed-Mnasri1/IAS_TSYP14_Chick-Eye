import 'dart:async';

import 'package:fake_cloud_firestore/fake_cloud_firestore.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:spg_guardian/models/history_point.dart';
import 'package:spg_guardian/models/zone_state.dart';
import 'package:spg_guardian/screens/home_screen.dart';
import 'package:spg_guardian/screens/login_screen.dart';
import 'package:spg_guardian/services/farm_repository.dart';
import 'package:spg_guardian/theme/app_theme.dart';

import 'helpers.dart';

const farm = 'farms/zaghouan-01';
const farmerUid = 'farmer1';
const teamUid = 'team1';

/// The real repository on a fake database; only the zone stream can be replaced, because the
/// fake has no offline metadata.
class _Repo extends FarmRepository {
  _Repo(super.db, {required super.uid, this.zoneOverride})
    : super(farmId: 'zaghouan-01', zone: 1);

  final Stream<ZoneSnapshot>? zoneOverride;

  @override
  Stream<ZoneSnapshot> watchZone() => zoneOverride ?? super.watchZone();
}

class _CountingRepo extends FarmRepository {
  _CountingRepo(super.db)
    : super(farmId: 'zaghouan-01', zone: 1, uid: farmerUid);

  int historyCalls = 0;
  int sampledCalls = 0;

  @override
  Future<List<HistoryPoint>> history({required int limit}) {
    historyCalls++;
    return super.history(limit: limit);
  }

  @override
  Future<List<HistoryPoint>> historySampled({
    required DateTime now,
    required Duration span,
    Duration step = const Duration(minutes: 30),
  }) {
    sampledCalls++;
    return super.historySampled(now: now, span: span, step: step);
  }
}

class _FailingRefreshRepo extends FarmRepository {
  _FailingRefreshRepo(super.db)
    : super(farmId: 'zaghouan-01', zone: 1, uid: farmerUid);

  @override
  Future<ZoneSnapshot> fetchZone() async => throw Exception('offline');
}

Future<FakeFirebaseFirestore> seed({
  DateTime? seenAt,
  String mode = 'AUTO',
}) async {
  final db = FakeFirebaseFirestore();
  await db.doc(farm).set({
    'members': {farmerUid: 'farmer', teamUid: 'team'},
  });
  await db
      .doc('$farm/zones/1/state/current')
      .set(stateDoc(seenAt: seenAt ?? t0, mode: mode));
  return db;
}

Future<void> openApp(
  WidgetTester tester,
  FakeFirebaseFirestore db, {
  String uid = farmerUid,
  DateTime? now,
  Stream<ZoneSnapshot>? zone,
  ThemeData? theme,
}) async {
  // phone width, to catch overflows; tall, so that whole screens are on stage
  tester.view.physicalSize = const Size(412, 1500);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    testApp(
      HomeScreen(
        repo: _Repo(db, uid: uid, zoneOverride: zone),
        clock: () => now ?? t0.add(const Duration(seconds: 30)),
        onSignOut: () {},
      ),
      theme: theme,
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> openWith(
  WidgetTester tester,
  Map<String, dynamic> state, {
  String uid = farmerUid,
}) async {
  final db = await seed();
  await db.doc('$farm/zones/1/state/current').set(state);
  await openApp(tester, db, uid: uid);
}

Future<void> openTab(WidgetTester tester, String label) async {
  await tester.tap(find.widgetWithText(NavigationDestination, label));
  await tester.pumpAndSettle();
}

Future<List<Map<String, dynamic>>> commands(FakeFirebaseFirestore db) async =>
    (await db.collection('$farm/commands').get()).docs
        .map((d) => d.data())
        .toList();

void main() {
  group('Live', () {
    testWidgets('shows temperature, humidity, target, fan and mode', (
      tester,
    ) async {
      await openApp(tester, await seed());
      // no decision yet: the dial falls back to the air temperature and says so
      expect(find.text('27.1 °C'), findsNWidgets(2));
      expect(find.text('Air temperature'), findsOneWidget);
      expect(find.text('60 %'), findsOneWidget);
      expect(find.textContaining('26.0'), findsOneWidget);
      expect(find.text('30 %'), findsOneWidget);
      expect(find.text('AUTO'), findsOneWidget);
      expect(find.text('In band'), findsOneWidget);
    });

    testWidgets('a failed probe shows a dash', (tester) async {
      await openWith(tester, stateDoc(seenAt: t0, tAir: null, rh: null));
      expect(find.text('-- °C'), findsNWidgets(2));
      expect(find.text('-- %'), findsOneWidget);
      expect(find.text('No reading'), findsOneWidget);
    });

    testWidgets('the dial shows the felt temperature from the last decision', (
      tester,
    ) async {
      await openWith(tester, stateDoc(seenAt: t0, errorC: 1.5));
      expect(find.text('Felt temperature'), findsOneWidget);
      expect(find.text('28.5 °C'), findsOneWidget);
      expect(find.text('Above band'), findsOneWidget);
    });

    testWidgets('far outside the band is called out', (tester) async {
      await openWith(tester, stateDoc(seenAt: t0, errorC: -5));
      expect(find.text('Far below band'), findsOneWidget);
    });

    testWidgets('shows the agent\'s explanation', (tester) async {
      await openWith(tester, stateDoc(seenAt: t0));
      expect(find.text('In band, holding stage 2'), findsOneWidget);
    });

    testWidgets('shows skeletons until the first data arrives', (tester) async {
      final zone = StreamController<ZoneSnapshot>.broadcast();
      addTearDown(zone.close);
      await openApp(tester, await seed(), zone: zone.stream);
      expect(find.byKey(const Key('skeleton')), findsOneWidget);
      zone.add(
        ZoneSnapshot(ZoneState.fromMap(stateDoc(seenAt: t0)), fromCache: false),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('skeleton')), findsNothing);
      expect(find.byKey(const Key('felt_gauge')), findsOneWidget);
    });

    testWidgets('says so when the farm has sent nothing yet', (tester) async {
      final db = FakeFirebaseFirestore();
      await db.doc(farm).set({
        'members': {farmerUid: 'farmer'},
      });
      await openApp(tester, db);
      expect(find.text('Waiting for the farm'), findsOneWidget);
    });

    testWidgets('pulling down reads the state again', (tester) async {
      final db = await seed();
      await openApp(tester, db);
      await db
          .doc('$farm/zones/1/state/current')
          .set(stateDoc(seenAt: t0, rh: 71));
      await tester.pumpAndSettle();
      await tester.fling(
        find.byType(ListView).first,
        const Offset(0, 500),
        1000,
      );
      await tester.pumpAndSettle();
      expect(find.text('71 %'), findsOneWidget);
    });

    testWidgets('a failed refresh says so', (tester) async {
      await tester.pumpWidget(
        testApp(
          HomeScreen(
            repo: _FailingRefreshRepo(await seed()),
            clock: () => t0,
            onSignOut: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.fling(
        find.byType(ListView).first,
        const Offset(0, 500),
        1000,
      );
      await tester.pumpAndSettle();
      expect(find.textContaining('Could not refresh'), findsOneWidget);
    });

    testWidgets('renders in the dark theme', (tester) async {
      await openApp(tester, await seed(), theme: SpgTheme.dark);
      expect(find.byKey(const Key('felt_gauge')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  });

  group('Offline banner', () {
    testWidgets('fresh data shows no banner', (tester) async {
      await openApp(tester, await seed());
      expect(find.byKey(const Key('offline_banner')), findsNothing);
    });

    testWidgets('a silent farm shows "offline since" and disables commands', (
      tester,
    ) async {
      final db = await seed();
      await openApp(tester, db, now: t0.add(const Duration(minutes: 10)));
      expect(find.byKey(const Key('offline_banner')), findsOneWidget);
      expect(find.textContaining('Farm offline since'), findsOneWidget);

      await openTab(tester, 'Control');
      await tester.tap(
        find.byKey(const Key('manual_apply')),
        warnIfMissed: false,
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('confirm_yes')), findsNothing);
      expect(await commands(db), isEmpty);
    });

    testWidgets('the banner appears while the app stays open', (tester) async {
      var now = t0;
      final db = await seed();
      await tester.pumpWidget(
        testApp(
          HomeScreen(
            repo: _Repo(db, uid: farmerUid),
            clock: () => now,
            onSignOut: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('offline_banner')), findsNothing);

      now = t0.add(const Duration(minutes: 4));
      await tester.pump(const Duration(seconds: 6));
      expect(find.byKey(const Key('offline_banner')), findsOneWidget);
    });

    testWidgets('cached data says this phone has no connection', (
      tester,
    ) async {
      final zone = StreamController<ZoneSnapshot>.broadcast();
      addTearDown(zone.close);
      await openApp(tester, await seed(), zone: zone.stream);
      zone.add(
        ZoneSnapshot(ZoneState.fromMap(stateDoc(seenAt: t0)), fromCache: true),
      );
      await tester.pumpAndSettle();
      expect(find.textContaining('No connection'), findsOneWidget);
    });
  });

  group('Alerts', () {
    Future<FakeFirebaseFirestore> withAlert() async {
      final db = await seed();
      await db
          .doc('$farm/events/ev-1')
          .set(eventDoc('ev-1', alertedAt: t0, deliveredAt: t0));
      return db;
    }

    testWidgets('lists the alert with its diagnosis', (tester) async {
      await openApp(tester, await withAlert());
      await openTab(tester, 'Alerts');
      expect(find.text('Fan stopped'), findsOneWidget);
      expect(find.text('CRITICAL'), findsOneWidget);
      expect(find.text('The fan is not turning.'), findsOneWidget);
    });

    testWidgets('shows vision evidence and explains simulator-only clips', (
      tester,
    ) async {
      final db = await seed();
      await db
          .doc('$farm/events/ev-vision')
          .set(
            eventDoc(
              'ev-vision',
              type: 'health_alert',
              priority: 'medium',
              observed: {
                'bird_box': [12, 18, 40, 45],
                'frame_wh': [640, 480],
                'track_id': 7,
                'confidence': 0.82,
              },
              clipUrl: 'sim://clips/zone1/track7.mp4',
            ),
          );

      await openApp(tester, db);
      await openTab(tester, 'Alerts');

      expect(find.text('Bird track #7'), findsOneWidget);
      expect(find.text('82%'), findsOneWidget);
      expect(
        find.text('Position only — no camera snapshot was attached.'),
        findsOneWidget,
      );
      await tester.tap(find.text('Demo clip details'));
      await tester.pumpAndSettle();
      expect(
        find.textContaining('simulator-only clip reference'),
        findsOneWidget,
      );
    });

    testWidgets('shows the status and the time since the onset', (
      tester,
    ) async {
      final db = await withAlert();
      await db
          .doc('$farm/events/ev-2')
          .set(
            eventDoc(
              'ev-2',
              state: 'ACTIVE_ACK',
              type: 'heat_stress',
              priority: 'high',
              detectedAt: t0.subtract(const Duration(hours: 2)),
            ),
          );
      await db
          .doc('$farm/events/ev-3')
          .set(
            eventDoc(
              'ev-3',
              state: 'CLOSED',
              type: 'low_humidity',
              priority: 'low',
              detectedAt: t0.subtract(const Duration(days: 3)),
            ),
          );
      await openApp(tester, db, now: t0.add(const Duration(minutes: 1)));
      await openTab(tester, 'Alerts');
      expect(find.textContaining('Active · 1 min ago'), findsOneWidget);
      expect(find.textContaining('Acknowledged · 2 h ago'), findsOneWidget);
      expect(find.textContaining('Cleared · 3 days ago'), findsOneWidget);
    });

    group('Farm', () {
      testWidgets(
        'summarizes live devices, from the app bar',
        (tester) async {
          await openApp(tester, await seed());
          await tester.tap(find.byKey(const Key('open_farm')));
          await tester.pumpAndSettle();

          expect(find.text('Zaghouan pilot farm'), findsOneWidget);
          expect(find.text('Devices & connections'), findsOneWidget);
          expect(find.text('Edge gateway'), findsOneWidget);
          expect(find.text('Climate sensors'), findsOneWidget);
          expect(find.text('Healthy'), findsOneWidget);
          expect(find.text('Ventilation fan'), findsOneWidget);
          expect(find.text('Mains power'), findsOneWidget);
          expect(find.text('Vision camera'), findsOneWidget);
          expect(find.text('Not connected'), findsOneWidget);   // no vision message yet
          expect(find.text('Not fitted'), findsOneWidget);      // no battery monitor in this state
        },
      );
    });

    testWidgets('a friendly message when there are no alerts', (tester) async {
      await openApp(tester, await seed());
      await openTab(tester, 'Alerts');
      expect(find.text('All clear'), findsOneWidget);
    });

    testWidgets('the farmer can acknowledge', (tester) async {
      final db = await withAlert();
      await openApp(tester, db);
      await openTab(tester, 'Alerts');
      await tester.tap(find.byKey(const Key('ack_ev-1')));
      await tester.pumpAndSettle();
      final sent = await commands(db);
      expect(sent.single['action'], 'ack');
      expect(sent.single['event_id'], 'ev-1');
    });

    testWidgets('the team cannot acknowledge but can give a verdict', (
      tester,
    ) async {
      final db = await withAlert();
      await openApp(tester, db, uid: teamUid);
      await openTab(tester, 'Alerts');
      expect(find.byKey(const Key('ack_ev-1')), findsNothing);
      await tester.tap(find.byKey(const Key('confirm_ev-1')));
      await tester.pumpAndSettle();
      expect((await commands(db)).single['action'], 'confirm');
    });

    testWidgets('reject is sent as a verdict', (tester) async {
      final db = await withAlert();
      await openApp(tester, db);
      await openTab(tester, 'Alerts');
      await tester.tap(find.byKey(const Key('reject_ev-1')));
      await tester.pumpAndSettle();
      expect((await commands(db)).single['action'], 'reject');
    });

    testWidgets('no action buttons while offline', (tester) async {
      final db = await withAlert();
      await openApp(tester, db, now: t0.add(const Duration(minutes: 10)));
      await openTab(tester, 'Alerts');
      await tester.tap(find.byKey(const Key('ack_ev-1')), warnIfMissed: false);
      await tester.pumpAndSettle();
      expect(await commands(db), isEmpty);
    });

    testWidgets('the tab counts the active alerts', (tester) async {
      final db = await withAlert();
      await db
          .doc('$farm/events/ev-2')
          .set(
            eventDoc(
              'ev-2',
              state: 'ACTIVE_ACK',
              deliveredAt: t0,
              alertedAt: t0,
            ),
          );
      await db
          .doc('$farm/events/ev-3')
          .set(
            eventDoc('ev-3', state: 'CLOSED', deliveredAt: t0, alertedAt: t0),
          );
      await openApp(tester, db);
      expect(find.byKey(const Key('alerts_badge')), findsOneWidget);
      expect(
        find.descendant(
          of: find.byKey(const Key('alerts_badge')),
          matching: find.text('2'),
        ),
        findsOneWidget,
      );
    });

    testWidgets('no badge when nothing is active', (tester) async {
      final db = await seed();
      await db
          .doc('$farm/events/ev-3')
          .set(
            eventDoc('ev-3', state: 'CLOSED', deliveredAt: t0, alertedAt: t0),
          );
      await openApp(tester, db);
      expect(find.byKey(const Key('alerts_badge')), findsNothing);
    });
  });

  group('Delivery report (alert -> phone KPI)', () {
    Future<void> alertAt(FakeFirebaseFirestore db, DateTime alertedAt) =>
        db.doc('$farm/events/ev-1').set(eventDoc('ev-1', alertedAt: alertedAt));

    testWidgets('the farmer\'s app reports a new alert once', (tester) async {
      final db = await seed();
      await alertAt(db, t0);
      await openApp(tester, db);
      await db
          .doc('$farm/events/other')
          .set(
            eventDoc('other', detectedAt: t0, deliveredAt: t0, alertedAt: t0),
          );
      await tester.pumpAndSettle();
      final sent = await commands(db);
      expect(sent, hasLength(1));
      expect(sent.single['action'], 'delivered');
      expect(sent.single['event_id'], 'ev-1');
    });

    testWidgets('a team member\'s phone does not count', (tester) async {
      final db = await seed();
      await alertAt(db, t0);
      await openApp(tester, db, uid: teamUid);
      expect(await commands(db), isEmpty);
    });

    testWidgets('alerts older than a day are not reported', (tester) async {
      final db = await seed();
      await alertAt(db, t0.subtract(const Duration(hours: 25)));
      await openApp(tester, db);
      expect(await commands(db), isEmpty);
    });
  });

  group('Control', () {
    Future<void> confirmDialog(WidgetTester tester) async {
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('confirm_yes')));
      await tester.pumpAndSettle();
    }

    testWidgets('manual needs a confirmation, then shows the farm\'s answer', (
      tester,
    ) async {
      final db = await seed();
      await openApp(tester, db);
      await openTab(tester, 'Control');
      await tester.tap(find.byKey(const Key('manual_apply')));
      await confirmDialog(tester);

      final docs = (await db.collection('$farm/commands').get()).docs;
      expect(docs.single.data()['mode'], 'MANUAL');
      expect(find.byKey(const Key('command_status')), findsOneWidget);

      await docs.single.reference.update({'status': 'applied'});
      await tester.pumpAndSettle();
      expect(
        tester.widget<Text>(find.byKey(const Key('command_status'))).data,
        'Applied',
      );
    });

    testWidgets('shows requested against applied, and why in words', (
      tester,
    ) async {
      await openWith(
        tester,
        stateDoc(
          seenAt: t0,
          mode: 'MANUAL',
          fan: 20,
          request: 80,
          overrides: ['COLD_LOCKOUT'],
        ),
      );
      await openTab(tester, 'Control');
      expect(find.text('Requested'), findsOneWidget);
      expect(find.text('80 %'), findsOneWidget);
      expect(find.text('MANUAL'), findsOneWidget);
      final note = tester.widget<Text>(
        find.descendant(
          of: find.byKey(const Key('override_COLD_LOCKOUT')),
          matching: find.byType(Text),
        ),
      );
      expect(note.textSpan!.toPlainText(), contains('Cold lockout'));
      expect(note.textSpan!.toPlainText(), contains('too cold for the chicks'));
    });

    testWidgets('offline, the controls are disabled and say why', (
      tester,
    ) async {
      final db = await seed();
      await openApp(tester, db, now: t0.add(const Duration(minutes: 10)));
      await openTab(tester, 'Control');
      expect(
        find.textContaining('while the farm or this phone is offline'),
        findsOneWidget,
      );
      expect(
        tester
            .widget<OutlinedButton>(find.byKey(const Key('auto_button')))
            .onPressed,
        isNull,
      );
      expect(
        tester.widget<Slider>(find.byKey(const Key('fan_slider'))).onChanged,
        isNull,
      );
    });

    testWidgets('cancelling the dialog sends nothing', (tester) async {
      final db = await seed();
      await openApp(tester, db);
      await openTab(tester, 'Control');
      await tester.tap(find.byKey(const Key('manual_apply')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('confirm_no')));
      await tester.pumpAndSettle();
      expect(await commands(db), isEmpty);
    });

    testWidgets('back to automatic sends AUTO', (tester) async {
      final db = await seed(mode: 'MANUAL');
      await openApp(tester, db);
      await openTab(tester, 'Control');
      await tester.tap(find.byKey(const Key('auto_button')));
      await confirmDialog(tester);
      final sent = await commands(db);
      expect(sent.single['mode'], 'AUTO');
      expect(sent.single.containsKey('fan_pct'), isFalse);
    });

    testWidgets('the team sees the controls greyed out, with the reason', (
      tester,
    ) async {
      final db = await seed();
      await openApp(tester, db, uid: teamUid);
      await openTab(tester, 'Control');
      expect(find.textContaining('Only the farmer'), findsOneWidget);
      expect(
        tester
            .widget<FilledButton>(find.byKey(const Key('manual_apply')))
            .onPressed,
        isNull,
      );
      expect(
        tester
            .widget<OutlinedButton>(find.byKey(const Key('auto_button')))
            .onPressed,
        isNull,
      );
      expect(
        tester.widget<Slider>(find.byKey(const Key('fan_slider'))).onChanged,
        isNull,
      );
      await tester.tap(
        find.byKey(const Key('manual_apply')),
        warnIfMissed: false,
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('confirm_yes')), findsNothing);
      expect(await commands(db), isEmpty);
    });
  });

  group('History', () {
    testWidgets('draws temperature, humidity and fan charts', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final db = await seed();
      for (var i = 0; i < 3; i++) {
        await db.doc('$farm/zones/1/history/$i').set({
          'start': iso(t0.add(Duration(minutes: 5 * i))),
          't_mean': 27.0,
          'rh_mean': 60.0,
          'fan_mean': 30.0,
        });
      }
      await openApp(tester, db);
      await openTab(tester, 'History');
      await tester.pumpAndSettle();
      expect(find.byType(LineChart), findsNWidgets(3));
    });

    Future<LineChartData> tempChart(
      WidgetTester tester,
      Map<String, dynamic> extra,
    ) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final db = await seed();
      for (var i = 0; i < 3; i++) {
        await db.doc('$farm/zones/1/history/$i').set({
          'start': iso(t0.add(Duration(minutes: 5 * i))),
          't_mean': 27.0,
          'rh_mean': 60.0,
          'fan_mean': 30.0,
          ...extra,
        });
      }
      await openApp(tester, db);
      await openTab(tester, 'History');
      await tester.pumpAndSettle();
      return tester.widget<LineChart>(find.byType(LineChart).first).data;
    }

    testWidgets('shades the band recorded with each point', (tester) async {
      final data = await tempChart(tester, {
        'band_c': [25.0, 27.5],
      });
      expect(data.betweenBarsData, hasLength(1));
      expect(data.lineBarsData[0].spots.first.y, 25.0);
      expect(data.lineBarsData[1].spots.first.y, 27.5);
      expect(find.text('Target band'), findsOneWidget);
    });

    testWidgets('older points use the current band', (tester) async {
      final data = await tempChart(tester, {});
      expect(data.lineBarsData[0].spots.first.y, 26.0);
    });

    testWidgets('only the temperature chart has a band', (tester) async {
      await tempChart(tester, {
        'band_c': [25.0, 27.5],
      });
      final fan = tester.widget<LineChart>(find.byType(LineChart).last).data;
      expect(fan.betweenBarsData, isEmpty);
      expect(fan.maxY, 100);
    });

    testWidgets('the week is sampled, not read point by point', (tester) async {
      final repo = _CountingRepo(await seed());
      tester.view.physicalSize = const Size(412, 1500);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        testApp(HomeScreen(repo: repo, clock: () => t0, onSignOut: () {})),
      );
      await tester.pumpAndSettle();
      await openTab(tester, 'History');
      await tester.tap(find.text('7 d'));
      await tester.pumpAndSettle();
      expect(repo.sampledCalls, 1);
      expect(repo.historyCalls, 1);
    });

    testWidgets('reads nothing until the tab is opened', (tester) async {
      final db = await seed();
      final repo = _CountingRepo(db);
      await tester.pumpWidget(
        testApp(HomeScreen(repo: repo, clock: () => t0, onSignOut: () {})),
      );
      await tester.pumpAndSettle();
      expect(repo.historyCalls, 0);
      await openTab(tester, 'History');
      expect(repo.historyCalls, 1);
    });

    testWidgets('says so when there is no history', (tester) async {
      await openApp(tester, await seed());
      await openTab(tester, 'History');
      await tester.pumpAndSettle();
      expect(find.textContaining('No history'), findsOneWidget);
    });
  });

  group('Login', () {
    testWidgets('passes the credentials to sign-in', (tester) async {
      String? email;
      await tester.pumpWidget(
        testApp(LoginScreen(signIn: (e, p) async => email = e)),
      );
      await tester.enterText(find.byKey(const Key('email')), 'a@b.tn');
      await tester.enterText(find.byKey(const Key('password')), 'secret1');
      await tester.tap(find.byKey(const Key('sign_in')));
      await tester.pumpAndSettle();
      expect(email, 'a@b.tn');
    });

    testWidgets('shows an error when sign-in fails', (tester) async {
      await tester.pumpWidget(
        testApp(LoginScreen(signIn: (e, p) async => throw Exception('nope'))),
      );
      await tester.enterText(find.byKey(const Key('email')), 'a@b.tn');
      await tester.enterText(find.byKey(const Key('password')), 'wrong');
      await tester.tap(find.byKey(const Key('sign_in')));
      await tester.pumpAndSettle();
      expect(find.textContaining('Sign-in failed'), findsOneWidget);
    });
  });
}
