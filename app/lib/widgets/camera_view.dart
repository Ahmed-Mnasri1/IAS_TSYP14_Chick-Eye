import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../l10n/l10n.dart';
import '../models/camera.dart';

/// One camera frame with the vision's boxes and track ids drawn over it. The boxes are drawn here,
/// not in the image, so that they can be hidden at once and so that a highlighted bird stands out.
class CameraView extends StatelessWidget {
  const CameraView({
    super.key,
    required this.frame,
    this.showBoxes = true,
    this.highlight,
    this.borderRadius = 16,
  });

  final CameraFrame frame;
  final bool showBoxes;

  /// Track id drawn in red (a health alert's bird).
  final int? highlight;
  final double borderRadius;

  @override
  Widget build(BuildContext context) {
    final f = frame;
    final ratio = f.size.height == 0 ? 4 / 3 : f.size.width / f.size.height;
    return AspectRatio(
      aspectRatio: ratio.clamp(0.5, 2.5),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(borderRadius),
        child: Stack(
          fit: StackFit.expand,
          children: [
            if (f.jpeg != null)
              Image.memory(f.jpeg!, fit: BoxFit.fill, gaplessPlayback: true, filterQuality: FilterQuality.medium,
                  semanticLabel: context.l.cameraImageOfPen)
            else if (f.scene != null)
              Semantics(
                label: context.l.cameraImageOfPen,
                child: CustomPaint(painter: PenPainter(f.scene!, f.size)),
              )
            else
              const ColoredBox(color: Colors.black),
            if (showBoxes)
              CustomPaint(
                key: const Key('camera_boxes'),
                painter: BoxesPainter(f.detections, f.size, highlight: highlight ?? f.scene?.still),
              ),
          ],
        ),
      ),
    );
  }
}

/// The demo pen: shavings, walls, feeder, drinker and the chicks (drawn like the edge's SyntheticPen).
class PenPainter extends CustomPainter {
  const PenPainter(this.scene, this.frame);

  final PenScene scene;
  final Size frame;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.scale(size.width / frame.width, size.height / frame.height);
    canvas.drawRect(Offset.zero & frame, Paint()..color = const Color(0xFFD6C4A0));
    final speck = Paint()..color = const Color(0xFFC4B08A);
    final rnd = math.Random(3);
    for (var i = 0; i < 260; i++) {
      canvas.drawCircle(Offset(rnd.nextDouble() * frame.width, rnd.nextDouble() * frame.height), 1.4, speck);
    }
    canvas.drawRect(
        Rect.fromLTRB(40, 40, frame.width - 40, frame.height - 30),
        Paint()
          ..color = const Color(0xFF78603C)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 8);
    canvas.drawCircle(Offset(frame.width - 110, 100), 40, Paint()..color = const Color(0xFF9696A0));
    canvas.drawCircle(Offset(frame.width - 110, 100), 26, Paint()..color = const Color(0xFF7FB3D5));
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTWH(70, frame.height - 110, 140, 50), const Radius.circular(6)),
        Paint()..color = const Color(0xFFAA7846));
    for (final (i, p) in scene.birds.indexed) {
      final still = scene.still == i + 1;
      canvas.drawOval(Rect.fromCenter(center: p, width: 46, height: 36),
          Paint()..color = still ? const Color(0xFFE9C850) : const Color(0xFFFAD648));
      canvas.drawCircle(p + const Offset(16, -8), 11, Paint()..color = const Color(0xFFFCE060));
      canvas.drawPath(
          Path()
            ..moveTo(p.dx + 25, p.dy - 10)
            ..lineTo(p.dx + 33, p.dy - 7)
            ..lineTo(p.dx + 25, p.dy - 4)
            ..close(),
          Paint()..color = const Color(0xFFE6781E));
      canvas.drawCircle(p + const Offset(19, -11), 1.8, Paint()..color = Colors.black87);
    }
    canvas.restore();
  }

  @override
  bool shouldRepaint(PenPainter old) => old.scene != scene;
}

