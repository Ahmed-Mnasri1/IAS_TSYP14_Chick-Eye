import 'package:flutter/material.dart';

import '../models/farm_event.dart';
import '../services/farm_repository.dart';
import '../widgets/offline_banner.dart' show formatLocal;

class AlertsScreen extends StatelessWidget {
  const AlertsScreen({
    super.key,
    required this.events,
    required this.repo,
    required this.isFarmer,
    required this.enabled,
  });

  final List<FarmEvent> events;
  final FarmRepository repo;
  final bool isFarmer;
  final bool enabled;

  Future<void> _send(
      BuildContext context, FarmEvent e, String action) async {
    final messenger = ScaffoldMessenger.of(context);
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
    if (events.isEmpty) return const Center(child: Text('No alerts'));
    return ListView.builder(
      padding: const EdgeInsets.all(8),
      itemCount: events.length,
      itemBuilder: (context, i) {
        final e = events[i];
        final detected = e.detectedAt;
        return Card(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('${e.priority.toUpperCase()}: ${e.title}',
                    style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 4),
                Text(e.diagnosis),
                const SizedBox(height: 4),
                Text(
                  '${detected == null ? '' : formatLocal(detected)} · '
                  '${e.isActive ? 'active' : 'ended'}'
                  '${e.needsAck ? ', not acknowledged' : ''}'
                  '${e.verdict == 'none' ? '' : ', ${e.verdict}'}',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                Wrap(
                  spacing: 8,
                  children: [
                    if (isFarmer && e.needsAck)
                      TextButton(
                        key: Key('ack_${e.id}'),
                        onPressed:
                            enabled ? () => _send(context, e, 'ack') : null,
                        child: const Text('Acknowledge'),
                      ),
                    if (e.verdict == 'none') ...[
                      TextButton(
                        key: Key('confirm_${e.id}'),
                        onPressed:
                            enabled ? () => _send(context, e, 'confirm') : null,
                        child: const Text('Confirm'),
                      ),
                      TextButton(
                        key: Key('reject_${e.id}'),
                        onPressed:
                            enabled ? () => _send(context, e, 'reject') : null,
                        child: const Text('False alarm'),
                      ),
                    ],
                  ],
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}
