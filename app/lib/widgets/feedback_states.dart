import 'package:flutter/material.dart';

import '../l10n/l10n.dart';
import '../theme/app_theme.dart';

/// A friendly message instead of a blank screen.
class EmptyState extends StatelessWidget {
  const EmptyState({
    super.key,
    required this.icon,
    required this.title,
    required this.message,
    this.severity = Severity.neutral,
  });

  final IconData icon;
  final String title;
  final String message;
  final Severity severity;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(severity);
    final text = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.all(Insets.xxl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          CircleAvatar(
            radius: 36,
            backgroundColor: tone.container,
            child: Icon(icon, size: 36, color: tone.onContainer),
          ),
          const SizedBox(height: Insets.l),
          Text(title,
              textAlign: TextAlign.center,
              style: text.titleLarge?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: Insets.xs),
          Text(message,
              textAlign: TextAlign.center,
              style: text.bodyLarge
                  ?.copyWith(color: Theme.of(context).colorScheme.onSurfaceVariant)),
        ],
      ),
    );
  }
}

/// Scrollable even when short, so that pull-to-refresh works on an empty state.
class CenteredScroll extends StatelessWidget {
  const CenteredScroll({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
        builder: (context, box) => SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          child: ConstrainedBox(
            constraints: BoxConstraints(minHeight: box.maxHeight),
            child: Center(child: child),
          ),
        ),
      );
}

/// Grey placeholders that pulse gently while the data loads.
class SkeletonGroup extends StatefulWidget {
  const SkeletonGroup({super.key, required this.heights});

  final List<double> heights;

  @override
  State<SkeletonGroup> createState() => _SkeletonGroupState();
}

class _SkeletonGroupState extends State<SkeletonGroup>
    with SingleTickerProviderStateMixin {
  late final AnimationController _pulse = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 900),
    lowerBound: 0.45,
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (context.reduceMotion) {
      _pulse.stop();
    } else if (!_pulse.isAnimating) {
      _pulse.repeat(reverse: true);
    }
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final color = Theme.of(context).colorScheme.surfaceContainerHighest;
    return Semantics(
      label: context.l.loading,
      child: FadeTransition(
        opacity: _pulse,
        child: ListView(
          key: const Key('skeleton'),
          padding: const EdgeInsets.all(Insets.l),
          physics: const NeverScrollableScrollPhysics(),
          children: [
            for (final h in widget.heights)
              Container(
                height: h,
                margin: const EdgeInsets.only(bottom: Insets.m),
                decoration: BoxDecoration(
                  color: color,
                  borderRadius: BorderRadius.circular(Corners.card),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// One grey placeholder of a fixed height, while a single block loads.
class SkeletonBox extends StatelessWidget {
  const SkeletonBox({super.key, required this.height});

  final double height;

  @override
  Widget build(BuildContext context) => Semantics(
        label: context.l.loading,
        child: Container(
          height: height,
          decoration: BoxDecoration(
            color: Theme.of(context).colorScheme.surfaceContainerHighest,
            borderRadius: BorderRadius.circular(Corners.card),
          ),
        ),
      );
}
