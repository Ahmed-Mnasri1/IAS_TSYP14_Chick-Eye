import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../l10n/l10n.dart';
import '../models/camera.dart';
import '../models/farm_event.dart';
import '../models/history_point.dart';
import '../models/zone_state.dart';
import '../services/camera_client.dart';
import '../services/farm_data.dart';
import '../theme/app_theme.dart';
import '../widgets/camera_view.dart';
import '../widgets/feedback_states.dart';
import '../widgets/sparkline.dart';
import '../widgets/status_chip.dart';

/// Live frames older than this: the camera counts as offline.
const cameraOfflineAfter = Duration(seconds: 5);

/// A remote snapshot older than this (3 missed 5-minute snapshots): the camera counts as offline.
const snapshotOfflineAfter = Duration(minutes: 15);

enum CameraMode { live, remote }

/// What the vision sees. On the farm network: the live MJPEG of the edge (or the demo pen), with
/// the boxes and track ids drawn by the app. Away from the farm: the latest snapshot the farm put in
/// Firestore (Spark has no video). Under it: the flock's behaviour and the vision's health alerts.
class CameraScreen extends StatefulWidget {
  const CameraScreen({
    super.key,
    required this.repo,
    required this.state,
    required this.events,
    required this.now,
    required this.onOpenEvent,
    this.clientFor,
  });

  final FarmData repo;
  final ZoneState? state;
  final List<FarmEvent> events;
  final DateTime now;
  final void Function(FarmEvent) onOpenEvent;

  /// Builds the farm-network client (tests inject a fake).
  final CameraClient Function(EdgeLan lan)? clientFor;

  @override
  State<CameraScreen> createState() => _CameraScreenState();
}

class _CameraScreenState extends State<CameraScreen> {
  final List<StreamSubscription<Object?>> _subs = [];
  StreamSubscription<CameraFrame>? _live;
  Timer? _probe;
  CameraClient? _client;
  CameraStatus? _status;
  CameraSnapshot? _snapshot;
  bool _snapshotLoaded = false;
  CameraFrame? _frame;
  DateTime? _frameAt;
  bool _showBoxes = true;
  CameraMode? _chosen;
  bool _visible = true;
  bool _lanReachable = false;
  int _probeMisses = 0;
  List<HistoryPoint> _trend = const [];

  bool get _demo => widget.repo.isDemo;

  CameraMode get _mode => _chosen ?? (_demo || _lanReachable ? CameraMode.live : CameraMode.remote);

  @override
  void initState() {
    super.initState();
    _subs
      ..add(widget.repo.watchCameraSnapshot().listen((s) => _set(() {
            _snapshot = s;
            _snapshotLoaded = true;
          })))
      ..add(widget.repo.watchEdgeLan().listen(_onLan));
    _loadTrend();
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // hidden tab: stop the stream, which saves data and battery
    _visible = TickerMode.valuesOf(context).enabled;
    _visible ? _startLive() : _stopLive();
  }

  void _set(VoidCallback f) {
    if (mounted) setState(f);
  }

  Future<void> _loadTrend() async {
    try {
      final h = await widget.repo.history(limit: 72);
      _set(() => _trend = h);
    } on Exception {
      // trends are optional
    }
  }

  void _onLan(EdgeLan? lan) {
    _client?.close();
    _probeMisses = 0;
    _client = lan == null ? null : (widget.clientFor ?? CameraClient.new)(lan);
    _probeNow();
    _probe?.cancel();
    if (_client != null) _probe = Timer.periodic(const Duration(seconds: 5), (_) => _probeNow());
  }

  Future<void> _probeNow() async {
    final c = _client;
    if (c == null) return _set(() => _lanReachable = false);
    final s = await c.status();
    _set(() {
      if (s != null) {
        _status = s;
        _probeMisses = 0;
        _lanReachable = true;
        return;
      }
      // One slow answer on a busy hotspot is not "away from the farm": the live view stays while
      // frames still arrive, and falls back to the latest photo only after 3 misses in a row (15 s).
      _probeMisses++;
      final flowing = _frameAt != null && DateTime.now().difference(_frameAt!) < const Duration(seconds: 5);
      if (_probeMisses >= 3 && !flowing) {
        _status = null;
        _lanReachable = false;
      }
    });
    if (s != null && _live == null) _startLive();
  }

