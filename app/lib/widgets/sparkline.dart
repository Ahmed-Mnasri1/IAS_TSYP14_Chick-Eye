import 'package:flutter/material.dart';

/// A small trend line without axes, for a metric tile. Nulls are gaps.
class Sparkline extends StatelessWidget {
  const Sparkline(this.values, {super.key, required this.color, this.height = 28, this.min, this.max});

  final List<double?> values;
  final Color color;
  final double height;
  final double? min;
  final double? max;

  /// Rising, falling or flat over the series, for a screen reader and the arrow icon.
  static int trend(List<double?> values, {double flat = 0.05}) {
    final v = values.whereType<double>().toList();
    if (v.length < 2) return 0;
    final span = (v.reduce((a, b) => a > b ? a : b) - v.reduce((a, b) => a < b ? a : b)).abs();
    final d = v.last - v.first;
    if (span == 0 || d.abs() <= flat * (span == 0 ? 1 : span) || d.abs() < 1e-9) return 0;
    return d > 0 ? 1 : -1;
  }

  @override
  Widget build(BuildContext context) => SizedBox(
        height: height,
        width: double.infinity,
        child: CustomPaint(painter: _SparkPainter(values, color, min, max)),
      );
}

class _SparkPainter extends CustomPainter {
  _SparkPainter(this.values, this.color, this.min, this.max);

  final List<double?> values;
  final Color color;
  final double? min;
  final double? max;

  @override
  void paint(Canvas canvas, Size size) {
    final v = values.whereType<double>();
    if (v.length < 2) return;
    final lo = min ?? v.reduce((a, b) => a < b ? a : b);
    var hi = max ?? v.reduce((a, b) => a > b ? a : b);
    if (hi - lo < 1e-9) hi = lo + 1;
    final line = Path(), fill = Path();
    var started = false;
    Offset? last;
    for (var i = 0; i < values.length; i++) {
      final y = values[i];
      if (y == null) {
        started = false;
        continue;
      }
      final p = Offset(i / (values.length - 1) * size.width, size.height - (y - lo) / (hi - lo) * (size.height - 4) - 2);
      if (!started) {
        line.moveTo(p.dx, p.dy);
        fill.moveTo(p.dx, size.height);
        fill.lineTo(p.dx, p.dy);
        started = true;
      } else {
        line.lineTo(p.dx, p.dy);
        fill.lineTo(p.dx, p.dy);
      }
      last = p;
    }
    if (last != null) {
      fill.lineTo(last.dx, size.height);
      fill.close();
    }
    canvas.drawPath(fill, Paint()..color = color.withValues(alpha: 0.14));
    canvas.drawPath(
        line,
        Paint()
          ..color = color
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2
          ..strokeCap = StrokeCap.round
          ..strokeJoin = StrokeJoin.round);
    if (last != null) canvas.drawCircle(last, 3, Paint()..color = color);
  }

  @override
  bool shouldRepaint(_SparkPainter old) => old.values != values || old.color != color;
}
