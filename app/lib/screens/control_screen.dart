import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/l10n.dart';
import '../models/command_status.dart';
import '../models/safety_text.dart';
import '../models/zone_state.dart';
import '../services/farm_data.dart';
import '../theme/app_theme.dart';
import '../widgets/status_chip.dart';
import '../widgets/why_sheet.dart';

class ControlScreen extends StatefulWidget {
  const ControlScreen({
    super.key,
    required this.state,
    required this.repo,
    required this.isFarmer,
    required this.enabled,
  });

  final ZoneState? state;
  final FarmData repo;
  final bool isFarmer;
  final bool enabled;

  @override
  State<ControlScreen> createState() => _ControlScreenState();
}

class _ControlScreenState extends State<ControlScreen> {
  double? _chosen;
  Stream<CommandStatus>? _status;

  Future<bool> _confirm(String title, String message, String action) async {
    final yes = await showModalBottomSheet<bool>(
      context: context,
      showDragHandle: true,
      builder: (context) => _ConfirmSheet(title: title, message: message, action: action),
    );
    return yes ?? false;
  }

  Future<void> _run(String title, String message, String action,
      Future<String> Function() send) async {
    if (!await _confirm(title, message, action)) return;
    HapticFeedback.heavyImpact();
    try {
      final id = await send();
      if (mounted) setState(() => _status = widget.repo.watchCommand(id));
    } on Exception {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(context.l.notSent)));
      }
    }
  }

  String? _lockReason(AppLocalizations l) {
    if (!widget.isFarmer) return l.onlyFarmer;
    if (!widget.enabled) return l.commandsDisabled;
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final s = widget.state;
    final l = context.l;
    final reason = _lockReason(l);
    final enabled = reason == null;
    final value = (_chosen ?? s?.fanPct ?? 0).clamp(0, 100).toDouble();
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
    const gap = SizedBox(height: Insets.m);
    final pct = value.toStringAsFixed(0);
    return ListView(
      padding: const EdgeInsets.all(Insets.l),
      children: [
        if (reason != null) ...[_LockedNotice(reason), gap],
        Card(
          child: Padding(
            padding: const EdgeInsets.all(Insets.l),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(l.fanSpeed, style: text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                    ModeChip(mode: s?.mode ?? '?'),
                  ],
                ),
                const SizedBox(height: Insets.l),
                Text('$pct %',
                    key: const Key('fan_value'),
                    textAlign: TextAlign.center,
                    style: text.displayMedium?.copyWith(
                      fontWeight: FontWeight.w800,
                      fontFeatures: tabularFigures,
                      color: enabled ? colors.primary : colors.onSurfaceVariant,
                    )),
                const SizedBox(height: Insets.s),
                Slider(
                  key: const Key('fan_slider'),
                  value: value,
                  max: 100,
                  divisions: 20,
                  label: '$pct %',
                  onChanged: enabled
                      ? (v) {
                          if (v != _chosen) HapticFeedback.selectionClick();
                          setState(() => _chosen = v);
                        }
                      : null,
                ),
                Wrap(
                  alignment: WrapAlignment.center,
                  spacing: Insets.s,
                  runSpacing: Insets.xs,
                  children: [
                    for (final p in const [20, 50, 80, 100])
                      ChoiceChip(
                        key: Key('preset_$p'),
                        tooltip: '$p %',
                        label: Text(switch (p) { 20 => l.presetMin, 100 => l.presetMax, _ => '$p' }),
                        selected: value.round() == p,
                        onSelected: enabled
                            ? (_) {
                                HapticFeedback.selectionClick();
                                setState(() => _chosen = p.toDouble());
                              }
                            : null,
                      ),
                  ],
                ),
                const SizedBox(height: Insets.m),
                FilledButton.icon(
                  key: const Key('manual_apply'),
                  icon: const Icon(Icons.back_hand_outlined),
                  label: Text(l.setManual),
                  onPressed: enabled
                      ? () => _run(
                          l.setFanQ(pct),
                          l.manualStays,
                          l.setTo(pct),
                          () => widget.repo.sendManual(value.round()))
                      : null,
                ),
                gap,
                OutlinedButton.icon(
                  key: const Key('auto_button'),
                  icon: const Icon(Icons.auto_mode),
                  label: Text(l.backToAuto),
                  onPressed: enabled
                      ? () => _run(
                          l.backToAutoQ,
                          l.systemControlsAgain,
                          l.backToAuto,
                          widget.repo.sendAuto)
                      : null,
                ),
              ],
            ),
          ),
        ),
        if (s != null) ...[gap, _Applied(s)],
        if (_status != null) ...[
          gap,
          StreamBuilder<CommandStatus>(
            stream: _status,
            builder: (context, snap) => _CommandProgress(
              snap.data == null ? l.cmdPending : l.command(snap.data!),
              snap.data?.isFinal == true ? Severity.info : Severity.neutral,
            ),
          ),
        ],
      ],
    );
  }
}