  void _startLive() {
    if (!_visible || _live != null || _mode != CameraMode.live) return;
    final source = widget.repo.liveFrames() ?? _client?.frames();
    if (source == null) return;
    _live = source.listen(
      (f) => _set(() {
        _frame = f;
        _frameAt = DateTime.now();
      }),
      onError: (Object _) {
        _stopLive();
        Timer(const Duration(seconds: 3), _startLive);   // the stream dropped: try again
      },
      onDone: _stopLive,
      cancelOnError: true,
    );
  }

  void _stopLive() {
    _live?.cancel();
    _live = null;
  }

  @override
  void dispose() {
    _stopLive();
    _probe?.cancel();
    for (final s in _subs) {
      s.cancel();
    }
    _client?.close();
    super.dispose();
  }

  bool get _liveOffline =>
      _frame == null ||
      _frameAt == null ||
      DateTime.now().difference(_frameAt!) > cameraOfflineAfter ||
      (_status != null && !_status!.online);

  @override
  Widget build(BuildContext context) {
    final b = widget.state?.behaviour;
    final visionEvents = widget.events.where((e) => e.isVision).toList();
    final l = context.l;
    return RefreshIndicator(
      onRefresh: () async {
        await _probeNow();
        await _loadTrend();
      },
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(Insets.l),
        children: [
          _modeBar(context),
          const SizedBox(height: Insets.m),
          _viewer(context),
          ..._visionWarnings(context, b),
          const SizedBox(height: Insets.xl),
          _SectionTitle(l.flockBehaviour, trailing: _l3Chip(context)),
          const SizedBox(height: Insets.s),
          BehaviourPanel(behaviour: b, trend: _trend),
          const SizedBox(height: Insets.xl),
          _SectionTitle(l.cameraHealthAlerts,
              trailing: Text(l.activeCount(visionEvents.where((e) => e.isActive).length),
                  style: Theme.of(context).textTheme.labelLarge)),
          const SizedBox(height: Insets.s),
          if (visionEvents.isEmpty)
            _Hint(icon: Icons.verified_outlined, text: l.noUnusualChicken)
          else
            for (final e in visionEvents) ...[
              _HealthAlertTile(event: e, now: widget.now, onTap: () => widget.onOpenEvent(e)),
              const SizedBox(height: Insets.s),
            ],
          const SizedBox(height: Insets.l),
          _Hint(icon: Icons.lock_outline, text: l.imagesPrivate),
        ],
      ),
    );
  }

  Widget _modeBar(BuildContext context) {
    final canLive = _demo || _lanReachable;
    final l = context.l;
    return Row(
      children: [
        Expanded(
          child: SegmentedButton<CameraMode>(
            key: const Key('camera_mode'),
            showSelectedIcon: false,
            style: const ButtonStyle(minimumSize: WidgetStatePropertyAll(Size(0, minTouchTarget - 8))),
            segments: [
              ButtonSegment(
                value: CameraMode.live,
                enabled: canLive,
                icon: const Icon(Icons.videocam_outlined),
                label: Text(l.cameraLive),
              ),
              ButtonSegment(
                value: CameraMode.remote,
                icon: const Icon(Icons.photo_outlined),
                label: Text(l.latestPhoto),
              ),
            ],
            selected: {_mode},
            onSelectionChanged: (v) {
              HapticFeedback.selectionClick();
              setState(() => _chosen = v.first);
              v.first == CameraMode.live ? _startLive() : _stopLive();
            },
          ),
        ),
        const SizedBox(width: Insets.s),
        IconButton.filledTonal(
          key: const Key('boxes_toggle'),
          iconSize: 26,
          style: IconButton.styleFrom(minimumSize: const Size(minTouchTarget - 8, minTouchTarget - 8)),
          tooltip: _showBoxes ? l.hideBoxes : l.showBoxes,
          isSelected: _showBoxes,
          icon: const Icon(Icons.crop_free),
          selectedIcon: const Icon(Icons.center_focus_strong),
          onPressed: () {
            HapticFeedback.selectionClick();
            setState(() => _showBoxes = !_showBoxes);
          },
        ),
      ],
    );
  }

  Widget _viewer(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final l = context.l;
    if (_mode == CameraMode.live) {
      final f = _frame;
      if (f == null || _liveOffline) {
        return _OfflineCard(
          key: const Key('camera_offline'),
          title: _demo || _lanReachable ? l.cameraOffline : l.notOnFarmNetwork,
          message: _demo || _lanReachable ? l.cameraOfflineMessage : l.notOnFarmNetworkMessage,
          onRetry: _probeNow,
        );
      }
      return _FramedViewer(
        frame: f,
        showBoxes: _showBoxes,
        badge: _LiveBadge(demo: _demo, backup: _status?.fromBackup == true),
        caption: [
          if (_demo) l.demoPen else if (_status?.fromBackup == true) l.liveFromBackup else l.liveFromFarm,
          // 'none': the edge has no boxes for this frame (stale vision, or a recording with its own
          // detections drawn in), so the count is unknown, not zero.
          if (f.boxesFrom != 'none') l.birdsSeen(f.detections.length),
          if (f.boxesFrom == 'vision') l.boxesFromVision,
        ].join(' · '),
      );
    }
    final s = _snapshot;
    if (!_snapshotLoaded) return const SkeletonBox(height: 260);
    if (s == null) {
      return _OfflineCard(
        key: const Key('camera_none'),
        title: l.noCameraPhoto,
        message: l.noCameraPhotoMessage,
      );
    }
    final age = widget.now.difference(s.ts);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _FramedViewer(
          frame: s.frame,
          showBoxes: _showBoxes,
          badge: StatusChip(
            severity: age > snapshotOfflineAfter ? Severity.warning : Severity.info,
            icon: Icons.schedule,
            label: l.ago(s.ts, widget.now),
          ),
          caption: [
            s.reason == 'alert' ? l.photoOfAlert : l.latestPhotoEvery5,
            if (s.birdCount != null) l.birdsCount(s.birdCount!),
          ].join(' · '),
        ),
        if (age > snapshotOfflineAfter) ...[
          const SizedBox(height: Insets.s),
          _Banner(
            key: const Key('snapshot_old'),
            severity: Severity.warning,
            icon: Icons.videocam_off_outlined,
            text: l.noNewPhoto(age.inMinutes),
          ),
        ],
        const SizedBox(height: Insets.xs),
        Text(l.liveNeedsFarmNetwork, style: text.bodySmall),
      ],
    );
  }

  List<Widget> _visionWarnings(BuildContext context, Behaviour? b) {
    final stale = b?.status == 'stale' || (_mode == CameraMode.live && _status?.visionStale == true);
    final quality = b?.status == 'bad_quality' || _status?.quality?.ok == false;
    final l = context.l;
    final reason = l.quality(_status?.quality ?? ImageQuality(false, b?.reason));
    return [
      if (stale) ...[
        const SizedBox(height: Insets.s),
        _Banner(
          key: const Key('vision_stale'),
          severity: Severity.warning,
          icon: Icons.hourglass_bottom,
          text: b?.ageS != null ? l.visionStaleAge(b!.ageS!.round()) : l.visionStale,
        ),
      ],
      if (quality) ...[
        const SizedBox(height: Insets.s),
        _Banner(
          key: const Key('vision_quality'),
          severity: Severity.warning,
          icon: Icons.visibility_off,
          text: l.qualityIgnored(reason),
          loud: true,
        ),
      ],
    ];
  }

  Widget? _l3Chip(BuildContext context) {
    final l3 = widget.state?.l3;
    if (l3 == null) return null;
    final active = l3.mode == 'active';
    final l = context.l;
    return Tooltip(
      message: active ? l.l3ActiveTip : l.l3ShadowTip,
      child: StatusChip(
        key: const Key('l3_chip'),
        severity: active ? Severity.info : Severity.neutral,
        icon: active ? Icons.psychology : Icons.visibility_outlined,
        label: active ? l.l3Active : l.l3Shadow,
      ),
    );
  }
}

