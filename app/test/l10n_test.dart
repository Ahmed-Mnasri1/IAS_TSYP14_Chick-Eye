import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:spg_guardian/l10n/l10n.dart';
import 'package:spg_guardian/main.dart';
import 'package:spg_guardian/models/farm_event.dart';
import 'package:spg_guardian/screens/event_detail_screen.dart';
import 'package:spg_guardian/screens/farm_screen.dart';
import 'package:spg_guardian/screens/home_screen.dart';
import 'package:spg_guardian/screens/login_screen.dart';
import 'package:spg_guardian/services/demo_farm.dart';
import 'package:spg_guardian/services/language_prefs.dart';
import 'package:spg_guardian/services/link_status.dart';
import 'package:spg_guardian/theme/app_theme.dart';

import 'helpers.dart';

final arabic = lookupAppLocalizations(const Locale('ar'));

/// The app in Arabic, as SpgApp builds it, with the endless animations off.
Widget arabicApp(Widget home) => MaterialApp(
      locale: const Locale('ar'),
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      theme: SpgTheme.lightArabic,
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context).copyWith(disableAnimations: true),
        child: child!,
      ),
      home: home,
    );

/// The demo farm at a given farm time after 12:30 (120x: one real second is two farm minutes).
DemoFarm demoAt(Duration simFromStart) {
  final start = DateTime(2026, 11, 20, 9);
  var real = start;
  final d = DemoFarm(realNow: () => real);
  real = start.add(Duration(milliseconds: simFromStart.inMilliseconds ~/ 120));
  return d;
}

/// Latin words on screen: none should be left in Arabic. Identifiers and units are allowed.
final _latinWord = RegExp('[A-Za-z]{2,}');
const _ids = {'zaghouan-01', 'demo-pen'}; // the farm id is a name, not a word

List<String> latinLeft(WidgetTester tester) => [
      for (final t in tester.widgetList<RichText>(find.byType(RichText)))
        for (final w in _latinWord.allMatches(t.text.toPlainText()).map((m) => m[0]!))
          if (!_ids.contains(t.text.toPlainText())) '$w  <-  "${t.text.toPlainText()}"',
    ];

Future<void> stopDemo(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox());
  await tester.pump(const Duration(seconds: 3));
}

