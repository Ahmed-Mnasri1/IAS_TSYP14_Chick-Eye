import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/l10n.dart';
import '../models/safety_text.dart';
import '../models/weather.dart';
import '../models/zone_state.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';
import '../widgets/felt_gauge.dart';
import '../widgets/sparkline.dart';
import '../widgets/spinning_fan.dart';
import '../widgets/status_chip.dart';

/// One reading kept in memory for the small trend lines (no extra Firestore reads).
typedef LiveSample = ({DateTime at, double? air, double? rh, double fan});

class LiveScreen extends StatelessWidget {
  const LiveScreen({
    super.key,
    required this.state,
    required this.loading,
    required this.onRefresh,
    this.recent = const [],
    this.onOpenAlerts,
    this.onOpenCamera,
    this.weather,
    this.now,
  });

  final ZoneState? state;

  /// Tomorrow's forecast (null: none yet, no card).
  final WeatherInfo? weather;

  /// The app's clock, for the forecast's age.
  final DateTime? now;
  final bool loading;
  final Future<void> Function() onRefresh;
  final List<LiveSample> recent;
  final VoidCallback? onOpenAlerts;
  final VoidCallback? onOpenCamera;

  @override
  Widget build(BuildContext context) {
    if (loading) return const SkeletonGroup(heights: [300, 104, 104, 96]);
    final s = state;
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: s == null
          ? CenteredScroll(
              child: EmptyState(
                icon: Icons.hourglass_empty,
                title: context.l.waitingFarmTitle,
                message: context.l.waitingFarmMessage,
              ),
            )
          : _Dashboard(s, recent, onOpenAlerts, onOpenCamera, weather, now ?? DateTime.now().toUtc()),
    );
  }
}

class _Dashboard extends StatelessWidget {
  const _Dashboard(this.s, this.recent, this.onOpenAlerts, this.onOpenCamera, this.weather, this.now);

  final ZoneState s;
  final List<LiveSample> recent;
  final VoidCallback? onOpenAlerts;
  final VoidCallback? onOpenCamera;
  final WeatherInfo? weather;
  final DateTime now;

  @override
  Widget build(BuildContext context) {
    final felt = s.feltC;
    final seen = s.edgeSeenAt;
    final text = Theme.of(context).textTheme;
    final l = context.l;
    const gap = SizedBox(height: Insets.m, width: Insets.m);
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.all(Insets.l),
      children: [
        if (s.activeAlarms.isNotEmpty) ...[_AlarmStrip(s.activeAlarms, onOpenAlerts), gap],
        Card(
          child: Padding(
            padding: const EdgeInsets.all(Insets.l),
            child: Column(
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    ModeChip(mode: s.mode),
                    if (seen != null)
                      Flexible(
                        child: Text(l.updatedAt(l.dateTime(seen)), style: text.bodySmall),
                      ),
                  ],
                ),
                FeltGauge(
                  key: const Key('felt_gauge'),
                  value: felt ?? s.tAirC,
                  low: s.bandLow,
                  high: s.bandHigh,
                  label: felt == null ? l.airTemperature : l.feltTemperature,
                ),
              ],
            ),
          ),
        ),
        gap,
        IntrinsicHeight(
          child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Expanded(
              child: _Metric(Icons.thermostat, l.air, '${s.tAirC?.toStringAsFixed(1) ?? '--'} ${l.celsius}',
                  series: [for (final r in recent) r.air]),
            ),
            gap,
            Expanded(
              child: _Metric(Icons.water_drop_outlined, l.humidity, '${s.rhPct?.toStringAsFixed(0) ?? '--'} %',
                  series: [for (final r in recent) r.rh]),
            ),
          ]),
        ),
        gap,
        IntrinsicHeight(
          child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Expanded(child: _Metric(Icons.egg_outlined, l.chickAge, l.dayN(s.ageDays.toStringAsFixed(0)))),
            gap,
            Expanded(
              child: _Metric(
                Icons.track_changes,
                l.target,
                '${s.targetC.toStringAsFixed(1)} ${l.celsius}',
                caption: s.bandC == null
                    ? null
                    : l.bandRange(s.bandLow.toStringAsFixed(1), s.bandHigh.toStringAsFixed(1)),
              ),
            ),
          ]),
        ),
        gap,
        _FanCard(s, [for (final r in recent) r.fan]),
        gap,
        _WhyCard(s),
        if (s.behaviour != null) ...[gap, _FlockCard(s.behaviour!, onOpenCamera)],
        if (weather != null) ...[gap, WeatherCard(weather!, now: now)],
        gap,
        _SystemCard(s),
      ],
    );
  }
}

