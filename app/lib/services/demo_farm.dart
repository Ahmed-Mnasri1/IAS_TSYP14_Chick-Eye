import 'dart:async';
import 'dart:math' as math;
import 'dart:ui' show Offset, Size;

import '../models/camera.dart';
import '../models/command_status.dart';
import '../models/decision_why.dart';
import '../models/farm_event.dart';
import '../models/history_point.dart';
import '../models/weather.dart';
import '../models/zone_state.dart';
import 'farm_data.dart';

/// The pilot pen drawn by the app (demo): 5 chicks that move, huddle when cold, spread when hot,
/// and one that stays still for the health alert. Same behaviour as the edge's SyntheticPen.
class DemoPen {
  DemoPen({int birds = 5, int seed = 7}) : _rng = math.Random(seed) {
    for (var i = 0; i < birds; i++) {
      _pos.add(Offset(140 + _rng.nextDouble() * 360, 120 + _rng.nextDouble() * 260));
      _vel.add(Offset.zero);
    }
  }

  static const size = Size(640, 480);
  final math.Random _rng;
  final List<Offset> _pos = [];
  final List<Offset> _vel = [];

  /// normal, huddle, spread or odd_one
  String mood = 'normal';

  double _gauss() {
    final u = 1 - _rng.nextDouble(), v = _rng.nextDouble();
    return math.sqrt(-2 * math.log(u)) * math.cos(2 * math.pi * v);
  }

  /// Mean speed (px/s), the demo's activity.
  double get speed => _vel.fold(0.0, (a, v) => a + v.distance) / _vel.length;

  void step(double dt) {
    const c = Offset(320, 264);
    for (var i = 0; i < _pos.length; i++) {
      if (mood == 'odd_one' && i == 2) {
        _vel[i] = Offset.zero;
        continue;
      }
      var a = Offset(_gauss() * 60, _gauss() * 60);
      if (mood == 'huddle') a += (c - _pos[i]) * 0.9;
      if (mood == 'spread') a += (_pos[i] - c) * 0.5;
      var v = _vel[i] * 0.85 + a * dt;
      v = Offset(v.dx.clamp(-90.0, 90.0), v.dy.clamp(-90.0, 90.0));
      _vel[i] = v;
      final p = _pos[i] + v * dt;
      _pos[i] = Offset(p.dx.clamp(70.0, 570.0), p.dy.clamp(70.0, 420.0));
    }
  }

  CameraFrame frame(DateTime ts) => CameraFrame(
        ts: ts,
        size: size,
        scene: PenScene(List.of(_pos), still: mood == 'odd_one' ? 3 : null),
        boxesFrom: 'source',
        detections: [
          for (var i = 0; i < _pos.length; i++)
            Detection([_pos[i].dx - 28, _pos[i].dy - 24, 56, 48], trackId: i + 1, confidence: 0.9),
        ],
      );
}

/// A realistic day on the pilot pen, compressed: 1 s of real time is [speed] s of farm time
/// (2 min by default, so 24 h last 12 min). The jury sees it start at 12:30, the fan fail at 13:00
/// (alert, push, SMS if nobody acknowledges), the farmer acknowledge it, the fan come back at 13:30
/// and the pen recover, then a camera health alert at 15:10. Nothing is read from or written to
/// the real farm: every value is computed here.
class DemoFarm implements FarmData {
  DemoFarm({DateTime Function()? realNow, this.speed = 120, Duration? startAt})
      : _realNow = realNow ?? DateTime.now {
    final r = _realNow();
    _realStart = r;
    final day = DateTime(r.year, r.month, r.day);
    _dayStart = day;
    _simStart = day.add(startAt ?? const Duration(hours: 12, minutes: 30));
  }

  final DateTime Function() _realNow;
  final double speed;
  late final DateTime _realStart;
  late final DateTime _simStart;
  late final DateTime _dayStart;

