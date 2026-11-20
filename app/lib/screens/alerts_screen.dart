import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:video_player/video_player.dart';

import '../models/farm_event.dart';
import '../services/farm_repository.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';
import '../widgets/offline_banner.dart' show timeSince;

class AlertsScreen extends StatelessWidget {
  const AlertsScreen({
    super.key,
    required this.events,
    required this.loading,
    required this.repo,
    required this.isFarmer,
    required this.enabled,
    required this.now,
    required this.onRefresh,
  });

  final List<FarmEvent> events;
  final bool loading;
  final FarmRepository repo;
  final bool isFarmer;
  final bool enabled;
  final DateTime now;
  final Future<void> Function() onRefresh;

  Future<void> _send(BuildContext context, FarmEvent e, String action) async {
    final messenger = ScaffoldMessenger.of(context);
    HapticFeedback.mediumImpact();
    try {
      await repo.sendFeedback(e.id, action);
      messenger.showSnackBar(const SnackBar(content: Text('Sent')));
    } on Exception {
      messenger.showSnackBar(
        const SnackBar(
          content: Text('Not sent. Check the connection and try again.'),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    if (loading) return const SkeletonGroup(heights: [168, 168, 168]);
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: events.isEmpty
          ? const CenteredScroll(
              child: EmptyState(
                icon: Icons.check_rounded,
                severity: Severity.ok,
                title: 'All clear',
                message: 'No alerts so far. You will be notified if something needs you.',
              ),
            )
          : ListView.separated(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(Insets.l),
              itemCount: events.length,
              separatorBuilder: (_, _) => const SizedBox(height: Insets.m),
              itemBuilder: (context, i) => _AlertCard(
                event: events[i],
                now: now,
                isFarmer: isFarmer,
                enabled: enabled,
                send: (action) => _send(context, events[i], action),
              ),
            ),
    );
  }
}

class _AlertCard extends StatelessWidget {
  const _AlertCard({
    required this.event,
    required this.now,
    required this.isFarmer,
    required this.enabled,
    required this.send,
  });

  final FarmEvent event;
  final DateTime now;
  final bool isFarmer;
  final bool enabled;
  final void Function(String action) send;

  @override
  Widget build(BuildContext context) {
    final e = event;
    final (severity, icon) = switch (e.priority) {
      'critical' => (Severity.critical, Icons.error_outline),
      'high' => (Severity.warning, Icons.warning_amber_rounded),
      'medium' => (Severity.info, Icons.info_outline),
      _ => (Severity.neutral, Icons.notes),
    };
    final tone = context.status.tone(severity);
    final colors = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final active = e.isActive;
    final ink = active ? tone.onContainer : colors.onSurface;
    final started = e.startedAt;
    final title = e.title.isEmpty
        ? e.title
        : e.title[0].toUpperCase() + e.title.substring(1);
    return Card(
      color: active ? tone.container : null,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(Corners.card),
        side: BorderSide(
          color: tone.color.withValues(alpha: active ? 0.7 : 0.3),
        ),
      ),
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  icon,
                  color: active ? tone.onContainer : tone.color,
                  size: 28,
                ),
                const SizedBox(width: Insets.m),
                Expanded(
                  child: Text(
                    title,
                    style: text.titleLarge?.copyWith(
                      color: ink,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
                Text(
                  e.priority.toUpperCase(),
                  style: text.labelMedium?.copyWith(
                    color: ink,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ],
            ),
            const SizedBox(height: Insets.s),
            Text(e.diagnosis, style: text.bodyLarge?.copyWith(color: ink)),
            if (e.type == 'health_alert') ...[
              const SizedBox(height: Insets.s),
              _VisionEvidence(event: e, tone: tone),
            ],
            const SizedBox(height: Insets.s),
            Text(
              [
                e.statusLabel,
                if (started != null) timeSince(started, now),
                if (e.verdict == 'confirm') 'Confirmed',
                if (e.verdict == 'reject') 'False alarm',
              ].join(' · '),
              style: text.bodyMedium?.copyWith(
                color: ink,
                fontWeight: FontWeight.w600,
              ),
            ),
            if (isFarmer && e.needsAck) ...[
              const SizedBox(height: Insets.m),
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  key: Key('ack_${e.id}'),
                  style: FilledButton.styleFrom(
                    backgroundColor: tone.color,
                    foregroundColor: tone.container,
                  ),
                  onPressed: enabled ? () => send('ack') : null,
                  icon: const Icon(Icons.done_all),
                  label: const Text('Acknowledge'),
                ),
              ),
            ],
            if (e.verdict == 'none') ...[
              const SizedBox(height: Insets.s),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      key: Key('confirm_${e.id}'),
                      onPressed: enabled ? () => send('confirm') : null,
                      child: const Text('Confirm'),
                    ),
                  ),
                  const SizedBox(width: Insets.s),
                  Expanded(
                    child: OutlinedButton(
                      key: Key('reject_${e.id}'),
                      onPressed: enabled ? () => send('reject') : null,
                      child: const Text('False alarm'),
                    ),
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

class _VisionEvidence extends StatelessWidget {
  const _VisionEvidence({required this.event, required this.tone});

  final FarmEvent event;
  final StatusTone tone;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final frame = event.frameWh;
    final box = event.birdBox;
    final frameSize =
        frame != null && frame.length == 2 && frame[0] > 0 && frame[1] > 0
        ? frame
        : null;
    final detectionBox = box != null && box.length == 4 ? box : null;
    final snapshot = Uri.tryParse(event.snapshotUrl ?? '');
    final hasSnapshot =
        snapshot?.scheme == 'https' && snapshot!.host.isNotEmpty;
    final confidence = event.confidence?.clamp(0, 1).toDouble();

    return Container(
      padding: const EdgeInsets.all(Insets.m),
      decoration: BoxDecoration(
        color: tone.container,
        borderRadius: BorderRadius.circular(Corners.card),
        border: Border.all(color: tone.color.withValues(alpha: 0.6)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(Icons.center_focus_weak, color: tone.color),
              const SizedBox(width: Insets.s),
              Expanded(
                child: Text(
                  event.trackId == null
                      ? 'Vision observation'
                      : 'Bird track #${event.trackId}',
                  style: Theme.of(context).textTheme.titleSmall?.copyWith(
                    color: tone.onContainer,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
              if (confidence != null)
                Text(
                  '${(confidence * 100).round()}%',
                  style: Theme.of(context).textTheme.labelLarge?.copyWith(
                    color: tone.onContainer,
                    fontWeight: FontWeight.w800,
                  ),
                ),
            ],
          ),
          if (confidence != null) ...[
            const SizedBox(height: Insets.s),
            ClipRRect(
              borderRadius: BorderRadius.circular(Corners.chip),
              child: LinearProgressIndicator(
                value: confidence,
                minHeight: 7,
                backgroundColor: colors.surface.withValues(alpha: 0.65),
                color: tone.color,
              ),
            ),
          ],
          if (detectionBox != null && frameSize != null) ...[
            const SizedBox(height: Insets.m),
            Text(
              'Detection location',
              style: Theme.of(context).textTheme.labelLarge?.copyWith(
                color: tone.onContainer,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: Insets.xs),
            AspectRatio(
              aspectRatio: (frameSize[0] / frameSize[1]).clamp(0.75, 2.2),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(Corners.control),
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    if (hasSnapshot)
                      Image.network(
                        event.snapshotUrl!,
                        fit: BoxFit.contain,
                        errorBuilder: (_, _, _) => const _FramePlaceholder(),
                      )
                    else
                      const _FramePlaceholder(),
                    CustomPaint(
                      painter: _DetectionPainter(
                        box: detectionBox,
                        frame: frameSize,
                        trackId: event.trackId,
                      ),
                    ),
                  ],
                ),
              ),
            ),
            if (!hasSnapshot) ...[
              const SizedBox(height: Insets.xs),
              Text(
                'Position only — no camera snapshot was attached.',
                style: Theme.of(context).textTheme.bodySmall
                    ?.copyWith(color: tone.onContainer),
              ),
            ],
          ] else if (detectionBox != null) ...[
            const SizedBox(height: Insets.s),
            Text(
              'Box: ${detectionBox.map((v) => v.round()).join(', ')} px',
              style: Theme.of(context).textTheme.bodySmall
                  ?.copyWith(color: tone.onContainer),
            ),
          ],
          if (event.clipUrl == null) ...[
            const SizedBox(height: Insets.s),
            Text(
              'No short clip is attached to this alert.',
              style: Theme.of(context).textTheme.bodySmall
                  ?.copyWith(color: tone.onContainer),
            ),
          ] else ...[
            const SizedBox(height: Insets.s),
            OutlinedButton.icon(
              onPressed: () => showDialog<void>(
                context: context,
                builder: (_) => _ClipPreviewDialog(url: event.clipUrl!),
              ),
              icon: const Icon(Icons.play_circle_outline),
              label: Text(
                event.clipUrl!.startsWith('https://')
                    ? 'Preview short clip'
                    : 'Demo clip details',
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _FramePlaceholder extends StatelessWidget {
  const _FramePlaceholder();

  @override
  Widget build(BuildContext context) => CustomPaint(
    painter: _FrameGridPainter(
      color: Theme.of(context).colorScheme.onSurface.withValues(alpha: 0.13),
      background: Theme.of(context).colorScheme.surfaceContainerHighest,
    ),
    child: Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            Icons.videocam_off_outlined,
            color: Theme.of(context).colorScheme.onSurfaceVariant,
            size: 30,
          ),
          const SizedBox(height: Insets.xs),
          Text(
            'Snapshot unavailable',
            style: Theme.of(context).textTheme.labelMedium,
          ),
        ],
      ),
    ),
  );
}

class _FrameGridPainter extends CustomPainter {
  const _FrameGridPainter({required this.color, required this.background});

  final Color color;
  final Color background;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.drawRect(Offset.zero & size, Paint()..color = background);
    final grid = Paint()
      ..color = color
      ..strokeWidth = 1;
    for (var x = size.width / 4; x < size.width; x += size.width / 4) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), grid);
    }
    for (var y = size.height / 4; y < size.height; y += size.height / 4) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), grid);
    }
  }

  @override
  bool shouldRepaint(_FrameGridPainter oldDelegate) =>
      color != oldDelegate.color || background != oldDelegate.background;
}

