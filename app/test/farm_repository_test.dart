import 'package:fake_cloud_firestore/fake_cloud_firestore.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:spg_guardian/services/farm_repository.dart';

import 'helpers.dart';

void main() {
  late FakeFirebaseFirestore db;
  late FarmRepository repo;
  const farm = 'farms/zaghouan-01';

  setUp(() {
    db = FakeFirebaseFirestore();
    repo = FarmRepository(db, farmId: 'zaghouan-01', zone: 1, uid: 'u1');
  });

  Future<Map<String, dynamic>> onlyCommand() async {
    final docs = (await db.collection('$farm/commands').get()).docs;
    expect(docs, hasLength(1));
    return docs.single.data();
  }

  // Field lists must stay inside what firebase/firestore.rules accepts.
  test('a manual command has exactly the fields the rules allow', () async {
    await repo.sendManual(55);
    final d = await onlyCommand();
    expect(d.keys.toSet(),
        {'type', 'uid', 'status', 'created_at', 'zone', 'mode', 'fan_pct'});
    expect(d['type'], 'manual');
    expect(d['uid'], 'u1');
    expect(d['status'], 'pending');
    expect(d['zone'], 1);
    expect(d['mode'], 'MANUAL');
    expect(d['fan_pct'], 55);
  });

  test('going back to automatic carries no fan value', () async {
    await repo.sendAuto();
    final d = await onlyCommand();
    expect(d['mode'], 'AUTO');
    expect(d.containsKey('fan_pct'), isFalse);
  });

  test('feedback names the event and the action', () async {
    await repo.sendFeedback('ev-1', 'ack');
    final d = await onlyCommand();
    expect(d.keys.toSet(),
        {'type', 'uid', 'status', 'created_at', 'event_id', 'action'});
    expect(d['type'], 'feedback');
    expect(d['event_id'], 'ev-1');
    expect(d['action'], 'ack');
  });

  test('watchCommand follows the status the bridge writes', () async {
    final id = await repo.sendManual(40);
    final statuses = repo.watchCommand(id).map((s) => s.status);
    final expectation = expectLater(statuses, emitsThrough('applied'));
    await Future<void>.delayed(Duration.zero);
    await db.doc('$farm/commands/$id').update({'status': 'applied'});
    await expectation;
  });

  test('the zone state stream reads state/current', () async {
    await db.doc('$farm/zones/1/state/current').set(stateDoc(seenAt: t0));
    final snap = await repo.watchZone().first;
    expect(snap.state!.tAirC, 27.1);
    expect(snap.fromCache, isFalse);
  });

  test('a farm with no state yet gives an empty snapshot', () async {
    final snap = await repo.watchZone().first;
    expect(snap.state, isNull);
  });

  test('events arrive newest first', () async {
    await db.doc('$farm/events/old').set(
        eventDoc('old', detectedAt: t0.subtract(const Duration(hours: 1))));
    await db.doc('$farm/events/new').set(eventDoc('new', detectedAt: t0));
    final events = await repo.watchEvents().first;
    expect(events.map((e) => e.id), ['new', 'old']);
  });

  test('the role comes from the farm members map', () async {
    await db.doc(farm).set({
      'members': {'u1': 'team', 'u2': 'farmer'}
    });
    expect(await repo.watchRole().first, 'team');
  });

  test('history returns the latest points in time order', () async {
    for (var i = 0; i < 5; i++) {
      final start = t0.add(Duration(minutes: 5 * i));
      await db.doc('$farm/zones/1/history/$i').set(
          {'start': iso(start), 't_mean': 20.0 + i, 'rh_mean': 60, 'fan_mean': 30});
    }
    final points = await repo.history(limit: 3);
    expect(points.map((p) => p.tMean), [22.0, 23.0, 24.0]);
  });
}
