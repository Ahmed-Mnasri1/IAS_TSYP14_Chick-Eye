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

  @override
  Future<List<HistoryPoint>> history({required int limit}) {
    historyCalls++;
    return super.history(limit: limit);
  }
}

Future<FakeFirebaseFirestore> seed({DateTime? seenAt, String mode = 'AUTO'}) async {
  final db = FakeFirebaseFirestore();
  await db.doc(farm).set({
    'members': {farmerUid: 'farmer', teamUid: 'team'}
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
}) async {
  await tester.pumpWidget(MaterialApp(
    home: HomeScreen(
      repo: _Repo(db, uid: uid, zoneOverride: zone),
      clock: () => now ?? t0.add(const Duration(seconds: 30)),
      onSignOut: () {},
    ),
  ));
  await tester.pumpAndSettle();
}

Future<void> openTab(WidgetTester tester, String label) async {
  await tester.tap(find.widgetWithText(NavigationDestination, label));
  await tester.pumpAndSettle();
}

Future<List<Map<String, dynamic>>> commands(FakeFirebaseFirestore db) async =>
    (await db.collection('$farm/commands').get())
        .docs
        .map((d) => d.data())
        .toList();

void main() {
  group('Live', () {
    testWidgets('shows temperature, humidity, target, fan and mode',
        (tester) async {
      await openApp(tester, await seed());
      expect(find.text('27.1 °C'), findsOneWidget);
      expect(find.text('60 %'), findsOneWidget);
      expect(find.textContaining('26.0'), findsOneWidget);
      expect(find.text('30 %'), findsOneWidget);
      expect(find.text('AUTO'), findsOneWidget);
    });

    testWidgets('a failed probe shows a dash', (tester) async {
      final db = await seed();
      await db
          .doc('$farm/zones/1/state/current')
          .set(stateDoc(seenAt: t0, tAir: null, rh: null));
      await openApp(tester, db);
      expect(find.text('-- °C'), findsOneWidget);
      expect(find.text('-- %'), findsOneWidget);
    });
  });

  group('Offline banner', () {
    testWidgets('fresh data shows no banner', (tester) async {
      await openApp(tester, await seed());
      expect(find.byKey(const Key('offline_banner')), findsNothing);
    });

    testWidgets('a silent farm shows "offline since" and disables commands',
        (tester) async {
      final db = await seed();
      await openApp(tester, db, now: t0.add(const Duration(minutes: 10)));
      expect(find.byKey(const Key('offline_banner')), findsOneWidget);
      expect(find.textContaining('Farm offline since'), findsOneWidget);

      await openTab(tester, 'Control');
      await tester.tap(find.byKey(const Key('manual_apply')), warnIfMissed: false);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('confirm_yes')), findsNothing);
      expect(await commands(db), isEmpty);
    });

    testWidgets('the banner appears while the app stays open', (tester) async {
      var now = t0;
      final db = await seed();
      await tester.pumpWidget(MaterialApp(
        home: HomeScreen(
            repo: _Repo(db, uid: farmerUid),
            clock: () => now,
            onSignOut: () {}),
      ));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('offline_banner')), findsNothing);

      now = t0.add(const Duration(minutes: 4));
      await tester.pump(const Duration(seconds: 6));
      expect(find.byKey(const Key('offline_banner')), findsOneWidget);
    });

    testWidgets('cached data says this phone has no connection',
        (tester) async {
      final zone = StreamController<ZoneSnapshot>.broadcast();
      addTearDown(zone.close);
      await openApp(tester, await seed(), zone: zone.stream);
      zone.add(ZoneSnapshot(ZoneState.fromMap(stateDoc(seenAt: t0)),
          fromCache: true));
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
      expect(find.textContaining('fan stopped'), findsWidgets);
      expect(find.text('The fan is not turning.'), findsOneWidget);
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

    testWidgets('the team cannot acknowledge but can give a verdict',
        (tester) async {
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

    testWidgets('the tab shows how many alerts wait for an ack',
        (tester) async {
      await openApp(tester, await withAlert());
      expect(find.byKey(const Key('alerts_badge')), findsOneWidget);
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
          .set(eventDoc('other', detectedAt: t0, deliveredAt: t0, alertedAt: t0));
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

    testWidgets('manual needs a confirmation, then shows the farm\'s answer',
        (tester) async {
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
      expect(find.text('Applied'), findsOneWidget);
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

    testWidgets('the team sees no fan controls', (tester) async {
      await openApp(tester, await seed(), uid: teamUid);
      await openTab(tester, 'Control');
      expect(find.byKey(const Key('manual_apply')), findsNothing);
      expect(find.byKey(const Key('auto_button')), findsNothing);
      expect(find.textContaining('Only the farmer'), findsOneWidget);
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

    testWidgets('reads nothing until the tab is opened', (tester) async {
      final db = await seed();
      final repo = _CountingRepo(db);
      await tester.pumpWidget(MaterialApp(
        home: HomeScreen(repo: repo, clock: () => t0, onSignOut: () {}),
      ));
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
      await tester.pumpWidget(MaterialApp(
        home: LoginScreen(signIn: (e, p) async => email = e),
      ));
      await tester.enterText(find.byKey(const Key('email')), 'a@b.tn');
      await tester.enterText(find.byKey(const Key('password')), 'secret1');
      await tester.tap(find.byKey(const Key('sign_in')));
      await tester.pumpAndSettle();
      expect(email, 'a@b.tn');
    });

    testWidgets('shows an error when sign-in fails', (tester) async {
      await tester.pumpWidget(MaterialApp(
        home: LoginScreen(signIn: (e, p) async => throw Exception('nope')),
      ));
      await tester.enterText(find.byKey(const Key('email')), 'a@b.tn');
      await tester.enterText(find.byKey(const Key('password')), 'wrong');
      await tester.tap(find.byKey(const Key('sign_in')));
      await tester.pumpAndSettle();
      expect(find.textContaining('Sign-in failed'), findsOneWidget);
    });
  });
}
