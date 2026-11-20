import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../models/farm_event.dart';
import '../services/farm_repository.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';
import '../widgets/offline_banner.dart' show timeSince;

class AlertsScreen extends StatelessWidget {
  const AlertsScreen({
    super.key,
    required this.events,
    required this.loading,
    required this.repo,
    required this.isFarmer,
    required this.enabled,
    required this.now,
    required this.onRefresh,
  });

  final List<FarmEvent> events;
  final bool loading;
  final FarmRepository repo;
  final bool isFarmer;
  final bool enabled;
  final DateTime now;
  final Future<void> Function() onRefresh;

  Future<void> _send(BuildContext context, FarmEvent e, String action) async {
    final messenger = ScaffoldMessenger.of(context);
    HapticFeedback.mediumImpact();
    try {
      await repo.sendFeedback(e.id, action);
      messenger.showSnackBar(const SnackBar(content: Text('Sent')));
    } on Exception {
      messenger.showSnackBar(const SnackBar(
          content: Text('Not sent. Check the connection and try again.')));
    }
  }

  @override
  Widget build(BuildContext context) {
    if (loading) return const SkeletonGroup(heights: [168, 168, 168]);
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: events.isEmpty
          ? const CenteredScroll(
              child: EmptyState(
                icon: Icons.check_rounded,
                severity: Severity.ok,
                title: 'All clear',
                message: 'No alerts so far. You will be notified if something needs you.',
              ),
            )
          : ListView.separated(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(Insets.l),
              itemCount: events.length,
              separatorBuilder: (_, _) => const SizedBox(height: Insets.m),
              itemBuilder: (context, i) => _AlertCard(
                event: events[i],
                now: now,
                isFarmer: isFarmer,
                enabled: enabled,
                send: (action) => _send(context, events[i], action),
              ),
            ),
    );
  }
}

class _AlertCard extends StatelessWidget {
  const _AlertCard({
    required this.event,
    required this.now,
    required this.isFarmer,
    required this.enabled,
    required this.send,
  });

  final FarmEvent event;
  final DateTime now;
  final bool isFarmer;
  final bool enabled;
  final void Function(String action) send;

  @override
  Widget build(BuildContext context) {
    final e = event;
    final (severity, icon) = switch (e.priority) {
      'critical' => (Severity.critical, Icons.error_outline),
      'high' => (Severity.warning, Icons.warning_amber_rounded),
      'medium' => (Severity.info, Icons.info_outline),
      _ => (Severity.neutral, Icons.notes),
    };
    final tone = context.status.tone(severity);
    final colors = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final active = e.isActive;
    final ink = active ? tone.onContainer : colors.onSurface;
    final started = e.startedAt;
    final title = e.title.isEmpty ? e.title : e.title[0].toUpperCase() + e.title.substring(1);
    return Card(
      color: active ? tone.container : null,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(Corners.card),
        side: BorderSide(color: tone.color.withValues(alpha: active ? 0.7 : 0.3)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Icon(icon, color: active ? tone.onContainer : tone.color, size: 28),
              const SizedBox(width: Insets.m),
              Expanded(
                child: Text(title,
                    style: text.titleLarge?.copyWith(color: ink, fontWeight: FontWeight.w800)),
              ),
              Text(e.priority.toUpperCase(),
                  style: text.labelMedium?.copyWith(color: ink, fontWeight: FontWeight.w800)),
            ]),
            const SizedBox(height: Insets.s),
            Text(e.diagnosis, style: text.bodyLarge?.copyWith(color: ink)),
            if (e.type == 'health_alert') ...[
              const SizedBox(height: Insets.s),
              if (e.birdBox != null)
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(Insets.m),
                  decoration: BoxDecoration(
                    color: tone.container,
                    borderRadius: BorderRadius.circular(Corners.card),
                    border: Border.all(color: tone.color),
                  ),
                  child: Row(children: [
                    Icon(Icons.center_focus_weak, color: tone.color),
                    const SizedBox(width: Insets.s),
                    Expanded(
                      child: Text(
                        'Bird observation'
                        '${e.confidence == null ? '' : ' · confidence ${(e.confidence! * 100).round()}%'}'
                        '${e.birdBox == null ? '' : ' · box ${e.birdBox!.map((v) => v.round()).join(', ')}'}',
                        style: text.bodyMedium?.copyWith(color: ink),
                      ),
                    ),
                  ]),
                ),
              if (e.clipUrl != null) ...[
                const SizedBox(height: Insets.s),
                OutlinedButton.icon(
                  onPressed: () {
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(content: Text('Clip: ${e.clipUrl}')),
                    );
                  },
                  icon: const Icon(Icons.play_circle_outline),
                  label: const Text('View short clip'),
                ),
              ],
            ],
            const SizedBox(height: Insets.s),
            Text(
              [
                e.statusLabel,
                if (started != null) timeSince(started, now),
                if (e.verdict == 'confirm') 'Confirmed',
                if (e.verdict == 'reject') 'False alarm',
              ].join(' · '),
              style: text.bodyMedium?.copyWith(color: ink, fontWeight: FontWeight.w600),
            ),
            if (isFarmer && e.needsAck) ...[
              const SizedBox(height: Insets.m),
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  key: Key('ack_${e.id}'),
                  style: FilledButton.styleFrom(
                      backgroundColor: tone.color, foregroundColor: tone.container),
                  onPressed: enabled ? () => send('ack') : null,
                  icon: const Icon(Icons.done_all),
                  label: const Text('Acknowledge'),
                ),
              ),
            ],
            if (e.verdict == 'none') ...[
              const SizedBox(height: Insets.s),
              Row(children: [
                Expanded(
                  child: OutlinedButton(
                    key: Key('confirm_${e.id}'),
                    onPressed: enabled ? () => send('confirm') : null,
                    child: const Text('Confirm'),
                  ),
                ),
                const SizedBox(width: Insets.s),
                Expanded(
                  child: OutlinedButton(
                    key: Key('reject_${e.id}'),
                    onPressed: enabled ? () => send('reject') : null,
                    child: const Text('False alarm'),
                  ),
                ),
              ]),
            ],
          ],
        ),
      ),
    );
  }
}