class _DetectionPainter extends CustomPainter {
  const _DetectionPainter({
    required this.box,
    required this.frame,
    required this.trackId,
  });

  final List<double> box;
  final List<double> frame;
  final int? trackId;

  @override
  void paint(Canvas canvas, Size size) {
    final left = (box[0] / frame[0] * size.width).clamp(0.0, size.width);
    final top = (box[1] / frame[1] * size.height).clamp(0.0, size.height);
    final right = ((box[0] + box[2]) / frame[0] * size.width).clamp(
      left,
      size.width,
    );
    final bottom = ((box[1] + box[3]) / frame[1] * size.height).clamp(
      top,
      size.height,
    );
    final rect = Rect.fromLTRB(left, top, right, bottom);
    canvas.drawRect(
      rect,
      Paint()
        ..color = const Color(0xFFDC2626)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 3,
    );
    final label = TextPainter(
      text: TextSpan(
        text: trackId == null ? 'Bird' : 'Bird #$trackId',
        style: const TextStyle(
          color: Colors.white,
          fontSize: 11,
          fontWeight: FontWeight.w800,
        ),
      ),
      textDirection: TextDirection.ltr,
    )..layout();
    final labelTop = (top - label.height - 4).clamp(0.0, size.height);
    final labelRect = Rect.fromLTWH(
      left,
      labelTop,
      label.width + 10,
      label.height + 4,
    );
    canvas.drawRRect(
      RRect.fromRectAndRadius(labelRect, const Radius.circular(4)),
      Paint()..color = const Color(0xFFDC2626),
    );
    label.paint(canvas, Offset(left + 5, labelTop + 2));
  }

