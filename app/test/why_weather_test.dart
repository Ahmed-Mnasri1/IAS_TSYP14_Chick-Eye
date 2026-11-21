import 'package:fake_cloud_firestore/fake_cloud_firestore.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:spg_guardian/l10n/l10n.dart';
import 'package:spg_guardian/models/decision_why.dart';
import 'package:spg_guardian/models/history_point.dart';
import 'package:spg_guardian/models/weather.dart';
import 'package:spg_guardian/models/zone_state.dart';
import 'package:spg_guardian/screens/control_screen.dart';
import 'package:spg_guardian/screens/history_screen.dart';
import 'package:spg_guardian/screens/live_screen.dart';
import 'package:spg_guardian/services/demo_farm.dart';
import 'package:spg_guardian/services/farm_repository.dart';

import 'helpers.dart';

final arabic = lookupAppLocalizations(const Locale('ar'));
final _latin = RegExp('[A-Za-z]{2,}');

Map<String, dynamic> whyDoc({
  String rule = 'FELT_T_ABOVE_THRESHOLD',
  double fan = 60,
  double felt = 29.4,
  double? threshold = 26.8,
  bool manual = false,
}) =>
    {
      'rule': rule,
      't_air_c': 29.2,
      'felt_c': felt,
      'rh_pct': 64,
      'rh_max_pct': 70,
      'band_c': [24.9, 27.1],
      'age_days': 12.0,
      'prev_stage': 2,
      'stage': 3,
      'fan_pct': fan,
      'threshold_c': threshold,
      'dwell_s': 300,
      'manual': manual,
    };

DecisionWhy why0([Map<String, dynamic>? d]) => DecisionWhy.from(d ?? whyDoc())!;

WeatherInfo weatherAt(DateTime fetched, {List<String> adv = const ['heat'], bool stale = false}) =>
    WeatherInfo.fromMap({
      'date': '2026-11-10',
      't_min_c': 14.2,
      't_max_c': 36.4,
      'advisories': adv,
      'fetched_at': iso(fetched),
      'stale': stale,
    })!;

