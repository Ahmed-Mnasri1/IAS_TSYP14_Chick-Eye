import 'package:flutter/material.dart';

import '../models/zone_state.dart';
import '../widgets/offline_banner.dart' show formatLocal;

class LiveScreen extends StatelessWidget {
  const LiveScreen({super.key, required this.state});

  final ZoneState? state;

  @override
  Widget build(BuildContext context) {
    final s = state;
    if (s == null) return const Center(child: Text('Waiting for the farm…'));
    final band = s.bandC;
    final seen = s.edgeSeenAt;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Row(children: [
          Expanded(
              child: _Reading('Temperature',
                  '${s.tAirC?.toStringAsFixed(1) ?? '--'} °C')),
          const SizedBox(width: 12),
          Expanded(
              child: _Reading(
                  'Humidity', '${s.rhPct?.toStringAsFixed(0) ?? '--'} %')),
        ]),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(child: _Reading('Fan', '${s.fanPct.toStringAsFixed(0)} %')),
          const SizedBox(width: 12),
          Expanded(child: _Reading('Mode', s.mode)),
        ]),
        const SizedBox(height: 16),
        Text('Target ${s.targetC.toStringAsFixed(1)} °C'
            '${band == null ? '' : ' (band ${band[0].toStringAsFixed(1)} to ${band[1].toStringAsFixed(1)} °C)'}'
            ', day ${s.ageDays.toStringAsFixed(0)}'),
        const SizedBox(height: 4),
        Text('Fan ${s.fanRunning ? 'running' : 'stopped'}, '
            'mains ${s.mainsOk ? 'OK' : 'LOST'}, sensors ${s.sensorStatus}'),
        if (s.explanation != null) ...[
          const SizedBox(height: 4),
          Text(s.explanation!),
        ],
        if (s.activeAlarms.isNotEmpty) ...[
          const SizedBox(height: 16),
          Wrap(
            spacing: 8,
            children: [
              for (final a in s.activeAlarms)
                Chip(
                  avatar: const Icon(Icons.warning_amber, size: 18),
                  label: Text(a.replaceAll('_', ' ')),
                ),
            ],
          ),
        ],
        if (seen != null) ...[
          const SizedBox(height: 16),
          Text('Last update ${formatLocal(seen)}',
              style: Theme.of(context).textTheme.bodySmall),
        ],
      ],
    );
  }
}

class _Reading extends StatelessWidget {
  const _Reading(this.label, this.value);

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(label, style: text.labelLarge),
            const SizedBox(height: 4),
            Text(value, style: text.headlineMedium),
          ],
        ),
      ),
    );
  }
}
