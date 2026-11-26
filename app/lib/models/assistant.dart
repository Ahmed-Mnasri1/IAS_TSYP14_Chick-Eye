import 'dart:convert';

import 'package:flutter/services.dart' show AssetBundle, rootBundle;

import '../l10n/l10n.dart';
import '../services/link_status.dart';
import 'band.dart';
import 'farm_event.dart';
import 'weather.dart';
import 'zone_state.dart';

/// The preset questions of the Assistant tab. There is no free text: each question has one
/// answer built from the farm's own data.
enum AssistantQuestion { temperature, fan, alerts, whatToDo, tomorrow }

/// The fixed "What should I do now?" steps per alarm type, from config/assistant.yaml (bundled as
/// assets/assistant.json by tools/assistant_config.py), and each alarm's priority.
class Recommendations {
  const Recommendations({required this.priorities, required this.steps});

  static const asset = 'assets/assistant.json';

  /// alarm type -> critical, high, medium or low (config/alarms.yaml).
  final Map<String, String> priorities;

  /// situation -> language -> steps.
  final Map<String, Map<String, List<String>>> steps;

  factory Recommendations.fromJson(Map<String, dynamic> d) => Recommendations(
        priorities: {
          for (final e in (d['priorities'] as Map? ?? const {}).entries)
            if (e.value is String) e.key as String: e.value as String,
        },
        steps: {
          for (final e in (d['recommendations'] as Map? ?? const {}).entries)
            if (e.value is Map)
              e.key as String: {
                for (final l in (e.value as Map).entries)
                  if (l.value is List) l.key as String: [for (final s in l.value as List) '$s'],
              },
        },
      );

  static Future<Recommendations> load([AssetBundle? bundle]) async =>
      Recommendations.fromJson(
          jsonDecode(await (bundle ?? rootBundle).loadString(asset, cache: false)) as Map<String, dynamic>);

  /// The steps in [language], English when that language has none; empty when unknown.
  List<String> stepsFor(String situation, String language) {
    final s = steps[situation];
    if (s == null) return const [];
    return s[language] ?? s['en'] ?? const [];
  }

  static const _rank = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3};

  int rank(String type) => _rank[priorities[type]] ?? _rank.length;
}

/// One block of advice: what it is about and the steps to take.
class AdviceBlock {
  const AdviceBlock(this.situation, this.title, this.steps);

  /// An alarm type, or too_hot, too_cold, no_data, all_clear.
  final String situation;
  final String title;
  final List<String> steps;
}

class AssistantAnswer {
  const AssistantAnswer(this.question, this.lines, {this.advice = const []});

  final AssistantQuestion question;
  final List<String> lines;
  final List<AdviceBlock> advice;

  /// Everything, as one text, for the read-aloud.
  String get text => [
        ...lines,
        for (final a in advice) ...[a.title, ...a.steps],
      ].join('\n');
}

/// Builds the answers. It only reads: it is given the farm's data and returns texts, and has no
/// way to send anything to the farm.
class Assistant {
  const Assistant(this.l, this.recommendations);

  final AppLocalizations l;
  final Recommendations recommendations;

  String get _lang => l.isArabic ? 'ar' : 'en';

  AssistantAnswer answer(
    AssistantQuestion q, {
    required ZoneState? state,
    required LinkStatus link,
    required List<FarmEvent> events,
    required WeatherInfo? weather,
    required DateTime now,
  }) =>
      switch (q) {
        AssistantQuestion.temperature => _temperature(q, state, link, now),
        AssistantQuestion.fan => _fan(q, state, link, now),
        AssistantQuestion.alerts => _alerts(q, state, link, events, now),
        AssistantQuestion.whatToDo => _whatToDo(q, state, link, events, now),
        AssistantQuestion.tomorrow => _tomorrow(q, weather, now),
      };

  static String _n1(double v) => v.toStringAsFixed(1);

  /// The warning that the data may be old, when the farm is not live.
  List<String> _freshness(ZoneState s, LinkStatus link, DateTime now) {
    final seen = s.edgeSeenAt;
    if (link.kind == LinkKind.online) {
      return [if (seen != null) l.ansLastReading(l.ago(seen, now))];
    }
    return [seen != null ? l.ansStale(l.ago(seen, now)) : l.ansStaleNever];
  }

  AssistantAnswer _temperature(AssistantQuestion q, ZoneState? s, LinkStatus link, DateTime now) {
    if (s == null) return AssistantAnswer(q, [l.ansNoReading]);
    final air = s.tAirC;
    return AssistantAnswer(q, [
      if (air == null)
        l.ansNoAir
      else ...[
        l.ansAir(_n1(air)),
        l.ansBand(_n1(s.bandLow), _n1(s.bandHigh), l.band(classifyBand(air, s.bandLow, s.bandHigh))),
      ],
      if (s.rhPct != null) l.ansHumidity(s.rhPct!.toStringAsFixed(0)),
      ..._freshness(s, link, now),
    ]);
  }