class BoxesPainter extends CustomPainter {
  const BoxesPainter(this.detections, this.frame, {this.highlight});

  final List<Detection> detections;
  final Size frame;
  final int? highlight;

  static const ok = Color(0xFF22C55E);
  static const hot = Color(0xFFDC2626);

  @override
  void paint(Canvas canvas, Size size) {
    if (frame.width == 0 || frame.height == 0) return;
    final sx = size.width / frame.width, sy = size.height / frame.height;
    for (final d in detections) {
      final isHot = highlight != null && d.trackId == highlight;
      final color = isHot ? hot : ok;
      final r = Rect.fromLTWH(d.box[0] * sx, d.box[1] * sy, d.box[2] * sx, d.box[3] * sy);
      canvas.drawRRect(
          RRect.fromRectAndRadius(r, const Radius.circular(4)),
          Paint()
            ..color = color
            ..style = PaintingStyle.stroke
            ..strokeWidth = isHot ? 3.5 : 2);
      if (d.trackId == null) continue;
      final label = TextPainter(
        text: TextSpan(
            text: '#${d.trackId}',
            style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w800)),
        textDirection: TextDirection.ltr,
      )..layout();
      final top = (r.top - label.height - 4).clamp(0.0, size.height - label.height - 4);
      canvas.drawRRect(
          RRect.fromRectAndRadius(Rect.fromLTWH(r.left, top, label.width + 8, label.height + 4), const Radius.circular(4)),
          Paint()..color = color);
      label.paint(canvas, Offset(r.left + 4, top + 2));
    }
  }

  @override
  bool shouldRepaint(BoxesPainter old) =>
      old.detections != detections || old.highlight != highlight || old.frame != frame;
}

/// Plays a health alert's clip (frames at [fps]) with play/pause and a scrubber. Respects
/// "remove animations": then it shows the frames one at a time with the scrubber only.
class ClipPlayer extends StatefulWidget {
  const ClipPlayer({super.key, required this.frames, required this.fps, this.highlight});

  final List<CameraFrame> frames;
  final double fps;
  final int? highlight;

  @override
  State<ClipPlayer> createState() => _ClipPlayerState();
}

class _ClipPlayerState extends State<ClipPlayer> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(
    vsync: this,
    duration: Duration(milliseconds: (widget.frames.length / widget.fps * 1000).round().clamp(500, 10000)),
  )..addListener(() => setState(() {}));

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  int get _index => (_c.value * (widget.frames.length - 1)).round().clamp(0, widget.frames.length - 1);

  @override
  Widget build(BuildContext context) {
    if (widget.frames.isEmpty) return const SizedBox.shrink();
    final playing = _c.isAnimating;
    final secs = (_index / widget.fps).toStringAsFixed(1);
    final total = (widget.frames.length / widget.fps).toStringAsFixed(1);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        CameraView(frame: widget.frames[_index], highlight: widget.highlight),
        Row(
          children: [
            IconButton(
              key: const Key('clip_play'),
              iconSize: 36,
              tooltip: playing ? context.l.pause : context.l.playClip,
              icon: Icon(playing ? Icons.pause_circle_filled : Icons.play_circle_fill),
              onPressed: () {
                if (playing) {
                  _c.stop();
                } else {
                  if (_c.value >= 1) _c.value = 0;
                  _c.forward();
                }
                setState(() {});
              },
            ),
            Expanded(
              child: Slider(
                key: const Key('clip_scrub'),
                value: _c.value,
                onChanged: (v) {
                  _c.stop();
                  _c.value = v;
                },
              ),
            ),
            Text(context.l.clipPosition(secs, total), style: Theme.of(context).textTheme.labelMedium),
            const SizedBox(width: 8),
          ],
        ),
      ],
    );
  }
}