class _AlarmStrip extends StatelessWidget {
  const _AlarmStrip(this.alarms, this.onTap);

  final List<String> alarms;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(Severity.critical);
    final l = context.l;
    return Material(
      color: tone.container,
      borderRadius: BorderRadius.circular(Corners.card),
      child: InkWell(
        key: const Key('alarm_strip'),
        borderRadius: BorderRadius.circular(Corners.card),
        onTap: onTap == null
            ? null
            : () {
                HapticFeedback.selectionClick();
                onTap!();
              },
        child: Padding(
          padding: const EdgeInsets.all(Insets.m),
          child: Row(children: [
            Icon(Icons.warning_amber_rounded, color: tone.onContainer, size: 28),
            const SizedBox(width: Insets.m),
            Expanded(
              child: Text(
                l.alarmStrip(alarms.length, alarms.map(l.alarmName).join(l.isArabic ? '، ' : ', ')),
                style: TextStyle(color: tone.onContainer, fontWeight: FontWeight.w800),
              ),
            ),
            Icon(Icons.chevron_right, color: tone.onContainer),
          ]),
        ),
      ),
    );
  }
}

class _Metric extends StatelessWidget {
  const _Metric(this.icon, this.label, this.value, {this.caption, this.series = const []});

  final IconData icon;
  final String label;
  final String value;
  final String? caption;
  final List<double?> series;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
    final trend = series.whereType<double>().length > 2;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Icon(icon, size: 20, color: colors.primary),
              const SizedBox(width: Insets.s),
              Expanded(
                child: Text(label,
                    overflow: TextOverflow.ellipsis,
                    style: text.titleSmall?.copyWith(color: colors.onSurfaceVariant)),
              ),
            ]),
            const SizedBox(height: Insets.s),
            AnimatedSwitcher(
              duration: context.reduceMotion ? Duration.zero : const Duration(milliseconds: 300),
              transitionBuilder: (child, a) => FadeTransition(opacity: a, child: child),
              child: Text(value,
                  key: ValueKey(value),
                  style: text.headlineSmall?.copyWith(fontWeight: FontWeight.w800, fontFeatures: tabularFigures)),
            ),
            if (caption != null) Text(caption!, style: text.bodySmall),
            if (trend) ...[
              const Spacer(),
              const SizedBox(height: Insets.s),
              Sparkline(series, color: colors.primary, height: 26),
            ],
          ],
        ),
      ),
    );
  }
}

class _FanCard extends StatelessWidget {
  const _FanCard(this.s, this.series);

  final ZoneState s;
  final List<double?> series;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
    final rpm = s.fanRpm;
    final l = context.l;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          children: [
            Row(
              children: [
                SpinningFan(
                  pct: s.fanPct,
                  running: s.fanRunning,
                  color: s.fanRunning ? colors.primary : colors.outline,
                ),
                const SizedBox(width: Insets.l),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(l.fan, style: text.titleSmall?.copyWith(color: colors.onSurfaceVariant)),
                      Text('${s.fanPct.toStringAsFixed(0)} %',
                          style: text.headlineSmall?.copyWith(fontWeight: FontWeight.w800, fontFeatures: tabularFigures)),
                      if (rpm != null) Text(l.rpm('${rpm.round()}'), style: text.bodySmall),
                    ],
                  ),
                ),
                StatusChip(
                  severity: s.fanRunning ? Severity.ok : Severity.critical,
                  icon: s.fanRunning ? Icons.check_circle_outline : Icons.block,
                  label: s.fanRunning ? l.running : l.stopped,
                ),
              ],
            ),
            if (series.whereType<double>().length > 2) ...[
              const SizedBox(height: Insets.s),
              Sparkline(series, color: colors.tertiary, height: 24, min: 0, max: 100),
            ],
          ],
        ),
      ),
    );
  }
}

