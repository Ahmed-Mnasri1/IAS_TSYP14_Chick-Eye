import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:video_player/video_player.dart';

import '../l10n/l10n.dart';
import '../models/farm_event.dart';
import '../services/farm_data.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';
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
    final l = context.l;
    HapticFeedback.mediumImpact();
    try {
      await widget.repo.sendFeedback(e.id, action);
      messenger.showSnackBar(SnackBar(content: Text(l.sent)));
    } on Exception {
      messenger.showSnackBar(SnackBar(content: Text(l.notSent)));
    }
  }

  Widget _filters(BuildContext context) {
    final count = {
      for (final f in AlertFilter.values) f: widget.events.where((e) => matches(f, e)).length,
    };
    final l = context.l;
    String label(AlertFilter f) => switch (f) {
          AlertFilter.active => l.filterActive,
          AlertFilter.all => l.filterAll,
          AlertFilter.climate => l.filterClimate,
          AlertFilter.camera => l.filterCamera,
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
                      title: context.l.allClear,
                      message: widget.events.isEmpty ? context.l.noAlertsYet : context.l.nothingInList,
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
    final l = context.l;
    final title = l.headline(e);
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
                  l.priority(e.priority),
                  style: text.labelMedium?.copyWith(
                    color: ink,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ],
            ),
            const SizedBox(height: Insets.s),
            Text(l.diagnosis(e), style: text.bodyLarge?.copyWith(color: ink)),
            if (e.type == 'health_alert') ...[
              const SizedBox(height: Insets.s),
              _VisionEvidence(event: e, tone: tone),
            ],
            const SizedBox(height: Insets.s),
            Text(
              [
                l.eventStatus(e),
                if (started != null) l.ago(started, now),
                if (e.confirmed) l.statusConfirmed,
                if (e.rejected) l.statusFalseAlarm,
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
                  label: Text(l.acknowledge),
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
                      child: Text(l.confirm),
                    ),
                  ),
                  const SizedBox(width: Insets.s),
                  Expanded(
                    child: OutlinedButton(
                      key: Key('reject_${e.id}'),
                      onPressed: enabled ? () => send('reject') : null,
                      child: Text(l.falseAlarm),
                    ),
                  ),
                ],
              ),
            ],
            if (open != null) ...[
              const SizedBox(height: Insets.s),
              Align(
                alignment: AlignmentDirectional.centerEnd,
                child: Text(e.isVision ? l.clipAndTimeline : l.timelineLink,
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
    final l = context.l;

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
                  event.trackId == null ? l.visionObservation : l.birdTrack('${event.trackId}'),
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
              l.detectionLocation,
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
                        label: event.trackId == null ? l.bird : l.birdN('${event.trackId}'),
                        direction: Directionality.of(context),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            if (!hasSnapshot) ...[
              const SizedBox(height: Insets.xs),
              Text(
                l.positionOnly,
                style: Theme.of(context).textTheme.bodySmall
                    ?.copyWith(color: tone.onContainer),
              ),
            ],
          ] else if (detectionBox != null) ...[
            const SizedBox(height: Insets.s),
            Text(
              l.boxPx(detectionBox.map((v) => v.round()).join(', ')),
              style: Theme.of(context).textTheme.bodySmall
                  ?.copyWith(color: tone.onContainer),
            ),
          ],
          if (event.clipUrl == null) ...[
            const SizedBox(height: Insets.s),
            Text(
              l.noClip,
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
                event.clipUrl!.startsWith('https://') ? l.previewClip : l.demoClipDetails,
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
            context.l.snapshotUnavailable,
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
    required this.label,
    required this.direction,
  });

  final List<double> box;
  final List<double> frame;
  final String label;
  final TextDirection direction;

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
    final tag = TextPainter(
      text: TextSpan(
        text: label,
        style: const TextStyle(
          color: Colors.white,
          fontSize: 11,
          fontWeight: FontWeight.w800,
        ),
      ),
      textDirection: direction,
    )..layout();
    final labelTop = (top - tag.height - 4).clamp(0.0, size.height);
    final labelRect = Rect.fromLTWH(
      left,
      labelTop,
      tag.width + 10,
      tag.height + 4,
    );
    canvas.drawRRect(
      RRect.fromRectAndRadius(labelRect, const Radius.circular(4)),
      Paint()..color = const Color(0xFFDC2626),
    );
    tag.paint(canvas, Offset(left + 5, labelTop + 2));
  }

  @override
  bool shouldRepaint(_DetectionPainter oldDelegate) =>
      box != oldDelegate.box ||
      frame != oldDelegate.frame ||
      label != oldDelegate.label;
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
    title: Text(context.l.healthAlertClip),
    content: _controller == null
        ? Text(context.l.simulatorClip)
        : FutureBuilder<void>(
            future: _initialization,
            builder: (context, snapshot) {
              if (snapshot.hasError) {
                return Text(context.l.clipLoadFailed);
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
                    tooltip: _controller!.value.isPlaying ? context.l.pause : context.l.play,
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
        child: Text(context.l.close),
      ),
    ],
  );
}
