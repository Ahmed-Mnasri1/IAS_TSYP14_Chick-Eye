import 'package:flutter/material.dart';

import '../models/zone_state.dart';
import '../services/link_status.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';
import '../widgets/offline_banner.dart' show timeSince;

class FarmScreen extends StatelessWidget {
  const FarmScreen({
    super.key,
    required this.farmId,
    required this.zone,
    required this.state,
    required this.link,
    required this.loading,
    required this.now,
    this.demo = false,
  });

  final String farmId;
  final int zone;
  final ZoneState? state;
  final LinkStatus link;
  final bool loading;
  final DateTime now;
  final bool demo;

  @override
  Widget build(BuildContext context) {
    if (loading) return const SkeletonGroup(heights: [150, 210, 170]);
    final colors = Theme.of(context).colorScheme;
    final healthy =
        link.commandsAllowed &&
        state?.sensorStatus == 'ok' &&
        state?.fanRunning == true &&
        (state?.mainsOk ?? true) &&
        (state?.batteryV ?? 12) >= 11.1;
    final lastSeen = link.since;

    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.all(Insets.l),
      children: [
        Card(
          color: colors.primaryContainer,
          child: Padding(
            padding: const EdgeInsets.all(Insets.l),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    CircleAvatar(
                      backgroundColor: colors.primary,
                      foregroundColor: colors.onPrimary,
                      child: const Icon(Icons.agriculture_outlined),
                    ),
                    const SizedBox(width: Insets.m),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            demo ? 'Demo pen (simulated)' : 'Zaghouan pilot farm',
                            style: Theme.of(context).textTheme.titleLarge,
                          ),
                          Text(
                            farmId,
                            style: Theme.of(context).textTheme.bodyMedium,
                          ),
                        ],
                      ),
                    ),
                    Icon(
                      healthy
                          ? Icons.check_circle
                          : Icons.warning_amber_rounded,
                      color: healthy
                          ? colors.primary
                          : context.status.tone(Severity.warning).color,
                    ),
                  ],
                ),
                const SizedBox(height: Insets.l),
                Wrap(
                  spacing: Insets.s,
                  runSpacing: Insets.s,
                  children: [
                    _InfoChip(label: 'Zone $zone'),
                    _InfoChip(
                      label: state == null ? 'No telemetry' : state!.mode,
                    ),
                    _InfoChip(
                      label: healthy ? 'System healthy' : 'Needs attention',
                    ),
                  ],
                ),
                if (lastSeen != null) ...[
                  const SizedBox(height: Insets.m),
                  Text(
                    'Last update ${timeSince(lastSeen, now)}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: Insets.xl),
        Text(
          'Devices & connections',
          style: Theme.of(context).textTheme.titleLarge,
        ),
        const SizedBox(height: Insets.s),
        _DeviceTile(
          icon: Icons.router_outlined,
          title: 'Edge gateway',
          detail: lastSeen == null
              ? 'Waiting for first telemetry'
              : 'Last seen ${timeSince(lastSeen, now)}',
          status: link.commandsAllowed ? 'Online' : _linkLabel(link.kind),
          severity: link.commandsAllowed ? Severity.ok : Severity.warning,
        ),
        const SizedBox(height: Insets.s),
        _DeviceTile(
          icon: Icons.sensors_outlined,
          title: 'Climate sensors',
          detail: state == null
              ? 'No sensor reading received'
              : 'Temperature and humidity · ${state!.sensorStatus}',
          status: _sensorLabel(state?.sensorStatus),
          severity: _sensorSeverity(state?.sensorStatus),
        ),
        const SizedBox(height: Insets.s),
        _DeviceTile(
          icon: Icons.air_outlined,
          title: 'Ventilation fan',
          detail: state == null
              ? 'Waiting for controller telemetry'
              : 'Applied output ${state!.fanPct.round()}%',
          status: state?.fanRunning == true ? 'Running' : 'Stopped',
          severity: state?.fanRunning == true ? Severity.ok : Severity.warning,
        ),
        const SizedBox(height: Insets.s),
        if (state?.mainsOk != null) ...[
          _DeviceTile(
            icon: Icons.power_outlined,
            title: 'Mains power',
            detail: state?.mainsOk == true
                ? 'Power available at the controller'
                : 'Power loss reported by the controller',
            status: state?.mainsOk == true ? 'Available' : 'Unavailable',
            severity: state?.mainsOk == true ? Severity.ok : Severity.critical,
          ),
          const SizedBox(height: Insets.s),
        ],
        _DeviceTile(
          key: const Key('battery_tile'),
          icon: Icons.battery_charging_full_outlined,
          title: 'Battery (12 V pack)',
          detail: state?.batteryV == null
              ? 'Not measured by this controller'
              : '${state!.batteryV!.toStringAsFixed(2)} V. Recharge below 11.1 V; an SMS goes out at 10.5 V.',
          status: _batteryLabel(state?.batteryV),
          severity: _batterySeverity(state?.batteryV),
        ),
        const SizedBox(height: Insets.s),
        _DeviceTile(
          key: const Key('camera_tile'),
          icon: Icons.videocam_outlined,
          title: 'Vision camera',
          detail: _cameraDetail(state?.behaviour),
          status: _cameraLabel(state?.behaviour),
          severity: _cameraSeverity(state?.behaviour),
        ),
        const SizedBox(height: Insets.l),
        Text(
          'Statuses come from the latest edge telemetry. The camera status comes from the vision messages '
          'the farm box received (contract v1). This pilot runs on a battery: there is no mains to watch.',
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }

  static String _batteryLabel(double? v) => v == null
      ? 'Not fitted'
      : v < 10.5
          ? 'Critical'
          : v < 11.1
              ? 'Low'
              : 'Good';

  static Severity _batterySeverity(double? v) => v == null
      ? Severity.neutral
      : v < 10.5
          ? Severity.critical
          : v < 11.1
              ? Severity.warning
              : Severity.ok;

  static String _cameraLabel(Behaviour? b) => switch (b?.status) {
        'ok' => 'Analysing',
        'stale' => 'Stale',
        'bad_quality' => 'Bad image',
        'count_mismatch' => 'Birds missing',
        null => 'Not connected',
        _ => 'No data',
      };

  static String _cameraDetail(Behaviour? b) => switch (b?.status) {
        'ok' => '${b!.birdCount ?? '?'} birds seen, analysis ${b.ageS?.round() ?? '?'} s old',
        'stale' => 'No vision message for over 60 s',
        'bad_quality' => 'Image too dark or changing: indices ignored',
        'count_mismatch' => 'The camera does not see every bird',
        null => 'No camera data has reached the farm box yet',
        _ => 'Waiting for the first vision message',
      };

  static Severity _cameraSeverity(Behaviour? b) => switch (b?.status) {
        'ok' => Severity.ok,
        null => Severity.neutral,
        _ => Severity.warning,
      };

  static String _linkLabel(LinkKind kind) => switch (kind) {
    LinkKind.loading => 'Connecting',
    LinkKind.online => 'Online',
    LinkKind.phoneOffline => 'Phone offline',
    LinkKind.farmOffline => 'Farm offline',
  };

  static String _sensorLabel(String? status) => switch (status) {
    'ok' => 'Healthy',
    'degraded' => 'Degraded',
    'failed' => 'No readings',
    _ => 'Unknown',
  };

  static Severity _sensorSeverity(String? status) => switch (status) {
    'ok' => Severity.ok,
    'degraded' => Severity.warning,
    'failed' => Severity.critical,
    _ => Severity.neutral,
  };
}

class _InfoChip extends StatelessWidget {
  const _InfoChip({required this.label});

  final String label;

  @override
  Widget build(BuildContext context) =>
      Chip(visualDensity: VisualDensity.compact, label: Text(label));
}

class _DeviceTile extends StatelessWidget {
  const _DeviceTile({
    super.key,
    required this.icon,
    required this.title,
    required this.detail,
    required this.status,
    required this.severity,
  });

  final IconData icon;
  final String title;
  final String detail;
  final String status;
  final Severity severity;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(severity);
    final colors = Theme.of(context).colorScheme;
    return Card(
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(
          horizontal: Insets.l,
          vertical: Insets.s,
        ),
        leading: Icon(icon, color: tone.color, size: 28),
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
        subtitle: Padding(
          padding: const EdgeInsets.only(top: Insets.xs),
          child: Text(detail),
        ),
        trailing: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 112),
          child: Text(
            status,
            textAlign: TextAlign.end,
            style: Theme.of(context).textTheme.labelMedium?.copyWith(
              color: severity == Severity.neutral
                  ? colors.onSurfaceVariant
                  : tone.color,
              fontWeight: FontWeight.w800,
            ),
          ),
        ),
      ),
    );
  }
}
