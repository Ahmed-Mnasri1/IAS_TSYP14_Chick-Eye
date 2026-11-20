import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:video_player/video_player.dart';

import '../models/farm_event.dart';
import '../services/farm_data.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';
import '../widgets/offline_banner.dart' show timeSince;
import 'event_detail_screen.dart' show eventLook;

enum AlertFilter { active, all, climate, camera }

class AlertsScreen extends StatefulWidget {
  const AlertsScreen({
    super.key,
    required this.events,
    required this.loading,
    required this.repo,
    required this.isFarmer,
    required this.enabled,
    required this.now,
    required this.onRefresh,
    this.onOpen,
  });

  final List<FarmEvent> events;
  final bool loading;
  final FarmData repo;
  final bool isFarmer;
  final bool enabled;
  final DateTime now;
  final Future<void> Function() onRefresh;

  /// Opens the alert's timeline (and its camera evidence).
  final void Function(FarmEvent)? onOpen;

  @override
  State<AlertsScreen> createState() => _AlertsScreenState();
}

class _AlertsScreenState extends State<AlertsScreen> {
  AlertFilter _filter = AlertFilter.all;

  static const _climate = {
    'heat_stress', 'cold_stress', 'heat_emergency', 'cold_emergency', 'high_humidity', 'low_humidity',
  };

  bool _keep(FarmEvent e) => matches(_filter, e);

  static bool matches(AlertFilter f, FarmEvent e) => switch (f) {
        AlertFilter.all => true,
        AlertFilter.active => e.isActive || e.needsAck,
        AlertFilter.climate => _climate.contains(e.type),
        AlertFilter.camera => e.isVision || e.type == 'behaviour_not_climate',
      };

  Future<void> _send(BuildContext context, FarmEvent e, String action) async {
    final messenger = ScaffoldMessenger.of(context);
    HapticFeedback.mediumImpact();
    try {
      await widget.repo.sendFeedback(e.id, action);
      messenger.showSnackBar(const SnackBar(content: Text('Sent')));
    } on Exception {
      messenger.showSnackBar(
        const SnackBar(
          content: Text('Not sent. Check the connection and try again.'),
        ),
      );
    }
  }

  Widget _filters(BuildContext context) {
    final count = {
      for (final f in AlertFilter.values) f: widget.events.where((e) => matches(f, e)).length,
    };
    String label(AlertFilter f) => switch (f) {
          AlertFilter.active => 'Needs you',
          AlertFilter.all => 'All',
          AlertFilter.climate => 'Climate',
          AlertFilter.camera => 'Camera',
        };
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.fromLTRB(Insets.l, Insets.m, Insets.l, 0),
      child: Row(children: [
        for (final f in AlertFilter.values) ...[
          FilterChip(
            key: Key('filter_${f.name}'),
            label: Text('${label(f)} (${count[f]})'),
            selected: _filter == f,
            onSelected: (_) {
              HapticFeedback.selectionClick();
              setState(() => _filter = f);
            },
          ),
          const SizedBox(width: Insets.s),
        ],
      ]),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (widget.loading) return const SkeletonGroup(heights: [168, 168, 168]);
    final events = widget.events.where(_keep).toList();
    return Column(
      children: [
        if (widget.events.isNotEmpty) _filters(context),
        Expanded(
          child: RefreshIndicator(
            onRefresh: widget.onRefresh,
            child: events.isEmpty
                ? CenteredScroll(
                    child: EmptyState(
                      icon: Icons.check_rounded,
                      severity: Severity.ok,
                      title: 'All clear',
                      message: widget.events.isEmpty
                          ? 'No alerts so far. You will be notified if something needs you.'
                          : 'Nothing in this list. Other alerts are under All.',
                    ),
                  )
                : ListView.separated(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.all(Insets.l),
                    itemCount: events.length,
                    separatorBuilder: (_, _) => const SizedBox(height: Insets.m),
                    itemBuilder: (context, i) => _AlertCard(
                      key: ValueKey(events[i].id),
                      event: events[i],
                      now: widget.now,
                      isFarmer: widget.isFarmer,
                      enabled: widget.enabled,
                      send: (action) => _send(context, events[i], action),
                      open: widget.onOpen == null ? null : () => widget.onOpen!(events[i]),
                    ),
                  ),
          ),
        ),
      ],
    );
  }
}

class _AlertCard extends StatelessWidget {
  const _AlertCard({
    super.key,
    required this.event,
    required this.now,
    required this.isFarmer,
    required this.enabled,
    required this.send,
    this.open,
  });

  final FarmEvent event;
  final DateTime now;
  final bool isFarmer;
  final bool enabled;
  final void Function(String action) send;
  final VoidCallback? open;

  @override
  Widget build(BuildContext context) {
    final e = event;
    final (severity, icon) = eventLook(e);
    final tone = context.status.tone(severity);
    final colors = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final active = e.isActive;
    final ink = active ? tone.onContainer : colors.onSurface;
    final started = e.startedAt;
    final title = e.headline;
    return Card(
      color: active ? tone.container : null,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(Corners.card),
        side: BorderSide(
          color: tone.color.withValues(alpha: active ? 0.7 : 0.3),
        ),
      ),
      child: InkWell(
        key: Key('open_${e.id}'),
        onTap: open == null
            ? null
            : () {
                HapticFeedback.selectionClick();
                open!();
              },
        child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Hero(tag: 'event_${e.id}', child: Icon(
                  icon,
                  color: active ? tone.onContainer : tone.color,
                  size: 28,
                )),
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
                if (e.confirmed) 'Confirmed',
                if (e.rejected) 'False alarm',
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
            if (open != null) ...[
              const SizedBox(height: Insets.s),
              Align(
                alignment: Alignment.centerRight,
                child: Text(e.isVision ? 'Clip and timeline ›' : 'Timeline ›',
                    style: text.labelLarge?.copyWith(color: ink, fontWeight: FontWeight.w800)),
              ),
            ],
          ],
        ),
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