/// Why the fan is where it is, in plain words: the agent's reason, then each safety rule that
/// changed what was asked.
class _WhyCard extends StatelessWidget {
  const _WhyCard(this.s);

  final ZoneState s;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
    final warn = context.status.tone(Severity.warning);
    final l = context.l;
    final modeNote = switch (s.mode) {
      'FALLBACK' => l.modeNoteFallback,
      'MANUAL' => l.modeNoteManual,
      _ => null,
    };
    final explanation = l.climateExplanation(s);
    final asked = s.fanRequestPct;
    return Card(
      key: const Key('why_card'),
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Icon(Icons.psychology_outlined, size: 20, color: colors.primary),
              const SizedBox(width: Insets.s),
              Expanded(
                child: Text(l.whyFan(s.fanPct.toStringAsFixed(0)),
                    style: text.titleSmall?.copyWith(color: colors.onSurfaceVariant)),
              ),
              if (s.level != null)
                Text(s.level!.split('-').first, style: text.labelMedium?.copyWith(color: colors.onSurfaceVariant)),
            ]),
            const SizedBox(height: Insets.s),
            if (explanation != null) Text(explanation, style: text.bodyLarge),
            if (modeNote != null) ...[
              const SizedBox(height: Insets.s),
              Text(modeNote, style: text.bodyLarge),
            ],
            if (explanation == null && modeNote == null) Text(l.agentNotDecided, style: text.bodyLarge),
            for (final code in s.overrides) ...[
              const SizedBox(height: Insets.m),
              Row(
                key: Key('live_override_$code'),
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.shield_outlined, color: warn.color),
                  const SizedBox(width: Insets.m),
                  Expanded(
                    child: Text.rich(
                      TextSpan(children: [
                        TextSpan(text: '${safetyNote(code, l).title}. ', style: const TextStyle(fontWeight: FontWeight.w800)),
                        TextSpan(text: safetyNote(code, l).explanation),
                        if (asked != null && (asked - s.fanPct).abs() >= 1)
                          TextSpan(text: ' ${l.askedApplied('${asked.round()}', '${s.fanPct.round()}')}'),
                      ]),
                      style: text.bodyMedium,
                    ),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

/// Tomorrow's min/max and the heat/cold advisory, with the forecast's age. Advice only.
class WeatherCard extends StatelessWidget {
  const WeatherCard(this.w, {super.key, required this.now});

  final WeatherInfo w;
  final DateTime now;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
    final l = context.l;
    final warn = w.advisories.isNotEmpty && w.hasForecast;
    final tone = context.status.tone(warn ? Severity.warning : Severity.neutral);
    final old = w.isOld(now);
    final heat = w.advisories.contains('heat');
    String f0(double? v) => v == null ? '--' : v.toStringAsFixed(0);
    return Card(
      key: const Key('weather_card'),
      color: warn ? tone.container : null,
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Icon(
                  warn ? (heat ? Icons.wb_sunny_outlined : Icons.ac_unit) : Icons.cloud_outlined,
                  size: 20,
                  color: warn ? tone.onContainer : colors.primary),
              const SizedBox(width: Insets.s),
              Expanded(
                child: Text(l.weatherTomorrow,
                    style: text.titleSmall?.copyWith(color: warn ? tone.onContainer : colors.onSurfaceVariant)),
              ),
            ]),
            if (w.hasForecast) ...[
              const SizedBox(height: Insets.s),
              Text(l.weatherMinMax(f0(w.tMin), f0(w.tMax)),
                  key: const Key('weather_minmax'),
                  style: text.titleLarge?.copyWith(
                      fontWeight: FontWeight.w800,
                      fontFeatures: tabularFigures,
                      color: warn ? tone.onContainer : null)),
            ],
            const SizedBox(height: Insets.xs),
            Text(l.weatherAdvice(w),
                key: const Key('weather_advice'),
                style: text.bodyLarge?.copyWith(color: warn ? tone.onContainer : null)),
            const SizedBox(height: Insets.s),
            if (w.fetchedAt != null)
              Row(children: [
                if (old) ...[
                  Icon(Icons.history, size: 16, color: warn ? tone.onContainer : colors.onSurfaceVariant),
                  const SizedBox(width: Insets.xs),
                ],
                Expanded(
                  child: Text(
                    old
                        ? '${l.weatherUpdated(l.ago(w.fetchedAt!, now))}. ${l.weatherStale}'
                        : l.weatherUpdated(l.ago(w.fetchedAt!, now)),
                    key: const Key('weather_age'),
                    style: text.bodySmall?.copyWith(
                        color: warn ? tone.onContainer : null, fontWeight: old ? FontWeight.w700 : null),
                  ),
                ),
              ]),
            Text(l.weatherAdviceOnly, style: text.bodySmall?.copyWith(color: warn ? tone.onContainer : null)),
          ],
        ),
      ),
    );
  }
}