  final DemoPen _pen = DemoPen();
  final Map<String, ({DateTime at, String status, String? reason, num? fan})> _commands = {};
  final Map<String, DateTime> _userAck = {};
  final Map<String, (String, DateTime)> _verdict = {};
  double? _manualPct;
  int _nextId = 0;

  @override
  String get farmId => 'demo-pen';
  @override
  int get zone => 1;
  @override
  bool get isDemo => true;

  /// Farm time now, looping over 24 h.
  DateTime get now {
    final elapsed = _realNow().difference(_realStart);
    var sim = _simStart.add(Duration(milliseconds: (elapsed.inMilliseconds * speed).round()));
    while (!sim.isBefore(_dayStart.add(const Duration(days: 1)))) {
      sim = sim.subtract(const Duration(days: 1));
    }
    return sim;
  }

  /// Farm time as the app's clock: "2 min ago", "updated at", the offline banner all follow it.
  DateTime clock() => now.toUtc();

  DateTime _at(int h, int m, [int s = 0]) => _dayStart.add(Duration(hours: h, minutes: m, seconds: s));

  DateTime get _fail => _at(13, 0);
  DateTime get _repair => _at(13, 30);
  DateTime get _oddChick => _at(15, 10);

  // ---------------------------------------------------------------- the pen's physics (closed form)
  double _hour(DateTime t) => t.hour + t.minute / 60 + t.second / 3600;

  double _outside(DateTime t) => 21 + 7 * math.sin(2 * math.pi * (_hour(t) - 9) / 24);

  double _failureRise(DateTime t) {
    double rise(Duration d) => 3.4 * (1 - math.exp(-d.inSeconds / 720));
    if (t.isBefore(_fail)) return 0;
    if (t.isBefore(_repair)) return rise(t.difference(_fail));
    return rise(_repair.difference(_fail)) * math.exp(-t.difference(_repair).inSeconds / 540);
  }

  double air(DateTime t) =>
      27.2 + 0.3 * (_outside(t) - 21) + 0.15 * math.sin(_hour(t) * 5.3) + _failureRise(t);

  double rh(DateTime t) => 63 - (air(t) - 27) * 2.6 + 1.5 * math.sin(_hour(t) * 2.1);

  bool fanBroken(DateTime t) => !t.isBefore(_fail) && t.isBefore(_repair);

  static const _stages = [20.0, 30.0, 45.0, 60.0, 80.0, 100.0];

  int _stage(DateTime t) {
    final e = air(t) - 27.0;
    return e < 0.5 ? 0 : e < 1.0 ? 1 : e < 1.6 ? 2 : e < 2.3 ? 3 : e < 3.0 ? 4 : 5;
  }

  double fanRequest(DateTime t) => _manualPct ?? _stages[_stage(t)];

  /// Step-up points of the demo's stages, as felt temperature (target 27.0 °C).
  static const _stepUp = [27.5, 28.0, 28.6, 29.3, 30.0];

  double _felt(DateTime t) => air(t) + (rh(t) - 60) * 0.02;

  /// The figures behind the demo's decision at [t], like the edge's decision.why.
  DecisionWhy whyAt(DateTime t) {
    final stage = _stage(t), felt = _felt(t), manual = _manualPct != null;
    final rule = stage == 0
        ? (felt < 26 ? 'COLD_MIN_VENT' : 'IN_BAND_HOLD')
        : 'FELT_T_ABOVE_THRESHOLD';
    return DecisionWhy(
      rule: rule,
      fanPct: _stages[stage],
      stage: stage,
      prevStage: stage == 0 ? 0 : stage - 1,
      tAirC: double.parse(air(t).toStringAsFixed(1)),
      feltC: double.parse(felt.toStringAsFixed(1)),
      rhPct: rh(t).roundToDouble(),
      rhMaxPct: 70,
      bandLow: 26,
      bandHigh: 28.5,
      ageDays: (8 + _hour(t) / 24).floorToDouble(),
      thresholdC: stage == 0 ? null : _stepUp[stage - 1],
      dwellS: 300,
      manual: manual,
    );
  }