class _FramedViewer extends StatelessWidget {
  const _FramedViewer({required this.frame, required this.showBoxes, required this.badge, required this.caption});

  final CameraFrame frame;
  final bool showBoxes;
  final Widget badge;
  final String caption;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Insets.s),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Stack(
              children: [
                GestureDetector(
                  onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(
                    builder: (_) => _FullScreenFrame(frame: frame, showBoxes: showBoxes),
                  )),
                  child: Hero(
                    tag: 'camera_frame',
                    child: CameraView(key: const Key('camera_view'), frame: frame, showBoxes: showBoxes),
                  ),
                ),
                PositionedDirectional(start: Insets.s, bottom: Insets.s, child: badge),
                PositionedDirectional(
                  end: Insets.s,
                  bottom: Insets.s,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: Insets.s, vertical: Insets.xs),
                    decoration: BoxDecoration(color: Colors.black54, borderRadius: BorderRadius.circular(Corners.chip)),
                    child: Text(
                      context.l.date('HH:mm:ss', frame.ts),
                      style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontFeatures: tabularFigures),
                    ),
                  ),
                ),
              ],
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(Insets.s, Insets.s, Insets.s, Insets.xs),
              child: Row(children: [
                Expanded(child: Text(caption, style: text.bodyMedium)),
                Icon(Icons.open_in_full, size: 18, color: Theme.of(context).colorScheme.onSurfaceVariant),
              ]),
            ),
          ],
        ),
      ),
    );
  }
}

