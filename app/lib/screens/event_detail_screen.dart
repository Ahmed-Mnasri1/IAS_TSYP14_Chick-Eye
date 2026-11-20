import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart';

import '../models/camera.dart';
import '../models/farm_event.dart';
import '../services/camera_client.dart';
import '../services/farm_data.dart';
import '../theme/app_theme.dart';
import '../widgets/camera_view.dart';
import '../widgets/offline_banner.dart' show timeSince;

(Severity, IconData) eventLook(FarmEvent e) => switch (e.priority) {
      'critical' => (Severity.critical, Icons.error_outline),
      'high' => (Severity.warning, Icons.warning_amber_rounded),
      'medium' => (Severity.info, e.isVision ? Icons.center_focus_strong : Icons.info_outline),
      _ => (Severity.neutral, Icons.notes),
    };

/// One alert, its full story as a timeline, and for a camera alert the bird's frame and clip.
/// It follows the live event list, so an acknowledgement shows up here at once.
class EventDetailScreen extends StatefulWidget {
  const EventDetailScreen({
    super.key,
    required this.eventId,
    required this.events,
    required this.repo,
    required this.isFarmer,
    required this.enabled,
    this.initial,
    this.clientFor,
    this.clock = DateTime.now,
  });

  final String eventId;
  final Stream<List<FarmEvent>> events;
  final FarmEvent? initial;
  final FarmData repo;
  final bool isFarmer;
  final bool enabled;
  final CameraClient Function(EdgeLan lan)? clientFor;
  final DateTime Function() clock;

  @override
  State<EventDetailScreen> createState() => _EventDetailScreenState();
}

class _EventDetailScreenState extends State<EventDetailScreen> {
  FarmEvent? _event;
  StreamSubscription<List<FarmEvent>>? _sub;
  Future<AlertMedia?>? _media;
  bool _sending = false;

  @override
  void initState() {
    super.initState();
    _event = widget.initial;
    _sub = widget.events.listen((list) {
      for (final e in list) {
        if (e.id == widget.eventId && mounted) setState(() => _event = e);
      }
    });
    if (_event?.isVision ?? false) _media = _loadMedia();
  }

  /// On the farm network the edge has the media at once; away, the copy in the cloud.
  Future<AlertMedia?> _loadMedia() async {
    final id = widget.eventId;
    try {
      final lan = await widget.repo.watchEdgeLan().first.timeout(const Duration(seconds: 2));
      if (lan != null) {
        final c = (widget.clientFor ?? CameraClient.new)(lan);
        final m = await c.media(id);
        c.close();
        if (m != null) return m;
      }
    } on Exception {
      // not on the farm network
    }
    return widget.repo.alertMedia(id);
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  Future<void> _send(String action) async {
    final messenger = ScaffoldMessenger.of(context);
    HapticFeedback.mediumImpact();
    setState(() => _sending = true);
    try {
      await widget.repo.sendFeedback(widget.eventId, action);
      messenger.showSnackBar(SnackBar(
          content: Text(switch (action) {
        'ack' => 'Acknowledged. The SMS reminders stop.',
        'confirm' => 'Confirmed. Thank you: this improves the detection.',
        _ => 'Marked as a false alarm. Thank you.',
      })));
    } on Exception {
      messenger.showSnackBar(const SnackBar(content: Text('Not sent. Check the connection and try again.')));
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final e = _event;
    final text = Theme.of(context).textTheme;
    if (e == null) {
      return Scaffold(appBar: AppBar(), body: const Center(child: CircularProgressIndicator()));
    }
    final (severity, icon) = eventLook(e);
    final tone = context.status.tone(severity);
    final now = widget.clock().toUtc();
    final enabled = widget.enabled && !_sending;
    return Scaffold(
      appBar: AppBar(title: const Text('Alert')),
      body: ListView(
        padding: const EdgeInsets.all(Insets.l),
        children: [
          Material(
              color: e.isActive ? tone.container : Theme.of(context).colorScheme.surfaceContainerLow,
              borderRadius: BorderRadius.circular(Corners.card),
              child: Padding(
                padding: const EdgeInsets.all(Insets.l),
                child: Row(children: [
                  Hero(
                    tag: 'event_${e.id}',
                    child: Icon(icon, size: 36, color: e.isActive ? tone.onContainer : tone.color),
                  ),
                  const SizedBox(width: Insets.m),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(e.headline,
                          style: text.headlineSmall?.copyWith(
                              fontWeight: FontWeight.w800, color: e.isActive ? tone.onContainer : null)),
                      Text(
                        [
                          e.statusLabel,
                          if (e.startedAt != null) 'began ${timeSince(e.startedAt!, now)}',
                          e.priority,
                        ].join(' · '),
                        style: text.bodyMedium?.copyWith(color: e.isActive ? tone.onContainer : null),
                      ),
                    ]),
                  ),
                ]),
              ),
          ),
          const SizedBox(height: Insets.l),
          Text(e.diagnosis, style: text.bodyLarge),
          if (e.isVision) ...[
            const SizedBox(height: Insets.l),
            _MediaBlock(media: _media, event: e),
          ],
          const SizedBox(height: Insets.l),
          if (widget.isFarmer && e.needsAck)
            FilledButton.icon(
              key: const Key('detail_ack'),
              style: FilledButton.styleFrom(backgroundColor: tone.color, foregroundColor: tone.container),
              onPressed: enabled ? () => _send('ack') : null,
              icon: const Icon(Icons.done_all),
              label: const Text('Acknowledge'),
            ),
          if (e.verdict == 'none') ...[
            const SizedBox(height: Insets.s),
            Row(children: [
              Expanded(
                child: OutlinedButton.icon(
                  key: const Key('detail_confirm'),
                  onPressed: enabled ? () => _send('confirm') : null,
                  icon: const Icon(Icons.thumb_up_alt_outlined),
                  label: const Text('Confirm'),
                ),
              ),
              const SizedBox(width: Insets.s),
              Expanded(
                child: OutlinedButton.icon(
                  key: const Key('detail_reject'),
                  onPressed: enabled ? () => _send('reject') : null,
                  icon: const Icon(Icons.thumb_down_alt_outlined),
                  label: const Text('False alarm'),
                ),
              ),
            ]),
          ],
          if (!widget.enabled) ...[
            const SizedBox(height: Insets.s),
            Text('Buttons are disabled while the farm or this phone is offline.', style: text.bodySmall),
          ],
          const SizedBox(height: Insets.xl),
          Text('What happened', style: text.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
          const SizedBox(height: Insets.m),
          EventTimeline(steps: e.timeline, now: now),
        ],
      ),
    );
  }
}

