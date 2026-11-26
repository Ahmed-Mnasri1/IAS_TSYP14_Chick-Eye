import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:spg_guardian/l10n/l10n.dart';
import 'package:spg_guardian/models/assistant.dart';
import 'package:spg_guardian/models/farm_event.dart';
import 'package:spg_guardian/models/weather.dart';
import 'package:spg_guardian/models/zone_state.dart';
import 'package:spg_guardian/screens/assistant_screen.dart';
import 'package:spg_guardian/screens/home_screen.dart';
import 'package:spg_guardian/services/demo_farm.dart';
import 'package:spg_guardian/services/link_status.dart';
import 'package:spg_guardian/services/speaker.dart';
import 'package:spg_guardian/theme/app_theme.dart';

import 'helpers.dart';

final arabic = lookupAppLocalizations(const Locale('ar'));

/// The advice the app ships (assets/assistant.json, generated from config/assistant.yaml).
final recs = Recommendations.fromJson(
    jsonDecode(File('assets/assistant.json').readAsStringSync()) as Map<String, dynamic>);

class FakeSpeaker implements Speaker {
  FakeSpeaker({this.available = true});

  final bool available;
  final List<(String, String)> spoken = [];
  int stops = 0;
  VoidCallback? done;

  @override
  set onDone(VoidCallback? f) => done = f;

  @override
  Future<bool> speak(String text, String language) async {
    if (!available) return false;
    spoken.add((text, language));
    return true;
  }

  @override
  Future<void> stop() async => stops++;
}

final now = t0.add(const Duration(seconds: 30));
const online = LinkStatus(LinkKind.online);

ZoneState zone({double? tAir = 27.1, double fan = 30, List<String> alarms = const [], DateTime? seen}) =>
    ZoneState.fromMap(stateDoc(seenAt: seen ?? t0, tAir: tAir, fan: fan, alarms: alarms));

FarmEvent event(String id, String type, String priority, {String state = 'ACTIVE_UNACK'}) =>
    FarmEvent.fromMap(id, eventDoc(id, type: type, priority: priority, state: state));

AssistantAnswer ask(
  AssistantQuestion q, {
  AppLocalizations? l,
  ZoneState? state,
  LinkStatus link = online,
  List<FarmEvent> events = const [],
  WeatherInfo? weather,
}) =>
    Assistant(l ?? english, recs).answer(q,
        state: state, link: link, events: events, weather: weather, now: now);