class _FullScreenFrame extends StatelessWidget {
  const _FullScreenFrame({required this.frame, required this.showBoxes});

  final CameraFrame frame;
  final bool showBoxes;

  @override
  Widget build(BuildContext context) => Scaffold(
        backgroundColor: Colors.black,
        appBar: AppBar(
          backgroundColor: Colors.black,
          foregroundColor: Colors.white,
          title: Text(context.l.tabCamera, style: const TextStyle(color: Colors.white)),
        ),
        body: Center(
          child: InteractiveViewer(
            maxScale: 5,
            child: Hero(tag: 'camera_frame', child: CameraView(frame: frame, showBoxes: showBoxes, borderRadius: 0)),
          ),
        ),
      );
}

class _LiveBadge extends StatefulWidget {
  const _LiveBadge({required this.demo, this.backup = false});

  final bool demo;
  final bool backup;   // served by the backup server: amber, says so

  @override
  State<_LiveBadge> createState() => _LiveBadgeState();
}

class _LiveBadgeState extends State<_LiveBadge> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 900), lowerBound: 0.35);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (context.reduceMotion) {
      _pulse.value = 1;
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
  Widget build(BuildContext context) => Container(
        key: const Key('live_badge'),
        padding: const EdgeInsets.symmetric(horizontal: Insets.s, vertical: Insets.xs),
        decoration: BoxDecoration(
            color: widget.backup ? const Color(0xE6B45309) : const Color(0xCCB91C1C),
            borderRadius: BorderRadius.circular(Corners.chip)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          FadeTransition(
            opacity: _pulse,
            child: const Icon(Icons.circle, size: 10, color: Colors.white),
          ),
          const SizedBox(width: 6),
          Text(
              widget.backup
                  ? context.l.liveBadgeBackup
                  : widget.demo
                      ? context.l.liveBadgeDemo
                      : context.l.liveBadge,
              style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w800, letterSpacing: 0.6)),
        ]),
      );
}

class _OfflineCard extends StatelessWidget {
  const _OfflineCard({super.key, required this.title, required this.message, this.onRetry});