  String _mood(DateTime t) {
    final h = _hour(t);
    if (!t.isBefore(_oddChick) && t.isBefore(_oddChick.add(const Duration(minutes: 40)))) return 'odd_one';
    if (air(t) > 28.6) return 'spread';
    if (h < 6.5 || h > 22) return 'huddle';
    return 'normal';
  }

  ZoneState _state(DateTime t) {
    final a = air(t), r = rh(t);
    final req = fanRequest(t);
    final broken = fanBroken(t);
    final err = a - 27 + (r - 60) * 0.02;
    final overrides = <String>[if (req <= 20 && _manualPct == null) 'CLAMP_MIN_VENT'];
    final alarms = <String>[
      if (broken && t.difference(_fail).inSeconds >= 20) 'fan_stopped',
      if (_active('heat_stress', t)) 'heat_stress',
    ];
    final stage = _stage(t);
    final why = broken
        ? 'The fan does not turn although it is asked for ${req.round()} %. The pen warms up: '
            'air ${a.toStringAsFixed(1)} °C for a target of 27.0 °C. Check the fan; the alert stays until it turns again.'
        : _manualPct != null
            ? 'Manual control: the farmer set ${_manualPct!.round()} %. The safety limits still apply.'
            : stage == 0
                ? 'Felt temperature ${(27 + err).toStringAsFixed(1)} °C is in the band 26.0 to 28.5 °C. '
                    'The fan stays at minimum ventilation (20 %): the chicks always need fresh air.'
                : 'Felt temperature ${(27 + err).toStringAsFixed(1)} °C, ${err.toStringAsFixed(1)} °C above the target. '
                    'Stage $stage: fan at ${req.round()} % to bring it back into the band.';
    final mood = _mood(t);
    final huddling = mood == 'huddle' ? 0.72 : mood == 'spread' ? 0.12 : 0.31;
    final walls = mood == 'spread' ? 0.64 : mood == 'huddle' ? 0.08 : 0.27;
    return ZoneState(
      mode: _manualPct != null ? 'MANUAL' : 'AUTO',
      ageDays: 8 + _hour(t) / 24,
      targetC: 27,
      bandC: const [26, 28.5],
      tAirC: double.parse(a.toStringAsFixed(2)),
      rhPct: double.parse(r.toStringAsFixed(1)),
      sensorStatus: 'ok',
      fanPct: req,
      fanRequestPct: req,
      fanRunning: !broken,
      fanRpm: broken ? 0 : req * 30,
      mainsOk: null,
      batteryV: 12.5 - 0.05 * ((_hour(t) + 17) % 24),
      activeAlarms: alarms,
      edgeSeenAt: t.toUtc(),
      explanation: why,
      overrides: overrides,
      errorC: err,
      level: 'L1-rules',
      decidedAt: t.toUtc(),
      behaviour: Behaviour(
        status: 'ok',
        birdCount: 5,
        activity: mood == 'huddle' ? 0.2 : mood == 'odd_one' ? 0.38 : mood == 'spread' ? 0.55 : 0.46,
        huddling: huddling,
        atWalls: walls,
        ageS: 4,
      ),
      l3: const L3Status(mode: 'shadow'),
      sensors: const [(id: 's1', valid: true, fault: null), (id: 's2', valid: true, fault: null)],
      why: whyAt(t),
    );
  }

  // ---------------------------------------------------------------- events
  bool _active(String type, DateTime t) => switch (type) {
        'heat_stress' => !t.isBefore(_at(13, 12)) && t.isBefore(_at(13, 45)),
        _ => false,
      };

  String _iso(DateTime t) => t.toUtc().toIso8601String();

