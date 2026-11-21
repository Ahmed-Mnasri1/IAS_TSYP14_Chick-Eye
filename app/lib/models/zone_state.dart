import 'decision_why.dart';

double? _num(Object? v) => v is num ? v.toDouble() : null;

DateTime? parseTime(Object? v) =>
    v is String ? DateTime.tryParse(v)?.toUtc() : null;

/// What the vision says about the flock, as the edge computed it (decision.inputs.behaviour).
/// [status] is ok, stale, bad_quality, no_data or count_mismatch; the indices are null unless ok.
class Behaviour {
  const Behaviour({
    required this.status,
    this.birdCount,
    this.activity,
    this.huddling,
    this.atWalls,
    this.panting,
    this.ageS,
    this.reason,
  });

  final String status;
  final int? birdCount;
  final double? activity;
  final double? huddling;
  final double? atWalls;
  final double? panting;
  final double? ageS;
  final String? reason;

  bool get ok => status == 'ok';

  static Behaviour? from(Object? v) => v is Map
      ? Behaviour(
          status: v['status'] as String? ?? 'no_data',
          birdCount: v['bird_count'] is int ? v['bird_count'] as int : null,
          activity: _num(v['activity_index']),
          huddling: _num(v['huddling_index']),
          atWalls: _num(v['at_walls_ratio']),
          panting: _num(v['panting_score']),
          ageS: _num(v['age_s']),
          reason: v['reason'] as String?,
        )
      : null;
}

/// The behaviour layer (L3): shadow = logged only, active = may move the fan one stage.
class L3Status {
  const L3Status({required this.mode, this.applied = false, this.correction = 0});

  final String mode;
  final bool applied;
  final int correction;

  static L3Status? from(Object? v) => v is Map && v['mode'] is String
      ? L3Status(
          mode: v['mode'] as String,
          applied: v['applied'] == true,
          correction: v['correction'] is int ? v['correction'] as int : 0,
        )
      : null;
}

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
    this.batteryV,
    this.fanRpm,
    this.behaviour,
    this.l3,
    this.level,
    this.decidedAt,
    this.sensors = const [],
    this.why,
  });

  /// The figures behind the last decision, for the "Why?" sentence.
  final DecisionWhy? why;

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

  /// Null when the controller has no mains sense (the battery-only pilot).
  final bool? mainsOk;

  /// The 12 V pack, when the controller measures it.
  final double? batteryV;
  final double? fanRpm;
  final List<String> activeAlarms;
  final DateTime? edgeSeenAt;
  final String? explanation;
  final Behaviour? behaviour;
  final L3Status? l3;

  /// L1-rules, L2-predictive...
  final String? level;
  final DateTime? decidedAt;

  /// Each probe: id, valid, fault.
  final List<({String id, bool valid, String? fault})> sensors;

  factory ZoneState.fromMap(Map<String, dynamic> d) {
    final band = d['band_c'];
    final decision = d['decision'];
    final dec = decision is Map ? decision : const {};
    final why = dec['explanation'];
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
      mainsOk: d['mains_ok'] as bool?,
      batteryV: _num(d['battery_v']),
      fanRpm: _num(d['fan_rpm']),
      activeAlarms: List<String>.from(d['active_alarms'] as List? ?? const []),
      edgeSeenAt: parseTime(d['edge_seen_at']),
      explanation: why is String ? why : null,
      fanRequestPct: _num(d['fan_request_pct']),
      overrides: List<String>.from(d['overrides'] as List? ?? const []),
      errorC: _num(dec['error_c']),
      behaviour: Behaviour.from(dec['behaviour']),
      l3: L3Status.from(dec['l3']),
      level: dec['level'] as String?,
      decidedAt: parseTime(dec['ts']),
      why: DecisionWhy.from(dec['why']),
      sensors: [
        if (d['sensors'] is List)
          for (final s in d['sensors'] as List)
            if (s is Map && s['id'] is String)
              (id: s['id'] as String, valid: s['valid'] == true, fault: s['fault'] as String?),
      ],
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
