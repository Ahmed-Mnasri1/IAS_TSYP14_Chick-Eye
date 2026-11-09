import 'package:flutter/material.dart';

import '../models/zone_state.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';
import '../widgets/felt_gauge.dart';
import '../widgets/offline_banner.dart' show formatLocal;
import '../widgets/spinning_fan.dart';
import '../widgets/status_chip.dart';

class LiveScreen extends StatelessWidget {
  const LiveScreen({
    super.key,
    required this.state,
    required this.loading,
    required this.onRefresh,
  });

  final ZoneState? state;
  final bool loading;
  final Future<void> Function() onRefresh;

  @override
  Widget build(BuildContext context) {
    if (loading) return const SkeletonGroup(heights: [300, 104, 104, 96]);
    final s = state;
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: s == null
          ? const CenteredScroll(
              child: EmptyState(
                icon: Icons.hourglass_empty,
                title: 'Waiting for the farm',
                message: 'Readings appear here as soon as the farm sends its first update.',
              ),
            )
          : _Dashboard(s),
    );
  }
}

class _Dashboard extends StatelessWidget {
  const _Dashboard(this.s);

  final ZoneState s;

  @override
  Widget build(BuildContext context) {
    final felt = s.feltC;
    final seen = s.edgeSeenAt;
    final text = Theme.of(context).textTheme;
    const gap = SizedBox(height: Insets.m, width: Insets.m);
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.all(Insets.l),
      children: [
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
                        child: Text('Updated ${formatLocal(seen)}',
                            style: text.bodySmall),
                      ),
                  ],
                ),
                FeltGauge(
                  key: const Key('felt_gauge'),
                  value: felt ?? s.tAirC,
                  low: s.bandLow,
                  high: s.bandHigh,
                  label: felt == null ? 'Air temperature' : 'Felt temperature',
                ),
              ],
            ),
          ),
        ),
        gap,
        Row(children: [
          Expanded(
            child: _Metric(Icons.thermostat, 'Air', '${s.tAirC?.toStringAsFixed(1) ?? '--'} °C'),
          ),
          gap,
          Expanded(
            child: _Metric(Icons.water_drop_outlined, 'Humidity', '${s.rhPct?.toStringAsFixed(0) ?? '--'} %'),
          ),
        ]),
        gap,
        IntrinsicHeight(
          child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Expanded(child: _Metric(Icons.egg_outlined, 'Chick age', 'Day ${s.ageDays.toStringAsFixed(0)}')),
            gap,
            Expanded(
              child: _Metric(
                Icons.track_changes,
                'Target',
                '${s.targetC.toStringAsFixed(1)} °C',
                caption: s.bandC == null
                    ? null
                    : 'Band ${s.bandLow.toStringAsFixed(1)} to ${s.bandHigh.toStringAsFixed(1)} °C',
              ),
            ),
          ]),
        ),
        gap,
        _FanCard(s),
        if (s.explanation != null) ...[gap, _WhyCard(s.explanation!)],
        gap,
        Wrap(
          spacing: Insets.s,
          runSpacing: Insets.s,
          children: [
            StatusChip(
              severity: s.mainsOk ? Severity.ok : Severity.critical,
              icon: s.mainsOk ? Icons.power : Icons.power_off,
              label: s.mainsOk ? 'Mains OK' : 'Mains LOST',
            ),
            StatusChip(
              severity: s.sensorStatus == 'ok' ? Severity.ok : Severity.warning,
              icon: Icons.sensors,
              label: s.sensorStatus == 'ok' ? 'Sensors OK' : 'Sensors ${s.sensorStatus}',
            ),
            for (final a in s.activeAlarms)
              StatusChip(
                severity: Severity.critical,
                icon: Icons.warning_amber_rounded,
                label: a.replaceAll('_', ' '),
              ),
          ],
        ),
      ],
    );
  }
}

class _Metric extends StatelessWidget {
  const _Metric(this.icon, this.label, this.value, {this.caption});

  final IconData icon;
  final String label;
  final String value;
  final String? caption;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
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
            Text(value,
                style: text.headlineSmall?.copyWith(
                    fontWeight: FontWeight.w800, fontFeatures: tabularFigures)),
            if (caption != null) Text(caption!, style: text.bodySmall),
          ],
        ),
      ),
    );
  }
}

class _FanCard extends StatelessWidget {
  const _FanCard(this.s);

  final ZoneState s;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Row(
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
                  Text('Fan', style: text.titleSmall?.copyWith(color: colors.onSurfaceVariant)),
                  Text('${s.fanPct.toStringAsFixed(0)} %',
                      style: text.headlineSmall?.copyWith(
                          fontWeight: FontWeight.w800, fontFeatures: tabularFigures)),
                ],
              ),
            ),
            StatusChip(
              severity: s.fanRunning ? Severity.ok : Severity.critical,
              icon: s.fanRunning ? Icons.check_circle_outline : Icons.block,
              label: s.fanRunning ? 'Running' : 'Stopped',
            ),
          ],
        ),
      ),
    );
  }
}

class _WhyCard extends StatelessWidget {
  const _WhyCard(this.explanation);

  final String explanation;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Icon(Icons.psychology_outlined, size: 20, color: colors.primary),
              const SizedBox(width: Insets.s),
              Text('Last decision', style: text.titleSmall?.copyWith(color: colors.onSurfaceVariant)),
            ]),
            const SizedBox(height: Insets.s),
            Text(explanation, style: text.bodyLarge),
          ],
        ),
      ),
    );
  }
}