  List<FarmEvent> _events(DateTime t) {
    final out = <FarmEvent>[];
    // last night: the farm's heating dipped, the chicks huddled; acknowledged and confirmed
    out.add(FarmEvent.fromMap('demo-cold', {
      'type': 'cold_stress', 'priority': 'high', 'state': 'CLOSED', 'source': 'agent',
      'onset_at': _iso(_at(4, 6)), 'detected_at': _iso(_at(4, 10)), 'alerted_at': _iso(_at(4, 10, 2)),
      'delivered_at': _iso(_at(4, 10, 3)), 'acked_at': _iso(_at(4, 14)), 'acked_by': 'farmer',
      'cleared_at': _iso(_at(4, 41)),
      'diagnosis': {'text': 'Air 24.6 °C for a target of 27.0 °C, chicks huddling. Heating is outside this system: check the farm heater.'},
      'actions': [{'ts': _iso(_at(4, 10)), 'action': 'fan held at minimum ventilation', 'reason': 'cold lockout'}],
      'outcome': {'status': 'recovered', 'recovered_at': _iso(_at(4, 41))},
      'verdict': {'value': 'confirmed', 'by': 'farmer', 'at': _iso(_at(4, 50))},
    }));
    if (!t.isBefore(_at(13, 0, 20))) {
      final detected = _at(13, 0, 20);
      final autoAck = _at(13, 12);
      final ack = _userAck['demo-fan'] ?? (t.isAfter(autoAck) ? autoAck : null);
      final repaired = !t.isBefore(_repair.add(const Duration(seconds: 20)));
      final sms = (ack == null || ack.isAfter(_at(13, 2, 25))) && !t.isBefore(_at(13, 2, 25));
      out.add(FarmEvent.fromMap('demo-fan', {
        'type': 'fan_stopped', 'priority': 'critical', 'source': 'controller',
        'state': repaired ? (ack == null ? 'RTN_UNACK' : 'CLOSED') : (ack == null ? 'ACTIVE_UNACK' : 'ACTIVE_ACK'),
        'onset_at': _iso(_fail), 'detected_at': _iso(detected), 'alerted_at': _iso(_at(13, 0, 25)),
        'delivered_at': _iso(_at(13, 0, 26)), 'acked_at': ack == null ? null : _iso(ack),
        'acked_by': ack == null ? null : (_userAck.containsKey('demo-fan') ? 'you' : 'farmer (demo)'),
        'cleared_at': repaired ? _iso(_repair.add(const Duration(seconds: 20))) : null,
        'diagnosis': {'text': 'The fan is asked for ${fanRequest(t).round()} % but the tachometer reads 0 rpm. '
            'The pen warms up without ventilation. Check the fan and its 12 V wire.'},
        'actions': [
          if (sms) {'ts': _iso(_at(13, 2, 25)), 'action': 'SMS sent to 3 numbers', 'reason': 'not acknowledged within 2 min'},
          if (repaired) {'ts': _iso(_repair), 'action': 'fan turning again', 'reason': 'tachometer back to normal speed'},
        ],
        'outcome': repaired && !t.isBefore(_at(13, 52))
            ? {'status': 'recovered', 'recovered_at': _iso(_at(13, 52))}
            : {'status': 'pending'},
        'verdict': {'value': 'none'},
      }));
    }
    if (!t.isBefore(_at(13, 12))) {
      final cleared = !t.isBefore(_at(13, 45));
      out.add(FarmEvent.fromMap('demo-heat', {
        'type': 'heat_stress', 'priority': 'high', 'source': 'agent',
        'state': cleared ? 'CLOSED' : 'ACTIVE_ACK',
        'onset_at': _iso(_at(13, 8)), 'detected_at': _iso(_at(13, 12)), 'alerted_at': _iso(_at(13, 12, 3)),
        'delivered_at': _iso(_at(13, 12, 4)), 'acked_at': _iso(_at(13, 13)), 'acked_by': 'farmer (demo)',
        'cleared_at': cleared ? _iso(_at(13, 45)) : null,
        'diagnosis': {'text': 'Felt temperature 29.8 °C, 2.8 °C above the target, because the fan is stopped.'},
        'actions': [{'ts': _iso(_at(13, 12)), 'action': 'fan stage 4 requested (80 %)', 'reason': 'felt temperature above the band'}],
        'outcome': cleared ? {'status': 'recovered', 'recovered_at': _iso(_at(13, 45))} : {'status': 'pending'},
        'verdict': {'value': 'none'},
      }));
    }
    if (!t.isBefore(_oddChick)) {
      final v = _verdict['demo-chick'];
      final cleared = !t.isBefore(_oddChick.add(const Duration(minutes: 40)));
      out.add(FarmEvent.fromMap('demo-chick', {
        'type': 'health_alert', 'priority': 'medium', 'source': 'vision',
        'state': cleared ? 'CLOSED' : (_userAck.containsKey('demo-chick') ? 'ACTIVE_ACK' : 'ACTIVE_UNACK'),
        'detected_at': _iso(_oddChick), 'alerted_at': _iso(_oddChick.add(const Duration(seconds: 3))),
        'delivered_at': _iso(_oddChick.add(const Duration(seconds: 4))),
        'acked_at': _userAck['demo-chick'] == null ? null : _iso(_userAck['demo-chick']!),
        'acked_by': _userAck.containsKey('demo-chick') ? 'you' : null,
        'cleared_at': cleared ? _iso(_oddChick.add(const Duration(minutes: 40))) : null,
        'observed': {'track_id': 3, 'alert_type': 'inactive', 'confidence': 0.81, 'bird_box': [292, 240, 56, 48],
                     'frame_wh': [640, 480]},
        'diagnosis': {'text': 'Chick #3 has not moved for 12 minutes while the others are active. '
            'Look at it; never a diagnosis: only you can tell.'},
        'verdict': v == null ? {'value': 'none'} : {'value': v.$1, 'by': 'you', 'at': _iso(v.$2)},
        'media': {'clip_url': 'demo', 'snapshot_url': null},
      }));
    }
    out.sort((a, b) => (b.detectedAt ?? DateTime(0)).compareTo(a.detectedAt ?? DateTime(0)));
    return out;
  }