  AssistantAnswer _fan(AssistantQuestion q, ZoneState? s, LinkStatus link, DateTime now) {
    if (s == null) return AssistantAnswer(q, [l.ansNoReading]);
    final running = s.fanRunning && s.fanPct > 0;
    return AssistantAnswer(q, [
      running ? l.ansFanRuns(s.fanPct.toStringAsFixed(0)) : l.ansFanStill,
      if (running && s.fanRpm != null) l.ansFanRpm(s.fanRpm!.toStringAsFixed(0)),
      l.ansFanMode(l.mode(s.mode)),
      ..._freshness(s, link, now),
      l.ansFanReadOnly,
    ]);
  }

  /// The open alarm types, most urgent first: the events, and the state's own list (an alarm may
  /// be in the state before its event reaches the phone).
  List<String> _openTypes(ZoneState? s, List<FarmEvent> events) {
    final types = <String>{
      for (final e in events)
        if (e.isActive) e.type,
      ...?s?.activeAlarms,
    }.toList();
    final order = {for (final (i, t) in types.indexed) t: i};
    types.sort((a, b) {
      final r = recommendations.rank(a).compareTo(recommendations.rank(b));
      return r != 0 ? r : order[a]!.compareTo(order[b]!);
    });
    return types;
  }

  AssistantAnswer _alerts(
      AssistantQuestion q, ZoneState? s, LinkStatus link, List<FarmEvent> events, DateTime now) {
    final open = events.where((e) => e.isActive).toList()
      ..sort((a, b) => recommendations.rank(a.type).compareTo(recommendations.rank(b.type)));
    final eventTypes = {for (final e in open) e.type};
    final stateOnly = [
      for (final t in s?.activeAlarms ?? const <String>[])
        if (!eventTypes.contains(t)) t,
    ];
    final count = open.length + stateOnly.length;
    return AssistantAnswer(q, [
      if (count == 0) l.ansNoAlerts else l.ansAlertCount(count),
      for (final e in open)
        l.ansAlertLine(l.headline(e), l.priority(e.priority), l.ago(e.startedAt ?? now, now)),
      for (final t in stateOnly) l.alarmName(t),
      if (s != null && link.kind != LinkKind.online) ..._freshness(s, link, now),
    ]);
  }

  AdviceBlock? _block(String situation, String title) {
    final steps = recommendations.stepsFor(situation, _lang);
    return steps.isEmpty ? null : AdviceBlock(situation, title, steps);
  }

  AssistantAnswer _whatToDo(
      AssistantQuestion q, ZoneState? s, LinkStatus link, List<FarmEvent> events, DateTime now) {
    final blocks = <AdviceBlock?>[];
    final live = s != null && link.kind == LinkKind.online;
    if (!live) blocks.add(_block('no_data', l.todoNoData));
    final open = _openTypes(s, events);
    for (final t in open) {
      blocks.add(_block(t, l.alarmName(t)) ??
          // an alarm this app's config does not know yet: its standard advice
          AdviceBlock(t, l.alarmName(t), [l.advice(t)]));
    }
    final air = s?.tAirC;
    if (s != null && air != null) {
      final p = classifyBand(air, s.bandLow, s.bandHigh);
      final hot = p == BandPosition.above || p == BandPosition.farAbove;
      final cold = p == BandPosition.below || p == BandPosition.farBelow;
      if (hot && !open.any((t) => t.startsWith('heat_'))) blocks.add(_block('too_hot', l.todoTooHot));
      if (cold && !open.any((t) => t.startsWith('cold_'))) blocks.add(_block('too_cold', l.todoTooCold));
    }
    final advice = blocks.nonNulls.toList();
    if (advice.isEmpty && live) {
      final ok = _block('all_clear', l.todoAllClear);
      if (ok != null) advice.add(ok);
    }
    return AssistantAnswer(q, [if (s != null && !live) ..._freshness(s, link, now)], advice: advice);
  }

  AssistantAnswer _tomorrow(AssistantQuestion q, WeatherInfo? w, DateTime now) {
    if (w == null || !w.hasForecast) return AssistantAnswer(q, [l.weatherNoData]);
    return AssistantAnswer(q, [
      l.ansTomorrow(w.tMin!.toStringAsFixed(0), w.tMax!.toStringAsFixed(0)),
      if (w.advisories.contains('heat')) l.weatherHeat(w.tMax!.toStringAsFixed(0)),
      if (w.advisories.contains('cold')) l.weatherCold(w.tMin!.toStringAsFixed(0)),
      if (w.advisories.isEmpty) l.weatherNoWarning,
      if (w.isOld(now)) l.weatherStale,
      if (w.fetchedAt != null) l.weatherUpdated(l.ago(w.fetchedAt!, now)),
      l.weatherAdviceOnly,
    ]);
  }
}

/// The question's label, for the buttons and the answer cards.
String questionLabel(AppLocalizations l, AssistantQuestion q) => switch (q) {
      AssistantQuestion.temperature => l.askTemperature,
      AssistantQuestion.fan => l.askFan,
      AssistantQuestion.alerts => l.askAlerts,
      AssistantQuestion.whatToDo => l.askWhatToDo,
      AssistantQuestion.tomorrow => l.askTomorrow,
    };

/// The text as a voice should say it: units in words.
String spokenText(AppLocalizations l, String text) => text
    .replaceAll('°C', ' ${l.spokenDegrees}')
    .replaceAll(RegExp(r'\s*%'), ' ${l.spokenPercent}')
    .replaceAll('·', ',')
    .replaceAll(RegExp(' +'), ' ');
