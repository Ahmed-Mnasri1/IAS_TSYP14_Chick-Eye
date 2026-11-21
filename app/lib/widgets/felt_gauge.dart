import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../l10n/l10n.dart';
import '../models/band.dart';
import '../theme/app_theme.dart';
import 'status_chip.dart';

/// Scale drawn on each side of the band.
const _scaleMarginC = 5.0;
const _startAngle = 0.75 * math.pi;
const _sweep = 1.5 * math.pi;
const _dial = 264.0;

/// The main reading: a dial with the age-curve band in green, amber and red beyond it.
class FeltGauge extends StatelessWidget {
  const FeltGauge({
    super.key,
    required this.value,
    required this.low,
    required this.high,
    required this.label,
  });

  final double? value;
  final double low;
  final double high;
  final String label;

  @override
  Widget build(BuildContext context) {
    final position = value == null ? null : classifyBand(value!, low, high);
    final l = context.l;
    final status = context.status;
    final text = Theme.of(context).textTheme;
    final reading = '${value?.toStringAsFixed(1) ?? '--'} ${l.celsius}';
    final colors = Theme.of(context).colorScheme;
    return Semantics(
      label: '$label $reading, ${position == null ? l.noReading : l.band(position)}',
      excludeSemantics: true,
      child: SizedBox(
        width: _dial,
        // the dial is open at the bottom: this trims the unused part
        height: _dial - 36,
        child: TweenAnimationBuilder<double>(
          tween: Tween(end: value ?? (low + high) / 2),
          duration: context.reduceMotion ? Duration.zero : const Duration(milliseconds: 600),
          curve: Curves.easeOutCubic,
          builder: (context, shown, child) => CustomPaint(
            painter: _GaugePainter(
              value: value == null ? null : shown,
              low: low,
              high: high,
              okColor: status.tone(Severity.ok).color,
              warnColor: status.tone(Severity.warning).color,
              critColor: status.tone(Severity.critical).color,
              markerColor: position == null ? colors.outline : status.tone(position.severity).color,
              markerRing: colors.surfaceContainerLow,
            ),
            child: child,
          ),
          child: Padding(
            padding: const EdgeInsets.only(top: Insets.xxl),
            child: Center(
              child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(label, style: text.titleSmall?.copyWith(color: colors.onSurfaceVariant)),
                Text(reading,
                    style: text.displaySmall?.copyWith(
                        fontWeight: FontWeight.w800, fontFeatures: tabularFigures)),
                const SizedBox(height: Insets.s),
                if (position != null)
                  StatusChip(
                    key: const Key('band_status'),
                    severity: position.severity,
                    icon: position == BandPosition.inside
                        ? Icons.check_circle_outline
                        : Icons.warning_amber_rounded,
                    label: l.band(position),
                  )
                else
                  StatusChip(
                    severity: Severity.critical,
                    icon: Icons.sensors_off,
                    label: l.noReading,
                  ),
              ],
            ),
            ),
          ),
        ),
      ),
    );
  }
}

class _GaugePainter extends CustomPainter {
  _GaugePainter({
    required this.value,
    required this.low,
    required this.high,
    required this.okColor,
    required this.warnColor,
    required this.critColor,
    required this.markerColor,
    required this.markerRing,
  });

  final double? value;
  final double low;
  final double high;
  final Color okColor;
  final Color warnColor;
  final Color critColor;
  final Color markerColor;
  final Color markerRing;

  double _angle(double c) {
    final lowest = low - _scaleMarginC;
    final f = (c - lowest) / (high + _scaleMarginC - lowest);
    return _startAngle + f.clamp(0.0, 1.0) * _sweep;
  }

  @override
  void paint(Canvas canvas, Size size) {
    const stroke = 20.0;
    final centre = Offset(size.width / 2, size.width / 2);
    final radius = size.width / 2 - stroke;
    final rect = Rect.fromCircle(center: centre, radius: radius);
    final zones = [
      (low - _scaleMarginC, low - bandWarningWidthC, critColor, 0.35),
      (low - bandWarningWidthC, low, warnColor, 0.55),
      (low, high, okColor, 1.0),
      (high, high + bandWarningWidthC, warnColor, 0.55),
      (high + bandWarningWidthC, high + _scaleMarginC, critColor, 0.35),
    ];
    const gap = 0.02;
    for (final (from, to, color, alpha) in zones) {
      final a = _angle(from) + gap;
      canvas.drawArc(
        rect,
        a,
        _angle(to) - gap - a,
        false,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = stroke
          ..color = color.withValues(alpha: alpha),
      );
    }
    final v = value;
    if (v == null) return;
    final a = _angle(v);
    final at = centre + Offset(math.cos(a), math.sin(a)) * radius;
    canvas.drawCircle(at, stroke * 0.85, Paint()..color = markerRing);
    canvas.drawCircle(at, stroke * 0.6, Paint()..color = markerColor);
  }

  @override
  bool shouldRepaint(_GaugePainter old) =>
      old.value != value || old.low != low || old.high != high || old.markerColor != markerColor;
}