  // ---------------------------------------------------------------- streams
  Stream<T> _every<T>(T Function() read, {Duration period = const Duration(milliseconds: 500)}) async* {
    yield read();
    yield* Stream.periodic(period, (_) => read());
  }

  @override
  Stream<ZoneSnapshot> watchZone() => _every(() => ZoneSnapshot(_state(now), fromCache: false));

  @override
  Stream<List<FarmEvent>> watchEvents({int limit = 50}) => _every(() => _events(now));

  @override
  Stream<String?> watchRole() => Stream.value('farmer');

  @override
  Future<ZoneSnapshot> fetchZone() async => ZoneSnapshot(_state(now), fromCache: false);

  @override
  Future<List<FarmEvent>> fetchEvents({int limit = 50}) async => _events(now);

  HistoryPoint _point(DateTime t) {
    final pen = _mood(t);
    return HistoryPoint(
      start: t.toUtc(),
      tMean: air(t),
      rhMean: rh(t),
      fanMean: fanBroken(t) ? 0 : _stages[_stage(t)],
      bandLow: 26,
      bandHigh: 28.5,
      feltErrorMean: air(t) - 27,
      birds: 5,
      activity: pen == 'huddle' ? 0.2 : pen == 'odd_one' ? 0.38 : pen == 'spread' ? 0.55 : 0.46,
      huddling: pen == 'huddle' ? 0.72 : pen == 'spread' ? 0.12 : 0.31,
      atWalls: pen == 'spread' ? 0.64 : pen == 'huddle' ? 0.08 : 0.27,
      why: whyAt(t),
      changed: _stage(t) != _stage(t.subtract(const Duration(minutes: 5))),
    );
  }

  List<HistoryPoint> _series(DateTime end, int count, Duration step) {
    final last = DateTime.fromMillisecondsSinceEpoch(
        end.millisecondsSinceEpoch ~/ step.inMilliseconds * step.inMilliseconds);
    return [for (var i = count - 1; i >= 0; i--) _point(last.subtract(step * i))];
  }