class _FlockCard extends StatelessWidget {
  const _FlockCard(this.b, this.onOpen);

  final Behaviour b;
  final VoidCallback? onOpen;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
    final l = context.l;
    final summary = switch (b.status) {
      'ok' => [
          if (b.birdCount != null) l.birdsSeen(b.birdCount!),
          if (b.activity != null) l.activityPct('${(b.activity! * 100).round()}'),
          if ((b.huddling ?? 0) > 0.6) l.huddlingCold,
          if ((b.atWalls ?? 0) > 0.5) l.wallsHot,
        ].join(' · '),
      'stale' => l.visionNoRecent,
      'bad_quality' => l.visionPoorImage,
      'count_mismatch' => l.visionMissingBirds,
      _ => l.visionNoData,
    };
    return Card(
      child: InkWell(
        key: const Key('flock_card'),
        onTap: onOpen,
        child: Padding(
          padding: const EdgeInsets.all(Insets.l),
          child: Row(children: [
            Icon(Icons.videocam_outlined, color: colors.primary),
            const SizedBox(width: Insets.m),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(l.flockFromCamera, style: text.titleSmall?.copyWith(color: colors.onSurfaceVariant)),
                Text(summary, style: text.bodyLarge),
              ]),
            ),
            const Icon(Icons.chevron_right),
          ]),
        ),
      ),
    );
  }
}

/// Power, sensors and links at a glance.
class _SystemCard extends StatelessWidget {
  const _SystemCard(this.s);

  final ZoneState s;

  @override
  Widget build(BuildContext context) {
    final v = s.batteryV;
    final l = context.l;
    final chips = <Widget>[
      if (s.mainsOk != null)
        StatusChip(
          severity: s.mainsOk! ? Severity.ok : Severity.critical,
          icon: s.mainsOk! ? Icons.power : Icons.power_off,
          label: s.mainsOk! ? l.mainsOk : l.mainsLost,
        ),
      if (v != null)
        StatusChip(
          key: const Key('battery_chip'),
          severity: v < 10.5 ? Severity.critical : v < 11.1 ? Severity.warning : Severity.ok,
          icon: v < 11.1 ? Icons.battery_alert : Icons.battery_full,
          label: l.batteryV(v.toStringAsFixed(1)),
        ),
      StatusChip(
        severity: s.sensorStatus == 'ok' ? Severity.ok : Severity.warning,
        icon: Icons.sensors,
        label: l.sensors(s.sensorStatus),
      ),
    ];
    return Wrap(spacing: Insets.s, runSpacing: Insets.s, children: chips);
  }
}