void main() {
  group('recommendations (config/assistant.yaml)', () {
    test('every alarm type has fixed steps in English and Arabic', () {
      for (final type in recs.priorities.keys) {
        expect(recs.stepsFor(type, 'en'), isNotEmpty, reason: type);
        expect(recs.stepsFor(type, 'ar').length, recs.stepsFor(type, 'en').length, reason: type);
      }
      for (final s in ['too_hot', 'too_cold', 'no_data', 'all_clear']) {
        expect(recs.stepsFor(s, 'ar'), isNotEmpty, reason: s);
      }
    });

    test('critical comes before high, then medium, low and unknown', () {
      final sorted = ['manual_override', 'mystery', 'heat_stress', 'fan_stopped', 'health_alert']
        ..sort((a, b) => recs.rank(a).compareTo(recs.rank(b)));
      expect(sorted, ['fan_stopped', 'heat_stress', 'health_alert', 'manual_override', 'mystery']);
    });

    test('an unknown situation has no steps, an unknown language falls back to English', () {
      expect(recs.stepsFor('nope', 'en'), isEmpty);
      expect(recs.stepsFor('fan_stopped', 'fr'), recs.stepsFor('fan_stopped', 'en'));
    });
  });

  group('answers come only from the farm data', () {
    test('temperature: the reading, the band and its freshness', () {
      final a = ask(AssistantQuestion.temperature, state: zone(tAir: 29.6));
      expect(a.lines, [
        'The air in the pen is 29.6 °C.',
        'Today the chicks need 26.0 to 28.0 °C: Far above band.',
        'Humidity is 60 %.',
        'Last reading just now.',
      ]);
    });

    test('no reading: says so instead of guessing', () {
      expect(ask(AssistantQuestion.temperature).lines, ['I have no reading from the farm yet.']);
      expect(ask(AssistantQuestion.fan).lines, ['I have no reading from the farm yet.']);
      expect(ask(AssistantQuestion.temperature, state: zone(tAir: null)).lines.first,
          startsWith('No temperature can be trusted'));
    });

    test('an offline farm: the answer warns that it may be old', () {
      final a = ask(AssistantQuestion.temperature,
          state: zone(), link: LinkStatus(LinkKind.farmOffline, since: t0));
      expect(a.lines.last, startsWith('Careful: the farm has not reported since'));
    });

    test('fan: speed, rpm, mode, and that the assistant cannot change it', () {
      final a = ask(AssistantQuestion.fan, state: zone(fan: 45));
      expect(a.lines, [
        'The fan runs at 45 %.',
        'It turns at 1800 rpm.',
        'Mode: ${english.modeAuto}.',
        'Last reading just now.',
        'I cannot change the fan: use the Control tab for that.',
      ]);
      expect(ask(AssistantQuestion.fan, state: zone(fan: 0)).lines.first, 'The fan is stopped.');
    });

    test('alerts: the open ones, most urgent first; closed ones are not listed', () {
      final a = ask(AssistantQuestion.alerts, state: zone(), events: [
        event('e1', 'high_humidity', 'medium'),
        event('e2', 'fan_stopped', 'critical'),
        event('e3', 'heat_stress', 'high', state: 'CLOSED'),
      ]);
      expect(a.lines, hasLength(3));
      expect(a.lines[0], '2 alerts are open:');
      expect(a.lines[1], startsWith('Fan stopped (${english.priorityCritical})'));
      expect(a.lines[2], startsWith(english.alarmName('high_humidity')));
      expect(ask(AssistantQuestion.alerts, state: zone()).lines, ['No alert is open.']);
    });

    test('alerts: an alarm in the state whose event has not arrived yet is listed too', () {
      final a = ask(AssistantQuestion.alerts, state: zone(alarms: ['battery_low']));
      expect(a.lines, ['One alert is open:', 'Battery low']);
    });

    test('tomorrow: the forecast and its advisory, or that there is none', () {
      final w = WeatherInfo(
          date: '2026-11-10', tMin: 8, tMax: 19, advisories: const ['cold'], fetchedAt: t0);
      final a = ask(AssistantQuestion.tomorrow, weather: w);
      expect(a.lines.first, 'Tomorrow: minimum 8 °C, maximum 19 °C.');
      expect(a.lines, contains(startsWith('Tomorrow down to 8 °C')));
      expect(a.lines.last, 'Advice only: the fan control does not use it.');
      expect(ask(AssistantQuestion.tomorrow).lines, ["Tomorrow's forecast is not available yet."]);
    });
  });

  group('what should I do now: fixed steps per alarm type', () {
    test('each open alarm gives its configured steps, most urgent first', () {
      final a = ask(AssistantQuestion.whatToDo, state: zone(alarms: ['battery_low']), events: [
        event('e1', 'fan_stopped', 'critical'),
      ]);
      expect(a.advice.map((b) => b.situation), ['fan_stopped', 'battery_low']);
      expect(a.advice.first.steps, recs.stepsFor('fan_stopped', 'en'));
      expect(a.advice.first.title, 'Fan stopped');
    });

    test('out of band without an alarm: too hot / too cold', () {
      expect(ask(AssistantQuestion.whatToDo, state: zone(tAir: 29)).advice.single.situation, 'too_hot');
      expect(ask(AssistantQuestion.whatToDo, state: zone(tAir: 24)).advice.single.situation, 'too_cold');
    });

    test('a heat alarm already covers "too hot"', () {
      final a = ask(AssistantQuestion.whatToDo, state: zone(tAir: 31, alarms: ['heat_emergency']));
      expect(a.advice.map((b) => b.situation), ['heat_emergency']);
    });

    test('nothing wrong: all clear', () {
      expect(ask(AssistantQuestion.whatToDo, state: zone()).advice.single.situation, 'all_clear');
    });

    test('no live data: no_data first, never "all clear"', () {
      final none = ask(AssistantQuestion.whatToDo, link: const LinkStatus(LinkKind.loading));
      expect(none.advice.single.situation, 'no_data');
      final stale = ask(AssistantQuestion.whatToDo,
          state: zone(alarms: ['fan_stopped']), link: LinkStatus(LinkKind.farmOffline, since: t0));
      expect(stale.advice.map((b) => b.situation), ['no_data', 'fan_stopped']);
      expect(stale.lines.single, startsWith('Careful'));
    });

    test('an alarm the config does not know: its standard advice, not invented text', () {
      final r = Recommendations(priorities: recs.priorities, steps: {
        for (final e in recs.steps.entries)
          if (e.key != 'sms_unavailable') e.key: e.value,
      });
      final a = Assistant(english, r).answer(AssistantQuestion.whatToDo,
          state: zone(alarms: ['sms_unavailable']), link: online, events: const [], weather: null, now: now);
      expect(a.advice.single.steps, [english.advice('sms_unavailable')]);
    });

    test('in Arabic: Arabic steps from the config', () {
      final a = ask(AssistantQuestion.whatToDo, l: arabic, state: zone(alarms: ['fan_stopped']));
      expect(a.advice.single.steps, recs.stepsFor('fan_stopped', 'ar'));
      expect(a.advice.single.title, arabic.alarmName('fan_stopped'));
    });
  });

  test('spoken text: units in words', () {
    expect(spokenText(english, 'Air 27.1 °C, fan 45 %.'), 'Air 27.1 degrees, fan 45 percent.');
    expect(spokenText(arabic, 'غدًا حتى 36 °C'), 'غدًا حتى 36 درجة');
  });

  group('Assistant tab', () {
    Widget screen({
      ZoneState? state,
      List<FarmEvent> events = const [],
      Speaker? speaker,
      AppLocalizations? l,
    }) {
      final body = Scaffold(
        body: AssistantScreen(
          state: state,
          link: online,
          events: events,
          weather: null,
          now: now,
          recommendations: recs,
          speaker: speaker ?? FakeSpeaker(),
        ),
      );
      return l == null
          ? testApp(body)
          : MaterialApp(
              locale: const Locale('ar'),
              supportedLocales: AppLocalizations.supportedLocales,
              localizationsDelegates: AppLocalizations.localizationsDelegates,
              theme: SpgTheme.lightArabic,
              home: body,
            );
    }

    testWidgets('five preset questions, no free text field', (tester) async {
      await tester.pumpWidget(screen(state: zone()));
      for (final q in AssistantQuestion.values) {
        expect(find.byKey(Key('ask_${q.name}')), findsOneWidget);
      }
      expect(find.byType(TextField), findsNothing);
      expect(find.byKey(const Key('assistant_read_only')), findsOneWidget);
      expect(find.byKey(const Key('answer_card')), findsNothing);
    });

    testWidgets('a question shows its answer and its advice', (tester) async {
      await tester.pumpWidget(screen(state: zone(), events: [event('e1', 'fan_stopped', 'critical')]));
      await tester.tap(find.byKey(const Key('ask_whatToDo')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('answer_card')), findsOneWidget);
      expect(find.byKey(const Key('advice_fan_stopped')), findsOneWidget);
      expect(find.text(recs.stepsFor('fan_stopped', 'en').first), findsOneWidget);
    });

    testWidgets('read aloud speaks the answer in Arabic, and can stop', (tester) async {
      final speaker = FakeSpeaker();
      await tester.pumpWidget(screen(state: zone(tAir: 27.4), speaker: speaker, l: arabic));
      await tester.tap(find.byKey(const Key('ask_temperature')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('read_aloud')));
      await tester.pumpAndSettle();
      expect(speaker.spoken, hasLength(1));
      final (text, language) = speaker.spoken.single;
      expect(language, 'ar');
      expect(text, contains(arabic.askTemperature));
      expect(text, contains('27.4'));
      expect(find.byIcon(Icons.stop), findsOneWidget);
      await tester.tap(find.byKey(const Key('read_aloud')));
      await tester.pumpAndSettle();
      expect(speaker.stops, 1);
      expect(find.byIcon(Icons.volume_up_outlined), findsOneWidget);
    });

    testWidgets('no voice on the phone: says so', (tester) async {
      await tester.pumpWidget(screen(state: zone(), speaker: FakeSpeaker(available: false)));
      await tester.tap(find.byKey(const Key('ask_fan')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('read_aloud')));
      await tester.pumpAndSettle();
      expect(find.text(english.readAloudUnavailable), findsOneWidget);
    });
  });

  group('in the demo', () {
    testWidgets('the Assistant tab answers from the demo farm', (tester) async {
      final start = DateTime(2026, 11, 20, 9);
      // 13:05 on the demo day: the fan has failed
      var real = start;
      final demo = DemoFarm(realNow: () => real);
      real = start.add(const Duration(milliseconds: 35 * 60 * 1000 ~/ 120));
      await tester.pumpWidget(testApp(HomeScreen(
        repo: demo,
        clock: demo.clock,
        onSignOut: () {},
        initialTab: HomeTab.assistant,
        speaker: FakeSpeaker(),
      )));
      await tester.pump(const Duration(seconds: 1));
      // the advice is read from the app's bundled assets/assistant.json (real file I/O)
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 300)));
      await tester.pump(const Duration(seconds: 1));
      await tester.tap(find.byKey(const Key('ask_whatToDo')));
      await tester.pump(const Duration(seconds: 1));
      expect(find.text(english.assistantLoading), findsNothing);
      expect(find.byKey(const Key('advice_fan_stopped')), findsOneWidget);
      await tester.tap(find.byKey(const Key('ask_fan')));
      await tester.pump(const Duration(seconds: 1));
      expect(find.text('The fan is stopped.'), findsOneWidget);
    });
  });
}
