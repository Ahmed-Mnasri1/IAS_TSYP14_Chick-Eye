import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../l10n/l10n.dart';
import '../models/camera.dart';
import '../models/farm_event.dart';
import '../services/camera_client.dart';
import '../services/farm_data.dart';
import '../theme/app_theme.dart';
import '../widgets/camera_view.dart';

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
  Future<AlertMedia?>? _lanMedia;
  Stream<AlertMedia?>? _cloudMedia;
  bool _sending = false;

  @override
  void initState() {
    super.initState();
    _event = widget.initial;
    _watchMedia();
    _sub = widget.events.listen((list) {
      for (final e in list) {
        if (e.id == widget.eventId && mounted) {
          setState(() {
            _event = e;
            _watchMedia();
          });
          break;
        }
      }
    });
  }

  void _watchMedia() {
    if (_event?.isVision != true || _cloudMedia != null) return;
    _cloudMedia = widget.repo.watchAlertMedia(widget.eventId);
    _lanMedia = _loadLanMedia();
  }

  Future<AlertMedia?> _loadLanMedia() async {
    try {
      final lan = await widget.repo.watchEdgeLan().first.timeout(const Duration(seconds: 2));
      if (lan == null || !mounted) return null;
      final client = (widget.clientFor ?? CameraClient.new)(lan);
      try {
        return await client.media(widget.eventId);
      } finally {
        client.close();
      }
    } on Exception {
      return null;
    }
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  Future<void> _send(String action) async {
    final messenger = ScaffoldMessenger.of(context);
    final l = context.l;
    HapticFeedback.mediumImpact();
    setState(() => _sending = true);
    try {
      await widget.repo.sendFeedback(widget.eventId, action);
      messenger.showSnackBar(SnackBar(
          content: Text(switch (action) {
        'ack' => l.ackSnack,
        'confirm' => l.confirmSnack,
        _ => l.rejectSnack,
      })));
    } on Exception {
      messenger.showSnackBar(SnackBar(content: Text(l.notSent)));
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
    final l = context.l;
    return Scaffold(
      appBar: AppBar(title: Text(l.alertTitle)),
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
                      Text(l.headline(e),
                          style: text.headlineSmall?.copyWith(
                              fontWeight: FontWeight.w800, color: e.isActive ? tone.onContainer : null)),
                      Text(
                        [
                          l.eventStatus(e),
                          if (e.startedAt != null) l.began(l.ago(e.startedAt!, now)),
                          l.priority(e.priority),
                        ].join(' · '),
                        style: text.bodyMedium?.copyWith(color: e.isActive ? tone.onContainer : null),
                      ),
                    ]),
                  ),
                ]),
              ),
          ),
          const SizedBox(height: Insets.l),
          Text(l.diagnosis(e), style: text.bodyLarge),
          if (e.isVision) ...[
            const SizedBox(height: Insets.l),
            StreamBuilder<AlertMedia?>(
              stream: _cloudMedia,
              builder: (context, cloud) => FutureBuilder<AlertMedia?>(
                future: _lanMedia,
                builder: (context, lan) => _MediaBlock(
                  media: cloud.data ?? lan.data,
                  loading: cloud.connectionState == ConnectionState.waiting ||
                      lan.connectionState == ConnectionState.waiting,
                  event: e,
                ),
              ),
            ),
          ],
          const SizedBox(height: Insets.l),
          if (widget.isFarmer && e.needsAck)
            FilledButton.icon(
              key: const Key('detail_ack'),
              style: FilledButton.styleFrom(backgroundColor: tone.color, foregroundColor: tone.container),
              onPressed: enabled ? () => _send('ack') : null,
              icon: const Icon(Icons.done_all),
              label: Text(l.acknowledge),
            ),
          if (e.verdict == 'none') ...[
            const SizedBox(height: Insets.s),
            Row(children: [
              Expanded(
                child: OutlinedButton.icon(
                  key: const Key('detail_confirm'),
                  onPressed: enabled ? () => _send('confirm') : null,
                  icon: const Icon(Icons.thumb_up_alt_outlined),
                  label: Text(l.confirm),
                ),
              ),
              const SizedBox(width: Insets.s),
              Expanded(
                child: OutlinedButton.icon(
                  key: const Key('detail_reject'),
                  onPressed: enabled ? () => _send('reject') : null,
                  icon: const Icon(Icons.thumb_down_alt_outlined),
                  label: Text(l.falseAlarm),
                ),
              ),
            ]),
          ],
          if (!widget.enabled) ...[
            const SizedBox(height: Insets.s),
            Text(l.buttonsDisabledOffline, style: text.bodySmall),
          ],
          const SizedBox(height: Insets.xl),
          Text(l.whatHappened, style: text.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
          const SizedBox(height: Insets.m),
          EventTimeline(steps: e.timeline, now: now),
        ],
      ),
    );
  }
}

class _MediaBlock extends StatelessWidget {
  const _MediaBlock({required this.media, required this.loading, required this.event});

  final AlertMedia? media;
  final bool loading;
  final FarmEvent event;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final l = context.l;
    if (loading && media == null) {
      return const AspectRatio(aspectRatio: 4 / 3, child: Center(child: CircularProgressIndicator()));
    }
    final m = media;
    if (m == null) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(Insets.l),
          child: Row(children: [
            const Icon(Icons.hide_image_outlined),
            const SizedBox(width: Insets.m),
            Expanded(
                child: Text(l.mediaNotAvailable, style: text.bodyMedium)),
          ]),
        ),
      );
    }
    final track = m.trackId ?? event.trackId;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(track == null ? l.theBird : l.birdHighlighted('$track'),
            style: text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: Insets.s),
        CameraView(key: const Key('alert_frame'), frame: m.frame, highlight: track),
        if (m.clip.isNotEmpty) ...[
          const SizedBox(height: Insets.l),
          Text(l.clipBefore((m.clipLength.inMilliseconds / 1000).toStringAsFixed(0)),
              style: text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: Insets.s),
          ClipPlayer(key: const Key('alert_clip'), frames: m.clip, fps: m.clipFps, highlight: track),
        ],
      ],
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
    final l = context.l;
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
                      Expanded(
                          child: Text(l.stepTitle(s), style: text.titleSmall?.copyWith(fontWeight: FontWeight.w800))),
                      Text(l.date('HH:mm:ss', s.at),
                          style: text.labelMedium?.copyWith(fontFeatures: tabularFigures, color: colors.onSurfaceVariant)),
                    ]),
                    if (l.stepDetail(s).isNotEmpty) Text(l.stepDetail(s), style: text.bodyMedium),
                    if (i > 0)
                      Text('+${l.gap(s.at.difference(steps[i - 1].at))}',
                          style: text.bodySmall?.copyWith(color: colors.onSurfaceVariant)),
                  ]),
                ),
              ),
            ]),
          ),
      ],
    );
  }
}
