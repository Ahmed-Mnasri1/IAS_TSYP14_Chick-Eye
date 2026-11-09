import 'package:flutter_test/flutter_test.dart';
import 'package:spg_guardian/models/zone_state.dart';
import 'package:spg_guardian/services/link_status.dart';

import 'helpers.dart';

void main() {
  const limit = Duration(seconds: 180);

  LinkStatus at(DateTime now, ZoneSnapshot? snap) =>
      LinkStatus.evaluate(snapshot: snap, now: now, offlineAfter: limit);

  ZoneSnapshot snap(DateTime seen, {bool fromCache = false}) => ZoneSnapshot(
      ZoneState.fromMap(stateDoc(seenAt: seen)),
      fromCache: fromCache);

  test('fresh server data: online, commands allowed', () {
    final s = at(t0.add(const Duration(seconds: 60)), snap(t0));
    expect(s.kind, LinkKind.online);
    expect(s.commandsAllowed, isTrue);
  });

  test('exactly at the limit the farm still counts as online', () {
    expect(at(t0.add(limit), snap(t0)).kind, LinkKind.online);
  });

  test('past the limit: farm offline since the last message', () {
    final s = at(t0.add(limit + const Duration(seconds: 1)), snap(t0));
    expect(s.kind, LinkKind.farmOffline);
    expect(s.since, t0);
    expect(s.commandsAllowed, isFalse);
  });

  test('cached data means this phone is offline, even if it looks fresh', () {
    final s = at(t0, snap(t0, fromCache: true));
    expect(s.kind, LinkKind.phoneOffline);
    expect(s.since, t0);
    expect(s.commandsAllowed, isFalse);
  });

  test('no snapshot yet: commands stay disabled', () {
    final s = at(t0, null);
    expect(s.kind, LinkKind.loading);
    expect(s.commandsAllowed, isFalse);
  });

  test('server says the farm never reported: farm offline with no date', () {
    final s = at(t0, const ZoneSnapshot(null, fromCache: false));
    expect(s.kind, LinkKind.farmOffline);
    expect(s.since, isNull);
    expect(s.commandsAllowed, isFalse);
  });
}