  @override
  Future<List<HistoryPoint>> history({required int limit}) async =>
      _series(now, limit, const Duration(minutes: 5));

  @override
  Future<List<HistoryPoint>> historySampled({
    required DateTime now,
    required Duration span,
    Duration step = const Duration(minutes: 30),
  }) async =>
      _series(this.now, span.inSeconds ~/ step.inSeconds, step);

  // ---------------------------------------------------------------- commands
  String _newCommand(String status, {num? fan}) {
    final id = 'demo-cmd-${_nextId++}';
    _commands[id] = (at: _realNow(), status: status, reason: null, fan: fan);
    return id;
  }

  @override
  Stream<CommandStatus> watchCommand(String id) async* {
    yield const CommandStatus('pending');
    await Future<void>.delayed(const Duration(milliseconds: 600));
    yield const CommandStatus('sent');
    await Future<void>.delayed(const Duration(milliseconds: 1400));
    final c = _commands[id];
    yield CommandStatus(c?.status ?? 'applied', fanPct: c?.fan, reason: c?.reason);
  }

  @override
  Future<String> sendManual(num fanPct) async {
    final clamped = fanPct.clamp(20, 100).toDouble();
    _manualPct = clamped;
    return _newCommand(clamped == fanPct ? 'applied' : 'clamped', fan: clamped);
  }

  @override
  Future<String> sendAuto() async {
    _manualPct = null;
    return _newCommand('applied');
  }

  @override
  Future<String> sendFeedback(String eventId, String action) async {
    final t = now;
    if (action == 'ack') _userAck[eventId] = t;
    if (action == 'confirm' || action == 'reject') {
      _verdict[eventId] = (action == 'confirm' ? 'confirmed' : 'rejected', t);
    }
    return _newCommand('applied');
  }

  // ---------------------------------------------------------------- weather
  /// Tomorrow in Zaghouan in late November: a cold night, so the card shows its advisory. The
  /// forecast is refreshed every 3 farm hours, so its age stays realistic.
  WeatherInfo weather(DateTime t) {
    final fetched = DateTime(t.year, t.month, t.day, t.hour ~/ 3 * 3);
    return WeatherInfo(
      date: _iso(t.add(const Duration(days: 1))).substring(0, 10),
      tMin: 8.6,
      tMax: 19.4,
      advisories: const ['cold'],
      fetchedAt: fetched.toUtc(),
    );
  }

  @override
  Stream<WeatherInfo?> watchWeather() => _every(() => weather(now), period: const Duration(seconds: 5));

  // ---------------------------------------------------------------- camera
  @override
  Stream<CameraSnapshot?> watchCameraSnapshot() => Stream.value(null);

  @override
  Stream<EdgeLan?> watchEdgeLan() => Stream.value(null);

  @override
  Stream<CameraFrame>? liveFrames() {
    const dt = Duration(milliseconds: 125);
    return Stream.periodic(dt, (_) {
      _pen.mood = _mood(now);
      _pen.step(dt.inMilliseconds / 1000);
      return _pen.frame(now.toUtc());
    });
  }

  @override
  Future<AlertMedia?> alertMedia(String eventId) async {
    if (eventId != 'demo-chick') return null;
    final pen = DemoPen(seed: 11)..mood = 'odd_one';
    final clip = <CameraFrame>[];
    for (var i = 0; i < 20; i++) {          // 10 s at 2 fps
      for (var k = 0; k < 4; k++) {
        pen.step(0.125);
      }
      clip.add(pen.frame(_oddChick.add(Duration(milliseconds: 500 * i)).toUtc()));
    }
    return AlertMedia(frame: clip.last, clip: clip, clipFps: 2, trackId: 3, ts: _oddChick.toUtc());
  }

  @override
  Stream<AlertMedia?> watchAlertMedia(String eventId) =>
      Stream.fromFuture(alertMedia(eventId));
}
