import 'package:flutter/material.dart';

import '../models/command_status.dart';
import '../models/zone_state.dart';
import '../services/farm_repository.dart';

class ControlScreen extends StatefulWidget {
  const ControlScreen({
    super.key,
    required this.state,
    required this.repo,
    required this.isFarmer,
    required this.enabled,
  });

  final ZoneState? state;
  final FarmRepository repo;
  final bool isFarmer;
  final bool enabled;

  @override
  State<ControlScreen> createState() => _ControlScreenState();
}

class _ControlScreenState extends State<ControlScreen> {
  double? _chosen;
  Stream<CommandStatus>? _status;

  Future<bool> _confirm(String question) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        content: Text(question),
        actions: [
          TextButton(
            key: const Key('confirm_no'),
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            key: const Key('confirm_yes'),
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Yes'),
          ),
        ],
      ),
    );
    return yes ?? false;
  }

  Future<void> _run(String question, Future<String> Function() send) async {
    if (!await _confirm(question)) return;
    try {
      final id = await send();
      if (mounted) setState(() => _status = widget.repo.watchCommand(id));
    } on Exception {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
            content:
                Text('Not sent. Check the connection and try again.')));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (!widget.isFarmer) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(16),
          child: Text('Only the farmer can control the fan.'),
        ),
      );
    }
    final s = widget.state;
    final value = _chosen ?? s?.fanPct ?? 0;
    final enabled = widget.enabled;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text('Mode: ${s?.mode ?? '?'}',
            style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: 24),
        Text('Fan speed: ${value.toStringAsFixed(0)} %'),
        Slider(
          key: const Key('fan_slider'),
          value: value.clamp(0, 100).toDouble(),
          max: 100,
          divisions: 20,
          label: '${value.toStringAsFixed(0)} %',
          onChanged: enabled ? (v) => setState(() => _chosen = v) : null,
        ),
        FilledButton(
          key: const Key('manual_apply'),
          onPressed: enabled
              ? () => _run(
                  'Switch to manual and set the fan to ${value.toStringAsFixed(0)} %? '
                  'It stays manual until you go back to automatic.',
                  () => widget.repo.sendManual(value.round()))
              : null,
          child: const Text('Set manual speed'),
        ),
        const SizedBox(height: 12),
        OutlinedButton(
          key: const Key('auto_button'),
          onPressed: enabled
              ? () => _run('Go back to automatic control?', widget.repo.sendAuto)
              : null,
          child: const Text('Back to automatic'),
        ),
        const SizedBox(height: 16),
        const Text('Safety limits always apply, even in manual.'),
        if (_status != null)
          Padding(
            padding: const EdgeInsets.only(top: 16),
            child: StreamBuilder<CommandStatus>(
              stream: _status,
              builder: (context, snap) => Text(
                snap.data?.label ?? 'Sending to the farm…',
                key: const Key('command_status'),
              ),
            ),
          ),
      ],
    );
  }
}