  @override
  bool shouldRepaint(_DetectionPainter oldDelegate) =>
      box != oldDelegate.box ||
      frame != oldDelegate.frame ||
      trackId != oldDelegate.trackId;
}

class _ClipPreviewDialog extends StatefulWidget {
  const _ClipPreviewDialog({required this.url});

  final String url;

  @override
  State<_ClipPreviewDialog> createState() => _ClipPreviewDialogState();
}

class _ClipPreviewDialogState extends State<_ClipPreviewDialog> {
  VideoPlayerController? _controller;
  Future<void>? _initialization;

  @override
  void initState() {
    super.initState();
    final uri = Uri.tryParse(widget.url);
    if (uri?.scheme == 'https' && uri!.host.isNotEmpty) {
      _controller = VideoPlayerController.networkUrl(uri);
      _initialization = _controller!.initialize();
    }
  }

  @override
  void dispose() {
    _controller?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Health alert clip'),
    content: _controller == null
        ? const Text(
            'This is a simulator-only clip reference. No video file is stored for this alert.',
          )
        : FutureBuilder<void>(
            future: _initialization,
            builder: (context, snapshot) {
              if (snapshot.hasError) {
                return const Text('Could not load the clip.');
              }
              if (snapshot.connectionState != ConnectionState.done) {
                return const SizedBox(
                  height: 180,
                  child: Center(child: CircularProgressIndicator()),
                );
              }
              return Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  AspectRatio(
                    aspectRatio: _controller!.value.aspectRatio,
                    child: VideoPlayer(_controller!),
                  ),
                  IconButton(
                    tooltip: _controller!.value.isPlaying ? 'Pause' : 'Play',
                    onPressed: () {
                      setState(() {
                        _controller!.value.isPlaying
                            ? _controller!.pause()
                            : _controller!.play();
                      });
                    },
                    icon: Icon(
                      _controller!.value.isPlaying
                          ? Icons.pause_circle
                          : Icons.play_circle,
                    ),
                  ),
                ],
              );
            },
          ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Close'),
      ),
    ],
  );
}
