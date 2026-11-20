import 'package:flutter/material.dart';

import '../l10n/l10n.dart';
import '../models/zone_state.dart';
import '../services/link_status.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';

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
    final l = context.l;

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
                            demo ? l.demoPenSimulated : l.pilotFarm,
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
                    _InfoChip(label: l.zoneN('$zone')),
                    _InfoChip(
                      label: state == null ? l.noTelemetry : l.mode(state!.mode),
                    ),
                    _InfoChip(
                      label: healthy ? l.systemHealthy : l.needsAttention,
                    ),
                  ],
                ),
                if (lastSeen != null) ...[
                  const SizedBox(height: Insets.m),
                  Text(
                    l.lastUpdate(l.ago(lastSeen, now)),
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: Insets.xl),
        Text(
          l.devices,
          style: Theme.of(context).textTheme.titleLarge,
        ),
        const SizedBox(height: Insets.s),
        _DeviceTile(
          icon: Icons.router_outlined,
          title: l.edgeGateway,
          detail: lastSeen == null ? l.waitingFirstTelemetry : l.lastSeen(l.ago(lastSeen, now)),
          status: link.commandsAllowed ? l.linkOnline : _linkLabel(l, link.kind),
          severity: link.commandsAllowed ? Severity.ok : Severity.warning,
        ),
        const SizedBox(height: Insets.s),
        _DeviceTile(
          icon: Icons.sensors_outlined,
          title: l.climateSensors,
          detail: state == null ? l.noSensorReading : l.tempHumidity(_sensorLabel(l, state!.sensorStatus)),
          status: _sensorLabel(l, state?.sensorStatus),
          severity: _sensorSeverity(state?.sensorStatus),
        ),
        const SizedBox(height: Insets.s),
        _DeviceTile(
          icon: Icons.air_outlined,
          title: l.ventilationFan,
          detail: state == null ? l.waitingController : l.appliedOutput('${state!.fanPct.round()}'),
          status: state?.fanRunning == true ? l.running : l.stopped,
          severity: state?.fanRunning == true ? Severity.ok : Severity.warning,
        ),
        const SizedBox(height: Insets.s),
        if (state?.mainsOk != null) ...[
          _DeviceTile(
            icon: Icons.power_outlined,
            title: l.mainsPower,
            detail: state?.mainsOk == true ? l.powerAvailable : l.powerLossReported,
            status: state?.mainsOk == true ? l.available : l.unavailable,
            severity: state?.mainsOk == true ? Severity.ok : Severity.critical,
          ),
          const SizedBox(height: Insets.s),
        ],
        _DeviceTile(
          key: const Key('battery_tile'),
          icon: Icons.battery_charging_full_outlined,
          title: l.batteryPack,
          detail: state?.batteryV == null
              ? l.batteryNotMeasured
              : l.batteryDetail(state!.batteryV!.toStringAsFixed(2)),
          status: _batteryLabel(l, state?.batteryV),
          severity: _batterySeverity(state?.batteryV),
        ),
        const SizedBox(height: Insets.s),
        _DeviceTile(
          key: const Key('camera_tile'),
          icon: Icons.videocam_outlined,
          title: l.visionCamera,
          detail: _cameraDetail(l, state?.behaviour),
          status: _cameraLabel(l, state?.behaviour),
          severity: _cameraSeverity(state?.behaviour),
        ),
        const SizedBox(height: Insets.l),
        Text(
          l.farmFootnote,
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }

  static String _batteryLabel(AppLocalizations l, double? v) => v == null
      ? l.batteryNotFitted
      : v < 10.5
          ? l.batteryCritical
          : v < 11.1
              ? l.batteryLowLabel
              : l.batteryGood;

  static Severity _batterySeverity(double? v) => v == null
      ? Severity.neutral
      : v < 10.5
          ? Severity.critical
          : v < 11.1
              ? Severity.warning
              : Severity.ok;

  static String _cameraLabel(AppLocalizations l, Behaviour? b) => switch (b?.status) {
        'ok' => l.camAnalysing,
        'stale' => l.camStale,
        'bad_quality' => l.camBadImage,
        'count_mismatch' => l.camBirdsMissing,
        null => l.camNotConnected,
        _ => l.camNoData,
      };

  static String _cameraDetail(AppLocalizations l, Behaviour? b) => switch (b?.status) {
        'ok' => l.camDetailOk('${b!.birdCount ?? '?'}', '${b.ageS?.round() ?? '?'}'),
        'stale' => l.camNoVision60,
        'bad_quality' => l.camImageIgnored,
        'count_mismatch' => l.visionMissingBirds,
        null => l.camNoDataBox,
        _ => l.camWaitingFirst,
      };

  static Severity _cameraSeverity(Behaviour? b) => switch (b?.status) {
        'ok' => Severity.ok,
        null => Severity.neutral,
        _ => Severity.warning,
      };

  static String _linkLabel(AppLocalizations l, LinkKind kind) => switch (kind) {
    LinkKind.loading => l.linkConnecting,
    LinkKind.online => l.linkOnline,
    LinkKind.phoneOffline => l.linkPhoneOffline,
    LinkKind.farmOffline => l.linkFarmOffline,
  };

  static String _sensorLabel(AppLocalizations l, String? status) => switch (status) {
    'ok' => l.sensorHealthy,
    'degraded' => l.sensorDegraded,
    'failed' => l.sensorNoReadings,
    _ => l.sensorUnknown,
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
