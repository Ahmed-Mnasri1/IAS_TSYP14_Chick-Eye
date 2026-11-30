import 'package:cloud_firestore/cloud_firestore.dart';

import '../models/camera.dart';
import '../models/command_status.dart';
import '../models/farm_event.dart';
import '../models/history_point.dart';
import '../models/weather.dart';
import '../models/zone_state.dart';
import 'farm_data.dart';

/// Everything the app reads from or writes to Firestore (contract: backend/bridge and
/// firebase/firestore.rules).
class FarmRepository implements FarmData {
  FarmRepository(this._db,
      {required this.farmId, required this.zone, required this.uid});

  final FirebaseFirestore _db;
  @override
  final String farmId;
  @override
  final int zone;
  final String uid;

  @override
  bool get isDemo => false;

  DocumentReference<Map<String, dynamic>> get _farm => _db.doc('farms/$farmId');

  CollectionReference<Map<String, dynamic>> get _commands =>
      _farm.collection('commands');

  @override
  Stream<ZoneSnapshot> watchZone() => _farm
      .collection('zones/$zone/state')
      .doc('current')
      .snapshots(includeMetadataChanges: true)
      .map((s) => ZoneSnapshot(
            s.exists ? ZoneState.fromMap(s.data()!) : null,
            fromCache: s.metadata.isFromCache,
          ));

  @override
  Stream<List<FarmEvent>> watchEvents({int limit = 50}) => _farm
      .collection('events')
      .orderBy('detected_at', descending: true)
      .limit(limit)
      .snapshots()
      .map((q) =>
          q.docs.map((d) => FarmEvent.fromMap(d.id, d.data())).toList());

  @override
  Stream<String?> watchRole() => _farm.snapshots().map((s) {
        final members = s.data()?['members'];
        return members is Map ? members[uid] as String? : null;
      });

  /// One read per point, so a one-off fetch rather than a listener (Spark read quota).
  @override
  Future<List<HistoryPoint>> history({required int limit}) async {
    final q = await _farm
        .collection('zones/$zone/history')
        .orderBy('start', descending: true)
        .limit(limit)
        .get();
    return q.docs.reversed.map((d) => HistoryPoint.fromMap(d.data())).toList();
  }

  /// A week of 5-minute points would cost 2,016 reads per view, so this reads one bucket every
  /// [step] by its id (the bucket's start, in epoch seconds).
  @override
  Future<List<HistoryPoint>> historySampled({
    required DateTime now,
    required Duration span,
    Duration step = const Duration(minutes: 30),
  }) async {
    final history = _farm.collection('zones/$zone/history');
    const bucketS = 300;
    final latest = now.millisecondsSinceEpoch ~/ 1000 ~/ bucketS * bucketS;
    final count = span.inSeconds ~/ step.inSeconds;
    final docs = await Future.wait([
      for (var i = count - 1; i >= 0; i--)
        history.doc('${latest - i * step.inSeconds}').get(),
    ]);
    return docs
        .where((d) => d.exists)
        .map((d) => HistoryPoint.fromMap(d.data()!))
        .toList();
  }

  /// Pull-to-refresh: asks the server, so it fails visibly when there is no connection.
  @override
  Future<ZoneSnapshot> fetchZone() async {
    final s = await _farm
        .collection('zones/$zone/state')
        .doc('current')
        .get(const GetOptions(source: Source.server));
    return ZoneSnapshot(s.exists ? ZoneState.fromMap(s.data()!) : null,
        fromCache: false);
  }

  @override
  Future<List<FarmEvent>> fetchEvents({int limit = 50}) async {
    final q = await _farm
        .collection('events')
        .orderBy('detected_at', descending: true)
        .limit(limit)
        .get(const GetOptions(source: Source.server));
    return q.docs.map((d) => FarmEvent.fromMap(d.id, d.data())).toList();
  }

  @override
  Stream<CommandStatus> watchCommand(String id) => _commands
      .doc(id)
      .snapshots()
      .where((s) => s.exists)
      .map((s) => CommandStatus.fromMap(s.data()!));

  @override
  Future<String> sendManual(num fanPct) => _send({
        'type': 'manual',
        'zone': zone,
        'mode': 'MANUAL',
        'fan_pct': fanPct,
      });

  @override
  Future<String> sendAuto() =>
      _send({'type': 'manual', 'zone': zone, 'mode': 'AUTO'});

  @override
  Future<String> sendFeedback(String eventId, String action) => _send(
      {'type': 'feedback', 'event_id': eventId, 'action': action});

  /// Kept by Firestore's cache, so without internet the last forecast stays, with its age.
  @override
  Stream<WeatherInfo?> watchWeather() => _farm
      .collection('weather')
      .doc('current')
      .snapshots()
      .map((s) => WeatherInfo.fromMap(s.data()))
      .handleError((Object _) {});   // rules not deployed yet: no card

  @override
  Stream<CameraSnapshot?> watchCameraSnapshot() => _farm
      .collection('zones/$zone/camera')
      .doc('latest')
      .snapshots()
      .map((s) => CameraSnapshot.fromMap(s.data()));

  @override
  Future<AlertMedia?> alertMedia(String eventId) async {
    final s = await _farm.collection('zones/$zone/media').doc(eventId).get();
    return AlertMedia.fromMap(s.data());
  }

  @override
  Stream<AlertMedia?> watchAlertMedia(String eventId) => _farm
      .collection('zones/$zone/media')
      .doc(eventId)
      .snapshots()
      .map((s) => AlertMedia.fromMap(s.data()));

  @override
  Stream<EdgeLan?> watchEdgeLan() => _farm
      .collection('private')
      .doc('edge_lan')
      .snapshots()
      .map((s) => EdgeLan.fromMap(s.data()))
      .handleError((Object _) {});   // not configured, or rules not deployed yet: remote view only

  @override
  Stream<CameraFrame>? liveFrames() => null;

  /// In a transaction on purpose. A plain write made offline is queued and sent at reconnection
  /// with a fresh server timestamp, so it would pass the bridge's 60 s expiry and move the fan
  /// long after the farmer asked. A transaction fails instead of queueing.
  Future<String> _send(Map<String, dynamic> fields) async {
    final ref = _commands.doc();
    await _db.runTransaction<void>((tx) async {
      tx.set(ref, {
        ...fields,
        'uid': uid,
        'status': 'pending',
        'created_at': FieldValue.serverTimestamp(),
      });
    }, timeout: const Duration(seconds: 10), maxAttempts: 1);
    return ref.id;
  }
}