class _CommandProgress extends StatelessWidget {
  const _CommandProgress(this.label, this.severity);

  final String label;
  final Severity severity;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(severity);
    return Container(
      padding: const EdgeInsets.all(Insets.m),
      decoration: BoxDecoration(
        color: tone.container,
        borderRadius: BorderRadius.circular(Corners.control),
      ),
      child: Row(children: [
        Icon(Icons.sync_alt, color: tone.onContainer),
        const SizedBox(width: Insets.m),
        Expanded(
          child: Text(label,
              key: const Key('command_status'),
              style: TextStyle(color: tone.onContainer, fontWeight: FontWeight.w600)),
        ),
      ]),
    );
  }
}

class _LockedNotice extends StatelessWidget {
  const _LockedNotice(this.reason);

  final String reason;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(Severity.neutral);
    return Container(
      key: const Key('control_locked'),
      padding: const EdgeInsets.all(Insets.m),
      decoration: BoxDecoration(
        color: tone.container,
        borderRadius: BorderRadius.circular(Corners.control),
      ),
      child: Row(children: [
        Icon(Icons.lock_outline, color: tone.onContainer),
        const SizedBox(width: Insets.m),
        Expanded(
          child: Text(reason,
              style: TextStyle(color: tone.onContainer, fontWeight: FontWeight.w600)),
        ),
      ]),
    );
  }
}

class _Applied extends StatelessWidget {
  const _Applied(this.s);

  final ZoneState s;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final tone = context.status.tone(Severity.warning);
    final l = context.l;
    Widget figure(String label, String value) => Expanded(
          child: Column(children: [
            Text(label, style: text.titleSmall),
            Text(value,
                style: text.headlineSmall?.copyWith(
                    fontWeight: FontWeight.w800, fontFeatures: tabularFigures)),
          ]),
        );
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              figure(l.requested, '${(s.fanRequestPct ?? s.fanPct).toStringAsFixed(0)} %'),
              figure(l.applied, '${s.fanPct.toStringAsFixed(0)} %'),
            ]),
            if (s.why != null) ...[
              const SizedBox(height: Insets.s),
              Center(child: WhyButton(key: const Key('control_why'), why: s.why)),
            ],
            for (final code in s.overrides) ...[
              const SizedBox(height: Insets.m),
              Row(
                key: Key('override_$code'),
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.shield_outlined, color: tone.color),
                  const SizedBox(width: Insets.m),
                  Expanded(
                    child: Text.rich(TextSpan(children: [
                      TextSpan(
                          text: '${safetyNote(code, l).title}. ',
                          style: const TextStyle(fontWeight: FontWeight.w800)),
                      TextSpan(text: safetyNote(code, l).explanation),
                    ]), style: text.bodyLarge),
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

class _ConfirmSheet extends StatelessWidget {
  const _ConfirmSheet({required this.title, required this.message, required this.action});

  final String title;
  final String message;
  final String action;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(Insets.xl, 0, Insets.xl, Insets.xl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(title, style: text.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
            const SizedBox(height: Insets.s),
            Text(message, style: text.bodyLarge),
            const SizedBox(height: Insets.xl),
            FilledButton(
              key: const Key('confirm_yes'),
              onPressed: () => Navigator.pop(context, true),
              child: Text(action),
            ),
            const SizedBox(height: Insets.s),
            OutlinedButton(
              key: const Key('confirm_no'),
              onPressed: () => Navigator.pop(context, false),
              child: Text(context.l.cancel),
            ),
          ],
        ),
      ),
    );
  }
}