class _MediaBlock extends StatelessWidget {
  const _MediaBlock({required this.media, required this.event});

  final Future<AlertMedia?>? media;
  final FarmEvent event;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return FutureBuilder<AlertMedia?>(
      future: media,
      builder: (context, snap) {
        if (snap.connectionState != ConnectionState.done) {
          return const AspectRatio(aspectRatio: 4 / 3, child: Center(child: CircularProgressIndicator()));
        }
        final m = snap.data;
        if (m == null) {
          return Card(
            child: Padding(
              padding: const EdgeInsets.all(Insets.l),
              child: Row(children: [
                const Icon(Icons.hide_image_outlined),
                const SizedBox(width: Insets.m),
                Expanded(
                    child: Text('The frame and clip of this alert are not available yet. They come with the '
                        'next sync from the farm.', style: text.bodyMedium)),
              ]),
            ),
          );
        }
        final track = m.trackId ?? event.trackId;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(track == null ? 'The bird' : 'Bird #$track, highlighted in red',
                style: text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
            const SizedBox(height: Insets.s),
            CameraView(key: const Key('alert_frame'), frame: m.frame, highlight: track),
            if (m.clip.isNotEmpty) ...[
              const SizedBox(height: Insets.l),
              Text('Clip, ${(m.clipLength.inMilliseconds / 1000).toStringAsFixed(0)} s before the alert',
                  style: text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
              const SizedBox(height: Insets.s),
              ClipPlayer(key: const Key('alert_clip'), frames: m.clip, fps: m.clipFps, highlight: track),
            ],
          ],
        );
      },
    );
  }
}

/// The steps of an event, oldest first, on a vertical line.
class EventTimeline extends StatelessWidget {
  const EventTimeline({super.key, required this.steps, required this.now});

  final List<TimelineStep> steps;
  final DateTime now;

  static IconData icon(String kind) => switch (kind) {
        'onset' => Icons.trending_up,
        'detected' => Icons.sensors,
        'alerted' => Icons.notifications_active_outlined,
        'delivered' => Icons.phone_android,
        'action' => Icons.bolt,
        'acked' => Icons.done_all,
        'verdict' => Icons.rate_review_outlined,
        'cleared' => Icons.check_circle_outline,
        'recovered' => Icons.favorite_border,
        _ => Icons.circle_outlined,
      };

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final ok = context.status.tone(Severity.ok);
    final fmt = DateFormat('HH:mm:ss');
    return Column(
      key: const Key('event_timeline'),
      children: [
        for (final (i, s) in steps.indexed)
          IntrinsicHeight(
            child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              SizedBox(
                width: 40,
                child: Column(children: [
                  CircleAvatar(
                    radius: 16,
                    backgroundColor: s.kind == 'recovered' || s.kind == 'cleared' ? ok.container : colors.secondaryContainer,
                    child: Icon(icon(s.kind), size: 18,
                        color: s.kind == 'recovered' || s.kind == 'cleared' ? ok.onContainer : colors.onSecondaryContainer),
                  ),
                  if (i < steps.length - 1)
                    Expanded(child: Container(width: 2, color: colors.outlineVariant)),
                ]),
              ),
              const SizedBox(width: Insets.m),
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.only(bottom: Insets.l),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Expanded(child: Text(s.title, style: text.titleSmall?.copyWith(fontWeight: FontWeight.w800))),
                      Text(fmt.format(s.at.toLocal()),
                          style: text.labelMedium?.copyWith(fontFeatures: tabularFigures, color: colors.onSurfaceVariant)),
                    ]),
                    if (s.detail.isNotEmpty) Text(s.detail, style: text.bodyMedium),
                    if (i > 0)
                      Text('+${_gap(s.at.difference(steps[i - 1].at))}',
                          style: text.bodySmall?.copyWith(color: colors.onSurfaceVariant)),
                  ]),
                ),
              ),
            ]),
          ),
      ],
    );
  }

  static String _gap(Duration d) => d.inSeconds < 60
      ? '${d.inSeconds} s'
      : d.inMinutes < 60
          ? '${d.inMinutes} min ${d.inSeconds % 60 == 0 ? '' : '${d.inSeconds % 60} s'}'.trim()
          : '${d.inHours} h ${d.inMinutes % 60} min';
}
