import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/l10n.dart';
import '../models/camera.dart';
import '../models/farm_event.dart';
import '../models/weather.dart';
import '../models/zone_state.dart';
import '../services/camera_client.dart';
import '../services/farm_data.dart';
import '../services/link_status.dart';
import '../services/speaker.dart';
import '../theme/app_theme.dart';
import '../widgets/offline_banner.dart';
import 'alerts_screen.dart';
import 'assistant_screen.dart';
import 'camera_screen.dart';
import 'control_screen.dart';
import 'event_detail_screen.dart';
import 'farm_screen.dart';
import 'history_screen.dart';
import 'live_screen.dart';

/// Three missed state updates (the bridge writes about once a minute).
const offlineAfter = Duration(seconds: 180);

/// An older undelivered alert was raised before this phone was in use: reporting it would
/// record a meaningless latency.
const _deliveryWindow = Duration(hours: 24);

/// How many readings the Live tab keeps in memory for its trend lines.
const _recentMax = 60;

enum HomeTab { live, camera, alerts, history, control, assistant }

class HomeScreen extends StatefulWidget {
  const HomeScreen({
    super.key,
    required this.repo,
    required this.onSignOut,
    this.clock = DateTime.now,
    this.themeMode = ThemeMode.system,
    this.onThemeMode,
    this.onDemo,
    this.cameraClient,
    this.initialTab = HomeTab.live,
    this.language = 'en',
    this.onLanguage,
    this.speaker,
  });

  final FarmData repo;
  final VoidCallback? onSignOut;
  final DateTime Function() clock;
  final ThemeMode themeMode;
  final ValueChanged<ThemeMode>? onThemeMode;

  /// Starts the demo (on the real farm) or leaves it (in the demo).
  final VoidCallback? onDemo;
  final CameraClient Function(EdgeLan lan)? cameraClient;
  final HomeTab initialTab;

  /// en or ar; the menu switches it.
  final String language;
  final ValueChanged<String>? onLanguage;

  /// The Assistant's read-aloud (the phone's voice when null).
  final Speaker? speaker;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  late int _tab = widget.initialTab.index;
  final Set<int> _opened = {};
  ZoneSnapshot? _zone;
  List<FarmEvent> _events = const [];
  bool _eventsLoaded = false;
  String? _role;
  WeatherInfo? _weather;
  final Set<String> _reported = {};
  final List<StreamSubscription<Object?>> _subs = [];
  final StreamController<List<FarmEvent>> _eventFeed = StreamController.broadcast();
  final List<LiveSample> _recent = [];
  late final Timer _ticker;

  bool get _isFarmer => _role == 'farmer';

  LinkStatus get _link => LinkStatus.evaluate(
        snapshot: _zone,
        now: widget.clock().toUtc(),
        offlineAfter: offlineAfter,
      );

  @override
  void initState() {
    super.initState();
    _opened.add(_tab);
    final r = widget.repo;
    _subs
      ..add(r.watchZone().listen((z) => _update(() {
            _zone = z;
            _remember(z.state);
          })))
      ..add(
        r.watchEvents().listen(
              (e) => _update(() {
                _events = e;
                _eventsLoaded = true;
                _eventFeed.add(e);
              }),
            ),
      )
      ..add(r.watchRole().listen((v) => _update(() => _role = v)))
      ..add(r.watchWeather().listen((w) => _update(() => _weather = w)));
    // The farm going silent produces no new data, so the banner needs its own clock.
    _ticker = Timer.periodic(const Duration(seconds: 5), (_) => _update(() {}));
  }

  void _remember(ZoneState? s) {
    if (s == null) return;
    final at = s.decidedAt ?? s.edgeSeenAt ?? widget.clock().toUtc();
    if (_recent.isNotEmpty && !at.isAfter(_recent.last.at)) return;
    _recent.add((at: at, air: s.tAirC, rh: s.rhPct, fan: s.fanPct));
    if (_recent.length > _recentMax) _recent.removeAt(0);
  }

  void _update(VoidCallback change) {
    if (!mounted) return;
    setState(change);
    _reportDeliveries();
  }

  /// Tells the edge this phone received the alert: the event's delivered_at, source of the
  /// alert -> phone KPI. Only the farmer's phone counts.
  void _reportDeliveries() {
    if (!_isFarmer || !_link.commandsAllowed || widget.repo.isDemo) return;
    final now = widget.clock().toUtc();
    for (final e in _events) {
      final alerted = e.alertedAt;
      if (alerted == null || e.deliveredAt != null) continue;
      if (now.difference(alerted) > _deliveryWindow) continue;
      if (!_reported.add(e.id)) continue;
      widget.repo.sendFeedback(e.id, 'delivered').catchError((Object _) {
        _reported.remove(e.id); // retried on the next update
        return '';
      });
    }
  }

