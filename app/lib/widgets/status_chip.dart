import 'package:flutter/material.dart';

import '../l10n/l10n.dart';
import '../theme/app_theme.dart';

class StatusChip extends StatelessWidget {
  const StatusChip({
    super.key,
    required this.severity,
    required this.icon,
    required this.label,
  });

  final Severity severity;
  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(severity);
    return AnimatedContainer(
      duration: context.reduceMotion ? Duration.zero : const Duration(milliseconds: 250),
      padding: const EdgeInsets.symmetric(horizontal: Insets.m, vertical: Insets.s - 2),
      decoration: BoxDecoration(
        color: tone.container,
        borderRadius: BorderRadius.circular(Corners.chip),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 18, color: tone.onContainer),
          const SizedBox(width: Insets.xs + 2),
          Flexible(
            child: Text(label,
                style: TextStyle(
                    color: tone.onContainer,
                    fontSize: 14,
                    fontWeight: FontWeight.w700)),
          ),
        ],
      ),
    );
  }
}

/// AUTO, MANUAL or FALLBACK.
class ModeChip extends StatelessWidget {
  const ModeChip({super.key, required this.mode});

  final String mode;

  @override
  Widget build(BuildContext context) {
    final (severity, icon) = switch (mode) {
      'AUTO' => (Severity.ok, Icons.auto_mode),
      'MANUAL' => (Severity.info, Icons.back_hand_outlined),
      'FALLBACK' => (Severity.warning, Icons.shield_outlined),
      _ => (Severity.neutral, Icons.help_outline),
    };
    return StatusChip(severity: severity, icon: icon, label: context.l.mode(mode));
  }
}