void main() {
  group('Arabic translation', () {
    Map<String, dynamic> arb(String lang) =>
        jsonDecode(File('lib/l10n/app_$lang.arb').readAsStringSync()) as Map<String, dynamic>;

    test('every English message has an Arabic one, with the same figures', () {
      final en = arb('en'), ar = arb('ar');
      final keys = en.keys.where((k) => !k.startsWith('@')).toSet();
      expect(ar.keys.where((k) => !k.startsWith('@')).toSet(), keys);
      // a placeholder, not the words of a plural branch such as =1{Alarm}
      final placeholder = RegExp(r'(?<![\w])\{(\w+)[,}]');
      for (final k in keys) {
        expect((ar[k] as String).trim(), isNotEmpty, reason: k);
        if (k == 'cmdRejected') continue; // the reason is the bridge's English words: not shown in Arabic
        final want = placeholder.allMatches(en[k] as String).map((m) => m[1]).toSet();
        final got = placeholder.allMatches(ar[k] as String).map((m) => m[1]).toSet();
        expect(got, containsAll(want), reason: k);
      }
    });

    test('the Arabic push text is the app\'s own words', () {
      final ar = arb('ar');
      final push = jsonDecode(File('../shared/i18n/alerts_ar.json').readAsStringSync()) as Map<String, dynamic>;
      String camel(String t) => t.split('_').map((w) => w[0].toUpperCase() + w.substring(1)).join();
      for (final MapEntry(:key, :value) in (push['headline'] as Map<String, dynamic>).entries) {
        expect(value, ar['ev${camel(key)}'], reason: key);
      }
      for (final MapEntry(:key, :value) in (push['advice'] as Map<String, dynamic>).entries) {
        expect(value, ar['adv${camel(key)}'], reason: key);
      }
    });

    test('every alert type the farm sends has an Arabic title and advice', () {
      final types = (jsonDecode(File('../shared/i18n/alerts_ar.json').readAsStringSync())['headline'] as Map).keys;
      for (final t in types.cast<String>()) {
        expect(arabic.alarmName(t), isNot(arabic.evOther), reason: t);
        expect(arabic.advice(t), isNot(arabic.advOther), reason: t);
      }
      expect(arabic.alarmName('something_new'), arabic.evOther);
      expect(english.alarmName('something_new'), 'Something new');
    });

    test('durations and plurals read naturally', () {
      expect(arabic.duration(const Duration(seconds: 1)), 'ثانية');
      expect(arabic.duration(const Duration(seconds: 2)), 'ثانيتين');
      expect(arabic.duration(const Duration(minutes: 5)), '5 دقائق');
      expect(arabic.duration(const Duration(minutes: 30)), '30 دقيقة');
      expect(arabic.duration(const Duration(hours: 2, minutes: 5)), 'ساعتين و5 دقائق');
      expect(arabic.ago(t0, t0.add(const Duration(minutes: 3))), 'منذ 3 دقائق');
      expect(arabic.birdsSeen(5), '5 طيور مرئية');
      expect(english.duration(const Duration(hours: 2, minutes: 5)), '2 h 5 min');
    });

    test('dates in Arabic keep the digits 0-9', () {
      final s = arabic.dateTime(DateTime.utc(2026, 11, 20, 13, 17));
      expect(s, isNot(matches('[٠-٩]')));
      expect(s, contains('نوفمبر'));
      expect(westernDigits('١٣:١٧'), '13:17');
    });

    test('the farm box\'s English is replaced by the meaning of the alert', () {
      final e = FarmEvent.fromMap('e', eventDoc('e'));
      expect(english.diagnosis(e), 'The fan is not turning.');
      expect(arabic.diagnosis(e), arabic.advFanStopped);
      final step = TimelineStep(t0, 'action', action: 'fan stage 4 requested (80 %)', reason: 'felt temperature above');
      expect(arabic.stepTitle(step), arabic.actionFanStage('4', '80'));
      expect(arabic.stepDetail(step), isEmpty);
      expect(english.stepTitle(step), 'Fan stage 4 requested (80 %)');
    });
  });

  group('Arabic screens', () {
    Future<void> showTab(WidgetTester tester, DemoFarm d, HomeTab tab) async {
      tester.view.physicalSize = const Size(412, 2600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(arabicApp(
          HomeScreen(repo: d, clock: d.clock, onSignOut: () {}, initialTab: tab, language: 'ar', onLanguage: (_) {})));
      await tester.pump(const Duration(seconds: 1));
      await tester.pump(const Duration(seconds: 1));
    }

    for (final (name, at, tab) in [
      ('live, fan stopped', const Duration(minutes: 35), HomeTab.live),
      ('camera, chick alert', const Duration(hours: 2, minutes: 45), HomeTab.camera),
      ('alerts', const Duration(hours: 2, minutes: 45), HomeTab.alerts),
      ('history', const Duration(hours: 2, minutes: 45), HomeTab.history),
      ('control', const Duration(minutes: 35), HomeTab.control),
    ]) {
      testWidgets('$name: right to left, Tajawal, no English left', (tester) async {
        await showTab(tester, demoAt(at), tab);
        expect(Directionality.of(tester.element(find.byType(HomeScreen))), TextDirection.rtl);
        expect(Theme.of(tester.element(find.byType(HomeScreen))).textTheme.bodyMedium?.fontFamily, 'Tajawal');
        expect(find.widgetWithText(NavigationDestination, arabic.tabLive), findsOneWidget);
        expect(latinLeft(tester), isEmpty);
        expect(tester.takeException(), isNull);
        await stopDemo(tester);
      });
    }

    testWidgets('an alert\'s timeline, clip and buttons', (tester) async {
      tester.view.physicalSize = const Size(412, 2600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final d = demoAt(const Duration(hours: 1, minutes: 40)); // the fan failure, acknowledged and recovered
      final fan = (await d.fetchEvents()).firstWhere((e) => e.type == 'fan_stopped');
      await d.sendFeedback(fan.id, 'ack');
      final acked = (await d.fetchEvents()).firstWhere((e) => e.type == 'fan_stopped');
      await tester.pumpWidget(arabicApp(EventDetailScreen(
          eventId: acked.id, initial: acked, events: const Stream.empty(), repo: d,
          isFarmer: true, enabled: true, clock: d.clock)));
      await tester.pump(const Duration(seconds: 1));
      expect(find.text(arabic.evFanStopped), findsOneWidget);
      expect(find.text(arabic.whatHappened), findsOneWidget);
      expect(find.text(arabic.actionSms), findsOneWidget);
      expect(find.text(arabic.byYou), findsOneWidget);
      expect(latinLeft(tester), isEmpty);
      await stopDemo(tester);
    });

    testWidgets('farm status', (tester) async {
      tester.view.physicalSize = const Size(412, 2000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final d = demoAt(const Duration(minutes: 35));
      final z = await d.fetchZone();
      final now = d.clock();
      await tester.pumpWidget(arabicApp(Scaffold(
          body: FarmScreen(
              farmId: d.farmId, zone: d.zone, state: z.state, demo: true, loading: false, now: now,
              link: LinkStatus.evaluate(snapshot: z, now: now, offlineAfter: offlineAfter)))));
      expect(find.text(arabic.devices), findsOneWidget);
      expect(latinLeft(tester), isEmpty);
      expect(tester.takeException(), isNull);
    });

    testWidgets('sign-in, with a switch to English', (tester) async {
      String? chosen;
      await tester.pumpWidget(arabicApp(LoginScreen(
          signIn: (_, _) async {}, onDemo: () {}, language: 'ar', onLanguage: (v) => chosen = v)));
      expect(find.text(arabic.signIn), findsOneWidget);
      expect(latinLeft(tester), ['English  <-  "English"']); // the way back, under its own name
      await tester.tap(find.byKey(const Key('login_language')));
      expect(chosen, 'en');
    });
  });

  group('Language switch', () {
    setUp(() => SharedPreferences.setMockInitialValues({}));

    test('first start follows the phone, then the farmer\'s choice', () {
      expect(LanguagePrefs.initial(null, const Locale('ar', 'TN')), 'ar');
      expect(LanguagePrefs.initial(null, const Locale('fr')), 'en');
      expect(LanguagePrefs.initial('en', const Locale('ar')), 'en');
    });

    test('the choice is kept on the phone', () async {
      expect(await LanguagePrefs.load(), isNull);
      await LanguagePrefs.save('ar');
      expect(await LanguagePrefs.load(), 'ar');
    });

    testWidgets('the menu switches the whole app at once, and remembers it', (tester) async {
      tester.view.physicalSize = const Size(412, 1500);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(const SpgApp(demo: true, language: 'ar'));
      await tester.pump(const Duration(seconds: 1));
      expect(find.text(arabic.tabAlerts), findsOneWidget);
      expect(Directionality.of(tester.element(find.byType(HomeScreen))), TextDirection.rtl);

      await tester.tap(find.byKey(const Key('menu')));
      await tester.pump(const Duration(seconds: 1));
      await tester.pump(const Duration(seconds: 1)); // the menu takes touches once open
      expect(find.text('العربية'), findsOneWidget);
      await tester.tap(find.text('English'));
      await tester.pump(const Duration(seconds: 1));
      await tester.pump(const Duration(seconds: 1));

      expect(find.text('Alerts'), findsOneWidget);
      expect(Directionality.of(tester.element(find.byType(HomeScreen))), TextDirection.ltr);
      expect(Theme.of(tester.element(find.byType(HomeScreen))).textTheme.bodyMedium?.fontFamily, 'Manrope');
      expect(await LanguagePrefs.load(), 'en');
      await stopDemo(tester);
    });
  });
}