  /// The data is live anyway: a pull asks the server, so that it also proves the connection.
  Future<void> _refresh(Future<void> Function() fetch) async {
    try {
      await fetch();
    } on Exception {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(context.l.refreshFailed)),
        );
      }
    }
  }

  Future<void> _refreshZone() => _refresh(() async {
        final z = await widget.repo.fetchZone();
        _update(() => _zone = z);
      });

  Future<void> _refreshEvents() => _refresh(() async {
        final e = await widget.repo.fetchEvents();
        _update(() {
          _events = e;
          _eventsLoaded = true;
        });
      });

  void _go(HomeTab t) {
    HapticFeedback.selectionClick();
    setState(() {
      _tab = t.index;
      _opened.add(_tab);
    });
  }

  void _openEvent(FarmEvent e) {
    Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => EventDetailScreen(
        eventId: e.id,
        initial: e,
        events: _eventFeed.stream,
        repo: widget.repo,
        isFarmer: _isFarmer,
        enabled: _link.commandsAllowed,
        clientFor: widget.cameraClient,
        clock: widget.clock,
      ),
    ));
  }

  void _openFarm() {
    Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => Scaffold(
        appBar: AppBar(title: Text(context.l.farmStatus)),
        body: FarmScreen(
          farmId: widget.repo.farmId,
          zone: widget.repo.zone,
          state: _zone?.state,
          link: _link,
          loading: _zone == null,
          now: widget.clock().toUtc(),
          demo: widget.repo.isDemo,
        ),
      ),
    ));
  }

  @override
  void dispose() {
    _ticker.cancel();
    for (final s in _subs) {
      s.cancel();
    }
    _eventFeed.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final link = _link;
    final now = widget.clock().toUtc();
    final active = _events.where((e) => e.isActive).length;
    final vision = _events.where((e) => e.isVision && e.isActive).length;
    final pages = <Widget>[
      LiveScreen(
        state: _zone?.state,
        loading: _zone == null,
        onRefresh: _refreshZone,
        recent: List.of(_recent),
        onOpenAlerts: () => _go(HomeTab.alerts),
        onOpenCamera: () => _go(HomeTab.camera),
        weather: _weather,
        now: now,
      ),
      // built only once opened: the camera streams, and its trend costs reads
      if (_opened.contains(HomeTab.camera.index))
        CameraScreen(
          repo: widget.repo,
          state: _zone?.state,
          events: _events,
          now: now,
          onOpenEvent: _openEvent,
          clientFor: widget.cameraClient,
        )
      else
        const SizedBox.shrink(),
      AlertsScreen(
        events: _events,
        loading: !_eventsLoaded,
        repo: widget.repo,
        isFarmer: _isFarmer,
        enabled: link.commandsAllowed,
        now: now,
        onRefresh: _refreshEvents,
        onOpen: _openEvent,
      ),
      // built only when opened: each load costs one read per point
      if (_tab == HomeTab.history.index)
        HistoryScreen(repo: widget.repo, clock: widget.clock, currentBand: _zone?.state?.bandC)
      else
        const SizedBox.shrink(),
      ControlScreen(
        state: _zone?.state,
        repo: widget.repo,
        isFarmer: _isFarmer,
        enabled: link.commandsAllowed,
      ),
      // read only: it gets the data, not the repository, so it cannot send a command
      if (_opened.contains(HomeTab.assistant.index))
        AssistantScreen(
          state: _zone?.state,
          link: link,
          events: _events,
          weather: _weather,
          now: now,
          speaker: widget.speaker,
        )
      else
        const SizedBox.shrink(),
    ];
    final demo = widget.repo.isDemo;
    final l = context.l;
    return Scaffold(
      appBar: AppBar(
        title: Row(children: [
          const Icon(Icons.egg_alt_outlined),
          const SizedBox(width: Insets.s),
          Flexible(
            child: Text(demo ? l.appTitleDemo : l.appTitle, overflow: TextOverflow.ellipsis),
          ),
        ]),
        actions: [
          IconButton(
            key: const Key('open_farm'),
            tooltip: l.farmStatus,
            icon: Badge(
              isLabelVisible: link.kind == LinkKind.farmOffline || link.kind == LinkKind.phoneOffline,
              smallSize: 10,
              child: const Icon(Icons.agriculture_outlined),
            ),
            onPressed: _openFarm,
          ),
          PopupMenuButton<String>(
            key: const Key('menu'),
            tooltip: l.more,
            onSelected: (v) {
              switch (v) {
                case 'light':
                  widget.onThemeMode?.call(ThemeMode.light);
                case 'dark':
                  widget.onThemeMode?.call(ThemeMode.dark);
                case 'system':
                  widget.onThemeMode?.call(ThemeMode.system);
                case 'ar' || 'en':
                  widget.onLanguage?.call(v);
                case 'demo':
                  widget.onDemo?.call();
                case 'signout':
                  widget.onSignOut?.call();
              }
            },
            itemBuilder: (_) => [
              // each language under its own name, so that a farmer finds theirs
              if (widget.onLanguage != null) ...[
                for (final (v, label) in [('ar', 'العربية'), ('en', 'English')])
                  CheckedPopupMenuItem(
                    key: Key('menu_lang_$v'),
                    value: v,
                    checked: widget.language == v,
                    child: Row(children: [
                      const Icon(Icons.translate, size: 20),
                      const SizedBox(width: Insets.s),
                      Flexible(child: Text(label)),
                    ]),
                  ),
                const PopupMenuDivider(),
              ],
              for (final (v, label, icon, mode) in [
                ('system', l.themeSystem, Icons.brightness_auto, ThemeMode.system),
                ('light', l.themeLight, Icons.light_mode_outlined, ThemeMode.light),
                ('dark', l.themeDark, Icons.dark_mode_outlined, ThemeMode.dark),
              ])
                CheckedPopupMenuItem(value: v, checked: widget.themeMode == mode, child: Row(children: [
                  Icon(icon, size: 20),
                  const SizedBox(width: Insets.s),
                  Flexible(child: Text(label)),
                ])),
              const PopupMenuDivider(),
              if (widget.onDemo != null)
                PopupMenuItem(
                  key: const Key('menu_demo'),
                  value: 'demo',
                  child: Row(children: [
                    Icon(demo ? Icons.stop_circle_outlined : Icons.play_circle_outline, size: 20),
                    const SizedBox(width: Insets.s),
                    Flexible(child: Text(demo ? l.demoLeave : l.demoStart)),
                  ]),
                ),
              if (widget.onSignOut != null) PopupMenuItem(
                value: 'signout',
                child: Row(children: [
                  const Icon(Icons.logout, size: 20),
                  const SizedBox(width: Insets.s),
                  Flexible(child: Text(demo ? l.backToSignIn : l.signOut)),
                ]),
              ),
            ],
          ),
        ],
      ),
      body: Column(
        children: [
          if (demo) _DemoBanner(onLeave: widget.onDemo),
          OfflineBanner(link: link),
          Expanded(
            child: IndexedStack(
              index: _tab,
              children: [
                // hidden tabs stop animating, which saves the battery
                for (final (i, page) in pages.indexed) TickerMode(enabled: i == _tab, child: page),
              ],
            ),
          ),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (i) => _go(HomeTab.values[i]),
        destinations: [
          NavigationDestination(
            icon: const Icon(Icons.speed_outlined),
            selectedIcon: const Icon(Icons.speed),
            label: l.tabLive,
          ),
          NavigationDestination(
            icon: Badge(
              isLabelVisible: vision > 0,
              label: Text('$vision'),
              child: const Icon(Icons.videocam_outlined),
            ),
            selectedIcon: const Icon(Icons.videocam),
            label: l.tabCamera,
          ),
          NavigationDestination(
            icon: Badge(
              key: active > 0 ? const Key('alerts_badge') : null,
              isLabelVisible: active > 0,
              backgroundColor: context.status.tone(Severity.critical).color,
              textColor: context.status.tone(Severity.critical).container,
              label: Text('$active'),
              child: const Icon(Icons.notifications_outlined),
            ),
            selectedIcon: const Icon(Icons.notifications),
            label: l.tabAlerts,
          ),
          NavigationDestination(
            icon: const Icon(Icons.show_chart),
            label: l.tabHistory,
          ),
          NavigationDestination(
            icon: const Icon(Icons.tune_outlined),
            selectedIcon: const Icon(Icons.tune),
            label: l.tabControl,
          ),
          NavigationDestination(
            key: const Key('tab_assistant'),
            icon: const Icon(Icons.support_agent_outlined),
            selectedIcon: const Icon(Icons.support_agent),
            label: l.tabAssistant,
          ),
        ],
      ),
    );
  }
}

class _DemoBanner extends StatelessWidget {
  const _DemoBanner({this.onLeave});

  final VoidCallback? onLeave;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(Severity.info);
    return Container(
      key: const Key('demo_banner'),
      width: double.infinity,
      color: tone.container,
      padding: const EdgeInsetsDirectional.fromSTEB(Insets.l, Insets.xs, Insets.xs, Insets.xs),
      child: Row(children: [
        Icon(Icons.science_outlined, color: tone.onContainer, size: 20),
        const SizedBox(width: Insets.s),
        Expanded(
          child: Text(context.l.demoBanner,
              style: TextStyle(color: tone.onContainer, fontWeight: FontWeight.w600)),
        ),
        if (onLeave != null)
          TextButton(onPressed: onLeave, child: Text(context.l.leave, style: TextStyle(color: tone.onContainer))),
      ]),
    );
  }
}