void main() {
  group('Why? sentence', () {
    test('the example: above the band, with the age', () {
      expect(english.whySentence(why0()), '60 % because 29.4 °C > band max 27.1 °C (age 12 d)');
    });

    test('above a step-up point inside the band names the point', () {
      final s = english.whySentence(why0(whyDoc(felt: 26.9, threshold: 26.5)));
      expect(s, '60 % because 26.9 °C > 26.5 °C, the step-up point (band 24.9–27.1 °C, age 12 d)');
    });

    test('every rule has its own sentence in English and Arabic, with no Latin word in Arabic', () {
      const rules = [
        'NO_VALID_SENSOR', 'COLD_MIN_VENT', 'L3_BEHAVIOUR', 'DWELL_HOLD', 'L2_PREDICTED_RISE',
        'L2_PREDICTED_FALL', 'FELT_T_ABOVE_THRESHOLD', 'FELT_T_BELOW_THRESHOLD', 'HUMIDITY_EXTRA_VENT',
        'IN_BAND_HOLD', 'HOLD',
      ];
      final en = {for (final r in rules) english.whySentence(why0(whyDoc(rule: r)))};
      final ar = {for (final r in rules) arabic.whySentence(why0(whyDoc(rule: r)))};
      expect(en, hasLength(rules.length));
      expect(ar, hasLength(rules.length));
      for (final s in ar) {
        expect(_latin.hasMatch(s), isFalse, reason: s);
      }
      expect(english.whySentence(why0(whyDoc(rule: 'DWELL_HOLD'))), contains('5 min'));
      expect(english.whySentence(why0(whyDoc(rule: 'HUMIDITY_EXTRA_VENT'))), contains('64 % > 70 %'));
    });

    test('manual mode says it is advice only', () {
      expect(english.whySentence(why0(whyDoc(manual: true))), endsWith(english.whyManual));
    });

    test('no why recorded: nothing to parse', () {
      expect(DecisionWhy.from(null), isNull);
      expect(DecisionWhy.from({'stage': 1}), isNull);
    });

    test('state and history documents carry it', () {
      final doc = stateDoc(seenAt: t0);
      (doc['decision'] as Map)['why'] = whyDoc();
      expect(ZoneState.fromMap(doc).why?.rule, 'FELT_T_ABOVE_THRESHOLD');
      expect(ZoneState.fromMap(stateDoc(seenAt: t0)).why, isNull);
      final h = HistoryPoint.fromMap({'start': iso(t0), 'why': whyDoc(), 'changed': true});
      expect(h.changed, isTrue);
      expect(h.why?.fanPct, 60);
    });
  });

  group('Weather', () {
    test('advice in words, both languages', () {
      final w = weatherAt(t0);
      expect(english.weatherAdvice(w), english.weatherHeat('36'));
      expect(english.weatherAdvice(weatherAt(t0, adv: const ['heat', 'cold'])),
          '${english.weatherHeat('36')} ${english.weatherCold('14')}');
      expect(english.weatherAdvice(weatherAt(t0, adv: const [])), english.weatherNoWarning);
      expect(_latin.hasMatch(arabic.weatherAdvice(weatherAt(t0, adv: const ['heat', 'cold']))), isFalse);
      expect(english.weatherAdvice(WeatherInfo.fromMap({'advisories': <String>[]})!), english.weatherNoData);
    });

    test('a forecast gets old after 6 h, or when the edge says so', () {
      final w = weatherAt(t0);
      expect(w.isOld(t0.add(const Duration(hours: 5))), isFalse);
      expect(w.isOld(t0.add(const Duration(hours: 7))), isTrue);
      expect(weatherAt(t0, stale: true).isOld(t0), isTrue);
    });

    testWidgets('the Live tab shows tomorrow\'s min/max, the advice and the age', (tester) async {
      await tester.pumpWidget(testApp(Scaffold(
        body: LiveScreen(
          state: ZoneState.fromMap(stateDoc(seenAt: t0)),
          loading: false,
          onRefresh: () async {},
          weather: weatherAt(t0.subtract(const Duration(hours: 2))),
          now: t0,
        ),
      )));
      await tester.scrollUntilVisible(find.byKey(const Key('weather_card')), 300);
      expect(find.text(english.weatherMinMax('14', '36')), findsOneWidget);
      expect(find.text(english.weatherHeat('36')), findsOneWidget);
      expect(find.text(english.weatherUpdated(english.hoursAgo(2))), findsOneWidget);
    });

    testWidgets('no internet: the last forecast stays, marked old', (tester) async {
      await tester.pumpWidget(testApp(Scaffold(
        body: LiveScreen(
          state: ZoneState.fromMap(stateDoc(seenAt: t0)),
          loading: false,
          onRefresh: () async {},
          weather: weatherAt(t0.subtract(const Duration(hours: 9))),
          now: t0,
        ),
      )));
      await tester.scrollUntilVisible(find.byKey(const Key('weather_card')), 300);
      final age = tester.widget<Text>(find.byKey(const Key('weather_age'))).data!;
      expect(age, contains(english.weatherStale));
      expect(age, contains(english.hoursAgo(9)));
      expect(find.text(english.weatherMinMax('14', '36')), findsOneWidget);
    });

    test('the repository reads weather/current', () async {
      final db = FakeFirebaseFirestore();
      await db.doc('farms/zaghouan-01/weather/current').set({
        'date': '2026-11-10', 't_min_c': 9.0, 't_max_c': 18.0, 'advisories': ['cold'],
        'fetched_at': iso(t0), 'stale': false,
      });
      final repo = FarmRepository(db, farmId: 'zaghouan-01', zone: 1, uid: 'u1');
      final w = await repo.watchWeather().first;
      expect(w?.advisories, ['cold']);
      expect(w?.tMin, 9.0);
    });
  });

  group('Why? buttons', () {
    testWidgets('Control tab: the button opens the sentence', (tester) async {
      final doc = stateDoc(seenAt: t0, fan: 60);
      (doc['decision'] as Map)['why'] = whyDoc();
      await tester.pumpWidget(testApp(Scaffold(
        body: ControlScreen(
          state: ZoneState.fromMap(doc),
          repo: DemoFarm(),
          isFarmer: true,
          enabled: true,
        ),
      )));
      await tester.scrollUntilVisible(find.byKey(const Key('control_why')), 300);
      await tester.tap(find.byKey(const Key('control_why')));
      await tester.pumpAndSettle();
      expect(find.text('60 % because 29.4 °C > band max 27.1 °C (age 12 d)'), findsOneWidget);
    });

    testWidgets('Control tab: no why recorded, no button', (tester) async {
      await tester.pumpWidget(testApp(Scaffold(
        body: ControlScreen(
          state: ZoneState.fromMap(stateDoc(seenAt: t0)),
          repo: DemoFarm(),
          isFarmer: true,
          enabled: true,
        ),
      )));
      expect(find.byKey(const Key('control_why')), findsNothing);
    });

    testWidgets('History: each fan change has its Why?', (tester) async {
      tester.view.physicalSize = const Size(412, 4000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final start = DateTime(2026, 11, 20, 9);
      var real = start;
      final demo = DemoFarm(realNow: () => real);
      real = start.add(const Duration(seconds: 45)); // 14:00 farm time: after the fan failure
      await tester.pumpWidget(testApp(Scaffold(body: HistoryScreen(repo: demo, clock: demo.clock))));
      await tester.pumpAndSettle();
      final list = find.byKey(const Key('fan_decisions'));
      await tester.scrollUntilVisible(list, 400);
      final buttons = find.descendant(of: list, matching: find.text(english.whyButton));
      expect(buttons, findsWidgets);
      await tester.tap(buttons.first);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('why_sentence')), findsOneWidget);
      expect(tester.widget<Text>(find.byKey(const Key('why_sentence'))).data, contains(' because '));
    });
  });

  group('Demo', () {
    test('the demo has a why for each decision and a cold night tomorrow', () async {
      final d = DemoFarm();
      final z = await d.fetchZone();
      expect(z.state?.why, isNotNull);
      expect(english.whySentence(z.state!.why!), startsWith('${z.state!.fanPct.round()} %'));
      final w = await d.watchWeather().first;
      expect(w?.advisories, ['cold']);
      expect(w!.isOld(d.clock()), isFalse);
      final h = await d.history(limit: 72);
      expect(h.where((p) => p.why != null), hasLength(72));
    });
  });
}