  final String title;
  final String message;
  final Future<void> Function()? onRetry;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    return Container(
        constraints: const BoxConstraints(minHeight: 260),
        decoration: BoxDecoration(
          color: colors.surfaceContainerHighest,
          borderRadius: BorderRadius.circular(Corners.card),
        ),
        padding: const EdgeInsets.all(Insets.xl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.videocam_off_outlined, size: 48, color: colors.onSurfaceVariant),
            const SizedBox(height: Insets.m),
            Text(title, textAlign: TextAlign.center, style: text.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
            const SizedBox(height: Insets.xs),
            Text(message, textAlign: TextAlign.center, style: text.bodyMedium?.copyWith(color: colors.onSurfaceVariant)),
            if (onRetry != null) ...[
              const SizedBox(height: Insets.m),
              OutlinedButton.icon(onPressed: onRetry, icon: const Icon(Icons.refresh), label: Text(context.l.tryAgain)),
            ],
          ],
        ),
    );
  }
}

class _Banner extends StatelessWidget {
  const _Banner({super.key, required this.severity, required this.icon, required this.text, this.loud = false});

  /// Bold capitals: for a state the farmer must see at a glance (the camera cannot see).
  final bool loud;
  final Severity severity;
  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(severity);
    return Semantics(
      liveRegion: true,
      child: Container(
        padding: const EdgeInsets.all(Insets.m),
        decoration: BoxDecoration(color: tone.container, borderRadius: BorderRadius.circular(Corners.control)),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(icon, color: tone.onContainer, size: loud ? 30 : null),
          const SizedBox(width: Insets.m),
          Expanded(
            child: Text(loud ? text.toUpperCase() : text,
                style: loud
                    ? TextStyle(
                        color: tone.onContainer, fontWeight: FontWeight.w900, fontSize: 17, height: 1.25, letterSpacing: 0.3)
                    : TextStyle(color: tone.onContainer, fontWeight: FontWeight.w600)),
          ),
        ]),
      ),
    );
  }
}

class _Hint extends StatelessWidget {
  const _Hint({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Icon(icon, size: 20, color: colors.onSurfaceVariant),
      const SizedBox(width: Insets.s),
      Expanded(
        child: Text(text, style: Theme.of(context).textTheme.bodyMedium?.copyWith(color: colors.onSurfaceVariant)),
      ),
    ]);
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle(this.title, {this.trailing});

  final String title;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Row(children: [
        Expanded(
          child: Text(title, style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
        ),
        ?trailing,
      ]);
}

/// Bird count, activity, huddling, at the walls and panting, each with its trend over 6 h.
class BehaviourPanel extends StatelessWidget {
  const BehaviourPanel({super.key, required this.behaviour, required this.trend});

  final Behaviour? behaviour;
  final List<HistoryPoint> trend;

  @override
  Widget build(BuildContext context) {
    final b = behaviour;
    final ok = b?.ok == true;
    final l = context.l;
    String pct(double? v) => v == null ? '--' : '${(v * 100).round()} %';
    final tiles = [
      _BehaviourTile(
        key: const Key('beh_birds'),
        icon: Icons.egg_outlined,
        label: l.behBirds,
        value: b?.birdCount?.toString() ?? '--',
        caption: l.behBirdsCaption,
        series: [for (final p in trend) p.birds],
      ),
      _BehaviourTile(
        key: const Key('beh_activity'),
        icon: Icons.directions_walk,
        label: l.behActivity,
        value: ok ? pct(b!.activity) : '--',
        caption: l.behActivityCaption,
        series: [for (final p in trend) p.activity],
      ),
      _BehaviourTile(
        key: const Key('beh_huddling'),
        icon: Icons.join_inner,
        label: l.behHuddling,
        value: ok ? pct(b!.huddling) : '--',
        caption: l.behHuddlingCaption,
        series: [for (final p in trend) p.huddling],
      ),
      _BehaviourTile(
        key: const Key('beh_walls'),
        icon: Icons.crop_square,
        label: l.behWalls,
        value: ok ? pct(b!.atWalls) : '--',
        caption: l.behWallsCaption,
        series: [for (final p in trend) p.atWalls],
      ),
      _BehaviourTile(
        key: const Key('beh_panting'),
        icon: Icons.air,
        label: l.behPanting,
        value: ok && b!.panting != null ? pct(b.panting) : l.notMeasured,
        caption: b?.panting == null ? l.pantingNotYet : l.shareOfBirds,
        series: const [],
      ),
    ];
    return LayoutBuilder(builder: (context, box) {
      final cols = box.maxWidth > 560 ? 3 : 2;
      final w = (box.maxWidth - (cols - 1) * Insets.s) / cols;
      return Wrap(
        spacing: Insets.s,
        runSpacing: Insets.s,
        children: [for (final t in tiles) SizedBox(width: w, child: t)],
      );
    });
  }
}

class _BehaviourTile extends StatelessWidget {
  const _BehaviourTile({
    super.key,
    required this.icon,
    required this.label,
    required this.value,
    required this.caption,
    required this.series,
  });

