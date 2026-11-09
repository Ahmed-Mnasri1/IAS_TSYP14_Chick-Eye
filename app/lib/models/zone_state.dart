double? _num(Object? v) => v is num ? v.toDouble() : null;

DateTime? parseTime(Object? v) =>
    v is String ? DateTime.tryParse(v)?.toUtc() : null;

/// farms/{farm}/zones/{z}/state/current: the latest telemetry, mirrored by the bridge.
class ZoneState {
  const ZoneState({
    required this.mode,
    required this.ageDays,
    required this.targetC,
    required this.bandC,
    required this.tAirC,
    required this.rhPct,
    required this.sensorStatus,
    required this.fanPct,
    required this.fanRunning,
    required this.mainsOk,
    required this.activeAlarms,
    required this.edgeSeenAt,
    required this.explanation,
    this.fanRequestPct,
    this.overrides = const [],
    this.errorC,
  });

  final double? fanRequestPct;
  final List<String> overrides;

  /// Felt temperature minus target, from the agent's last decision. Absent until it has decided.
  final double? errorC;

  double? get feltC => errorC == null ? null : targetC + errorC!;

  /// The age-curve band, or a narrow default when the farm did not send one.
  double get bandLow => bandC?[0] ?? targetC - 1;
  double get bandHigh => bandC?[1] ?? targetC + 1;

  final String mode;
  final double ageDays;
  final double targetC;
  final List<double>? bandC;
  final double? tAirC;
  final double? rhPct;
  final String sensorStatus;
  final double fanPct;
  final bool fanRunning;
  final bool mainsOk;
  final List<String> activeAlarms;
  final DateTime? edgeSeenAt;
  final String? explanation;

  factory ZoneState.fromMap(Map<String, dynamic> d) {
    final band = d['band_c'];
    final decision = d['decision'];
    final why = decision is Map ? decision['explanation'] : null;
    return ZoneState(
      mode: d['mode'] as String? ?? '?',
      ageDays: _num(d['age_days']) ?? 0,
      targetC: _num(d['target_c']) ?? 0,
      bandC: band is List
          ? band.map((e) => (e as num).toDouble()).toList()
          : null,
      tAirC: _num(d['t_air_c']),
      rhPct: _num(d['rh_pct']),
      sensorStatus: d['sensor_status'] as String? ?? '?',
      fanPct: _num(d['fan_pct']) ?? 0,
      fanRunning: d['fan_running'] as bool? ?? false,
      mainsOk: d['mains_ok'] as bool? ?? false,
      activeAlarms: List<String>.from(d['active_alarms'] as List? ?? const []),
      edgeSeenAt: parseTime(d['edge_seen_at']),
      explanation: why is String ? why : null,
      fanRequestPct: _num(d['fan_request_pct']),
      overrides: List<String>.from(d['overrides'] as List? ?? const []),
      errorC: decision is Map ? _num(decision['error_c']) : null,
    );
  }
}

/// One delivery of the state document. [fromCache] is true when this phone could not confirm
/// it with the server.
class ZoneSnapshot {
  const ZoneSnapshot(this.state, {required this.fromCache});

  final ZoneState? state;
  final bool fromCache;
}
