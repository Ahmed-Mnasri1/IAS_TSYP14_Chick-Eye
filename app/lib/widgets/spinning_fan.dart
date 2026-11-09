import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';

import '../theme/app_theme.dart';

/// A fan whose blades turn faster as the fan % rises. Still when the fan is stopped.
class SpinningFan extends StatefulWidget {
  const SpinningFan({
    super.key,
    required this.pct,
    required this.running,
    required this.color,
    this.size = 56,
  });

  final double pct;
  final bool running;
  final Color color;
  final double size;

  @override
  State<SpinningFan> createState() => _SpinningFanState();
}

class _SpinningFanState extends State<SpinningFan>
    with SingleTickerProviderStateMixin {
  late final Ticker _ticker = createTicker(_tick);
  final _angle = ValueNotifier<double>(0);
  Duration _last = Duration.zero;

  double get _turnsPerSecond => 0.2 + widget.pct / 100 * 2.0;

  bool get _shouldSpin => widget.running && widget.pct > 0 && !context.reduceMotion;

  void _tick(Duration elapsed) {
    final dt = (elapsed - _last).inMicroseconds / 1e6;
    _last = elapsed;
    _angle.value = (_angle.value + dt * 2 * math.pi * _turnsPerSecond) % (2 * math.pi);
  }

  void _sync() {
    if (_shouldSpin && !_ticker.isActive) {
      _last = Duration.zero;
      _ticker.start();
    } else if (!_shouldSpin && _ticker.isActive) {
      _ticker.stop();
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _sync();
  }

  @override
  void didUpdateWidget(SpinningFan oldWidget) {
    super.didUpdateWidget(oldWidget);
    _sync();
  }

  @override
  void dispose() {
    _ticker.dispose();
    _angle.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: ValueListenableBuilder<double>(
          valueListenable: _angle,
          builder: (context, angle, _) => Transform.rotate(
            angle: angle,
            child: CustomPaint(
              size: Size.square(widget.size),
              painter: _BladesPainter(widget.color),
            ),
          ),
        ),
      );
}

class _BladesPainter extends CustomPainter {
  _BladesPainter(this.color);

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final r = size.width / 2;
    final paint = Paint()..color = color;
    canvas.translate(r, r);
    for (var i = 0; i < 4; i++) {
      canvas.save();
      canvas.rotate(i * math.pi / 2);
      final blade = Path()
        ..moveTo(0, 0)
        ..cubicTo(r * 0.15, -r * 0.55, r * 0.75, -r * 0.95, r * 0.42, -r * 0.2)
        ..quadraticBezierTo(r * 0.28, r * 0.04, 0, 0);
      canvas.drawPath(blade, paint);
      canvas.restore();
    }
    canvas.drawCircle(Offset.zero, r * 0.16, paint);
  }

  @override
  bool shouldRepaint(_BladesPainter old) => old.color != color;
}