  final IconData icon;
  final String label;
  final String value;
  final String caption;
  final List<double?> series;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final trend = Sparkline.trend(series);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Insets.m),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Icon(icon, size: 18, color: colors.primary),
              const SizedBox(width: Insets.xs),
              Expanded(
                child: Text(label,
                    overflow: TextOverflow.ellipsis, style: text.titleSmall?.copyWith(color: colors.onSurfaceVariant)),
              ),
              if (series.whereType<double>().length > 1)
                Icon(
                  trend > 0 ? Icons.trending_up : trend < 0 ? Icons.trending_down : Icons.trending_flat,
                  size: 18,
                  semanticLabel: trend > 0
                      ? context.l.trendRising
                      : trend < 0
                          ? context.l.trendFalling
                          : context.l.trendSteady,
                  color: colors.onSurfaceVariant,
                ),
            ]),
            const SizedBox(height: Insets.xs),
            AnimatedSwitcher(
              duration: context.reduceMotion ? Duration.zero : const Duration(milliseconds: 250),
              child: Text(value,
                  key: ValueKey(value),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: text.titleLarge?.copyWith(fontWeight: FontWeight.w800, fontFeatures: tabularFigures)),
            ),
            Text(caption, maxLines: 1, overflow: TextOverflow.ellipsis, style: text.bodySmall),
            if (series.whereType<double>().length > 1) ...[
              const SizedBox(height: Insets.xs),
              Sparkline(series, color: colors.primary, height: 24),
            ],
          ],
        ),
      ),
    );
  }
}

class _HealthAlertTile extends StatelessWidget {
  const _HealthAlertTile({required this.event, required this.now, required this.onTap});

  final FarmEvent event;
  final DateTime now;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(event.isActive ? Severity.warning : Severity.neutral);
    final text = Theme.of(context).textTheme;
    final started = event.startedAt;
    final l = context.l;
    return Card(
      key: Key('vision_alert_${event.id}'),
      child: InkWell(
        onTap: () {
          HapticFeedback.selectionClick();
          onTap();
        },
        child: Padding(
          padding: const EdgeInsets.all(Insets.m),
          child: Row(children: [
            CircleAvatar(
              radius: 24,
              backgroundColor: tone.container,
              child: Icon(Icons.center_focus_strong, color: tone.onContainer),
            ),
            const SizedBox(width: Insets.m),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(l.headline(event), style: text.titleMedium?.copyWith(fontWeight: FontWeight.w800)),
                Text(
                  [
                    if (event.trackId != null) l.birdN('${event.trackId}'),
                    if (event.confidence != null) l.percentSure('${(event.confidence! * 100).round()}'),
                    if (started != null) l.ago(started, now),
                    if (event.confirmed) l.statusConfirmed,
                    if (event.rejected) l.statusFalseAlarm,
                  ].join(' · '),
                  style: text.bodyMedium,
                ),
              ]),
            ),
            const Icon(Icons.play_circle_outline),
            const SizedBox(width: Insets.xs),
            const Icon(Icons.chevron_right),
          ]),
        ),
      ),
    );
  }
}
