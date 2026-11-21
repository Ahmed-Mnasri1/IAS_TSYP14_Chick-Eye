import 'package:flutter/material.dart';

import '../l10n/l10n.dart';
import '../models/decision_why.dart';
import '../theme/app_theme.dart';

/// The "Why?" button of a fan decision. Hidden when the farm did not record one.
class WhyButton extends StatelessWidget {
  const WhyButton({super.key, required this.why, this.at, this.compact = false});

  final DecisionWhy? why;

  /// When the decision was made (History entries).
  final DateTime? at;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final w = why;
    if (w == null) return const SizedBox.shrink();
    final l = context.l;
    return compact
        ? TextButton.icon(
            icon: const Icon(Icons.help_outline, size: 20),
            label: Text(l.whyButton),
            onPressed: () => showWhySheet(context, w, at: at),
          )
        : OutlinedButton.icon(
            icon: const Icon(Icons.help_outline),
            label: Text(l.whyButton),
            onPressed: () => showWhySheet(context, w, at: at),
          );
  }
}

Future<void> showWhySheet(BuildContext context, DecisionWhy w, {DateTime? at}) =>
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (context) {
        final l = context.l;
        final text = Theme.of(context).textTheme;
        final note = l.whyFeltNote(w);
        return SafeArea(
          child: Padding(
            key: const Key('why_sheet'),
            padding: const EdgeInsets.fromLTRB(Insets.xl, 0, Insets.xl, Insets.xl),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(l.whyTitle(w.fanPct?.toStringAsFixed(0) ?? '--'),
                    style: text.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
                if (at != null) Text(l.dateTime(at), style: text.bodySmall),
                const SizedBox(height: Insets.m),
                Text(l.whySentence(w),
                    key: const Key('why_sentence'),
                    style: text.bodyLarge?.copyWith(fontWeight: FontWeight.w600, fontFeatures: tabularFigures)),
                if (note != null) ...[
                  const SizedBox(height: Insets.s),
                  Text(note, style: text.bodySmall),
                ],
              ],
            ),
          ),
        );
      },
    );
