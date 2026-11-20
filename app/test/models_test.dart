import 'package:flutter_test/flutter_test.dart';
import 'package:spg_guardian/l10n/l10n.dart';
import 'package:spg_guardian/models/command_status.dart';
import 'package:spg_guardian/models/farm_event.dart';
import 'package:spg_guardian/models/history_point.dart';
import 'package:spg_guardian/models/zone_state.dart';

import 'helpers.dart';

void main() {
  group('ZoneState', () {
    test('reads the document the bridge writes', () {
      final s = ZoneState.fromMap(stateDoc(seenAt: t0));
      expect(s.mode, 'AUTO');
      expect(s.tAirC, 27.1);
      expect(s.rhPct, 60);
      expect(s.targetC, 27);
      expect(s.bandC, [26.0, 28.0]);
      expect(s.fanPct, 30);
      expect(s.fanRunning, isTrue);
      expect(s.mainsOk, isTrue);
      expect(s.edgeSeenAt, t0);
      expect(s.explanation, 'In band, holding stage 2');
    });

    test('a failed probe gives null readings, not a crash', () {
      final s = ZoneState.fromMap(stateDoc(seenAt: t0, tAir: null, rh: null));
      expect(s.tAirC, isNull);
      expect(s.rhPct, isNull);
    });

    test('band and decision are optional in the schema', () {
      final doc = stateDoc(seenAt: t0)
        ..remove('band_c')
        ..['decision'] = null;
      final s = ZoneState.fromMap(doc);
      expect(s.bandC, isNull);
      expect(s.explanation, isNull);
    });
  });

  group('FarmEvent', () {
    test('reads the shared event record', () {
      final e = FarmEvent.fromMap('ev-1', eventDoc('ev-1', alertedAt: t0));
      expect(e.id, 'ev-1');
      expect(e.title, 'fan stopped');
      expect(e.priority, 'critical');
      expect(e.diagnosis, 'The fan is not turning.');
      expect(e.alertedAt, t0);
      expect(e.deliveredAt, isNull);
      expect(e.verdict, 'none');
    });

    test('reads vision tracking and media evidence', () {
      final doc = eventDoc(
        'ev-vision',
        type: 'health_alert',
        observed: {
          'bird_box': [12, 18, 40, 45],
          'frame_wh': [640, 480],
          'track_id': 7,
          'confidence': 0.82,
        },
        clipUrl: 'https://example.test/clip.mp4',
        snapshotUrl: 'https://example.test/frame.jpg',
      );

      final e = FarmEvent.fromMap('ev-vision', doc);

      expect(e.birdBox, [12.0, 18.0, 40.0, 45.0]);
      expect(e.frameWh, [640.0, 480.0]);
      expect(e.trackId, 7);
      expect(e.confidence, 0.82);
      expect(e.clipUrl, 'https://example.test/clip.mp4');
      expect(e.snapshotUrl, 'https://example.test/frame.jpg');
    });

    test('needs an acknowledgement until the farmer has given one', () {
      FarmEvent inState(String s) =>
          FarmEvent.fromMap('e', eventDoc('e', state: s));
      expect(inState('ACTIVE_UNACK').needsAck, isTrue);
      expect(inState('RTN_UNACK').needsAck, isTrue);
      expect(inState('ACTIVE_ACK').needsAck, isFalse);
      expect(inState('CLOSED').needsAck, isFalse);
    });

    test('reads vision observation and clip metadata', () {
      final doc = eventDoc('ev-vision')
        ..['type'] = 'health_alert'
        ..['observed'] = <String, dynamic>{
          'bird_box': <num>[12, 18, 40, 45],
          'confidence': 0.82,
        }
        ..['media'] = <String, dynamic>{'clip_url': 'sim://clips/bird.mp4'};

      final e = FarmEvent.fromMap('ev-vision', doc);

      expect(e.birdBox, [12.0, 18.0, 40.0, 45.0]);
      expect(e.confidence, 0.82);
      expect(e.clipUrl, 'sim://clips/bird.mp4');
    });
  });

  group('HistoryPoint', () {
    test('keeps missing aggregates as gaps', () {
      final p = HistoryPoint.fromMap({
        'start': '2026-11-09T10:00:00Z',
        'bucket_s': 300,
        'n': 0,
        't_mean': null,
        'rh_mean': 55.5,
        'fan_mean': 30,
      });
      expect(p.start, DateTime.utc(2026, 11, 9, 10));
      expect(p.tMean, isNull);
      expect(p.rhMean, 55.5);
      expect(p.fanMean, 30.0);
    });
  });

  group('CommandStatus text', () {
    test('a clamped command says what safety actually applied', () {
      final s = CommandStatus.fromMap({
        'status': 'clamped',
        'fan_pct': 20,
        'overrides': ['COLD_LOCKOUT'],
      });
      expect(english.command(s), contains('20'));
      expect(english.command(s).toLowerCase(), contains('safety'));
      expect(s.isFinal, isTrue);
    });

    test('a sent command is still waiting for the controller', () {
      final s = CommandStatus.fromMap({'status': 'sent'});
      expect(s.isFinal, isFalse);
    });

    test('a rejected command shows the reason', () {
      final s = CommandStatus.fromMap({
        'status': 'rejected',
        'reason': 'wrong zone',
      });
      expect(english.command(s), contains('wrong zone'));
      expect(s.isFinal, isTrue);
    });
  });
}
