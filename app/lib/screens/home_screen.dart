import 'dart:async';

import 'package:flutter/material.dart';

import '../models/farm_event.dart';
import '../models/zone_state.dart';
import '../services/farm_repository.dart';
import '../services/link_status.dart';
import '../widgets/offline_banner.dart';
import 'alerts_screen.dart';
import 'control_screen.dart';
import 'history_screen.dart';
import 'live_screen.dart';

/// Three missed state updates (the bridge writes about once a minute).
const offlineAfter = Duration(seconds: 180);

/// An older undelivered alert was raised before this phone was in use: reporting it would
/// record a meaningless latency.
const _deliveryWindow = Duration(hours: 24);

class HomeScreen extends StatefulWidget {
  const HomeScreen({
    super.key,
    required this.repo,
    required this.onSignOut,
    this.clock = DateTime.now,
  });

  final FarmRepository repo;
  final VoidCallback onSignOut;
  final DateTime Function() clock;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int _tab = 0;
  ZoneSnapshot? _zone;
  List<FarmEvent> _events = const [];
  String? _role;
  final Set<String> _reported = {};
  final List<StreamSubscription<Object?>> _subs = [];
  late final Timer _ticker;

  bool get _isFarmer => _role == 'farmer';

  LinkStatus get _link => LinkStatus.evaluate(
      snapshot: _zone, now: widget.clock().toUtc(), offlineAfter: offlineAfter);

  @override
  void initState() {
    super.initState();
    final r = widget.repo;
    _subs
      ..add(r.watchZone().listen((z) => _update(() => _zone = z)))
      ..add(r.watchEvents().listen((e) => _update(() => _events = e)))
      ..add(r.watchRole().listen((v) => _update(() => _role = v)));
    // The farm going silent produces no new data, so the banner needs its own clock.
    _ticker = Timer.periodic(const Duration(seconds: 5), (_) => _update(() {}));
  }

  void _update(VoidCallback change) {
    if (!mounted) return;
    setState(change);
    _reportDeliveries();
  }

  /// Tells the edge this phone received the alert: the event's delivered_at, source of the
  /// alert -> phone KPI. Only the farmer's phone counts.
  void _reportDeliveries() {
    if (!_isFarmer || !_link.commandsAllowed) return;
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

  @override
  void dispose() {
    _ticker.cancel();
    for (final s in _subs) {
      s.cancel();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final link = _link;
    final waiting = _events.where((e) => e.needsAck).length;
    final pages = [
      LiveScreen(state: _zone?.state),
      AlertsScreen(
          events: _events,
          repo: widget.repo,
          isFarmer: _isFarmer,
          enabled: link.commandsAllowed),
      ControlScreen(
          state: _zone?.state,
          repo: widget.repo,
          isFarmer: _isFarmer,
          enabled: link.commandsAllowed),
      // built only when opened: each load costs one read per point
      if (_tab == 3) HistoryScreen(repo: widget.repo) else const SizedBox.shrink(),
    ];
    return Scaffold(
      appBar: AppBar(
        title: const Text('Smart Poultry Guardian'),
        actions: [
          IconButton(
            tooltip: 'Sign out',
            icon: const Icon(Icons.logout),
            onPressed: widget.onSignOut,
          ),
        ],
      ),
      body: Column(
        children: [
          OfflineBanner(link: link),
          Expanded(child: IndexedStack(index: _tab, children: pages)),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (i) => setState(() => _tab = i),
        destinations: [
          const NavigationDestination(
              icon: Icon(Icons.thermostat), label: 'Live'),
          NavigationDestination(
            icon: Badge(
              key: waiting > 0 ? const Key('alerts_badge') : null,
              isLabelVisible: waiting > 0,
              label: Text('$waiting'),
              child: const Icon(Icons.notifications),
            ),
            label: 'Alerts',
          ),
          const NavigationDestination(icon: Icon(Icons.tune), label: 'Control'),
          const NavigationDestination(
              icon: Icon(Icons.show_chart), label: 'History'),
        ],
      ),
    );
  }
}
