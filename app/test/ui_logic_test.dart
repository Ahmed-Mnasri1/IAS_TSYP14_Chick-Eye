import 'package:fake_cloud_firestore/fake_cloud_firestore.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:spg_guardian/l10n/l10n.dart';
import 'package:spg_guardian/models/band.dart';
import 'package:spg_guardian/models/farm_event.dart';
import 'package:spg_guardian/models/history_point.dart';
import 'package:spg_guardian/models/safety_text.dart';
import 'package:spg_guardian/models/zone_state.dart';
import 'package:spg_guardian/services/farm_repository.dart';
import 'package:spg_guardian/theme/app_theme.dart';
import 'package:spg_guardian/widgets/offline_banner.dart';

import 'helpers.dart';

double contrast(Color a, Color b) {
  final (x, y) = (a.computeLuminance(), b.computeLuminance());
  return (x > y ? x + 0.05 : y + 0.05) / (x > y ? y + 0.05 : x + 0.05);
}

void main() {
  group('Band', () {
    final cases = {
      23.9: BandPosition.farBelow,
      24.5: BandPosition.below,
      26.0: BandPosition.inside,
      28.0: BandPosition.inside,
      29.0: BandPosition.above,
      29.6: BandPosition.farAbove,
    };
    cases.forEach((value, expected) {
      test('$value C is ${english.band(expected)}', () {
        expect(classifyBand(value, 26, 28), expected);
      });
    });

    test('severity grows with the distance', () {
      expect(BandPosition.inside.severity, Severity.ok);
      expect(BandPosition.above.severity, Severity.warning);
      expect(BandPosition.farAbove.severity, Severity.critical);
    });
  });

  group('Theme', () {
    for (final (name, status) in [('light', SpgTheme.lightStatus), ('dark', SpgTheme.darkStatus)]) {
      for (final s in Severity.values) {
        test('$name ${s.name} text is readable on its background', () {
          final tone = status.tone(s);
          expect(contrast(tone.onContainer, tone.container), greaterThanOrEqualTo(4.5));
        });
      }
    }

    test('buttons meet the barn touch target', () {
      final style = SpgTheme.light.filledButtonTheme.style!;
      expect(style.minimumSize!.resolve({})!.height, greaterThanOrEqualTo(56));
    });
  });

  group('Words', () {
    test('every safety override the controller can raise is explained', () {
      for (final code in ['COLD_LOCKOUT', 'HEAT_EMERGENCY', 'CLAMP_MIN_VENT', 'CLAMP_MAX_FAN', 'SLEW_LIMIT', 'NO_SENSOR_HOLD']) {
        expect(safetyNote(code).explanation, isNot('A safety rule changed the fan speed.'), reason: code);
      }
    });

    test('an unknown override still reads as words', () {
      expect(safetyNote('NEW_RULE').title, 'new rule');
    });

    test('time since', () {
      expect(timeSince(t0, t0.add(const Duration(seconds: 20))), 'just now');
      expect(timeSince(t0, t0.add(const Duration(minutes: 5))), '5 min ago');
      expect(timeSince(t0, t0.add(const Duration(hours: 3))), '3 h ago');
      expect(timeSince(t0, t0.add(const Duration(days: 1))), '1 day ago');
      expect(timeSince(t0, t0.add(const Duration(days: 4))), '4 days ago');
    });

    test('event status', () {
      String label(String state) => english.eventStatus(FarmEvent.fromMap('e', eventDoc('e', state: state)));
      expect(label('ACTIVE_UNACK'), 'Active');
      expect(label('ACTIVE_ACK'), 'Acknowledged');
      expect(label('RTN_UNACK'), 'Cleared, not acknowledged');
      expect(label('CLOSED'), 'Cleared');
    });
  });

  group('Model', () {
    test('felt temperature is the target plus the agent\'s error', () {
      expect(ZoneState.fromMap(stateDoc(seenAt: t0, errorC: 1.2)).feltC, closeTo(28.2, 1e-9));
    });

    test('no decision yet means no felt temperature', () {
      final d = stateDoc(seenAt: t0)..['decision'] = null;
      expect(ZoneState.fromMap(d).feltC, isNull);
    });

    test('requested and overrides are read', () {
      final s = ZoneState.fromMap(stateDoc(seenAt: t0, fan: 20, request: 80, overrides: ['COLD_LOCKOUT']));
      expect(s.fanRequestPct, 80);
      expect(s.overrides, ['COLD_LOCKOUT']);
    });

    test('a history point can carry its band', () {
      final p = HistoryPoint.fromMap({'start': iso(t0), 'band_c': [25, 27.5]});
      expect(p.bandLow, 25);
      expect(p.bandHigh, 27.5);
      expect(HistoryPoint.fromMap({'start': iso(t0)}).bandLow, isNull);
    });
  });

  test('a week of history reads one bucket every 30 minutes, in order', () async {
    final db = FakeFirebaseFirestore();
    final repo = FarmRepository(db, farmId: 'f', zone: 1, uid: 'u');
    final now = DateTime.utc(2026, 11, 9, 10, 2);
    final latest = DateTime.utc(2026, 11, 9, 10).millisecondsSinceEpoch ~/ 1000;
    for (final (i, ago) in [0, 1800, 3600, 900].indexed) {
      await db.doc('farms/f/zones/1/history/${latest - ago}').set({
        'start': iso(DateTime.fromMillisecondsSinceEpoch((latest - ago) * 1000, isUtc: true)),
        't_mean': i.toDouble(),
      });
    }
    final points = await repo.historySampled(now: now, span: const Duration(days: 7));
    expect(points.map((p) => p.tMean), [2.0, 1.0, 0.0]);       // the 15-minute one is not on the grid
  });
}
