import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:cloud_firestore/cloud_firestore.dart' show Blob;
import 'package:fake_cloud_firestore/fake_cloud_firestore.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:spg_guardian/l10n/l10n.dart';
import 'package:spg_guardian/models/camera.dart';
import 'package:spg_guardian/models/farm_event.dart';
import 'package:spg_guardian/models/zone_state.dart';
import 'package:spg_guardian/screens/camera_screen.dart';
import 'package:spg_guardian/screens/event_detail_screen.dart';
import 'package:spg_guardian/screens/home_screen.dart';
import 'package:spg_guardian/services/camera_client.dart';
import 'package:spg_guardian/services/demo_farm.dart';
import 'package:spg_guardian/services/farm_repository.dart';
import 'package:spg_guardian/theme/app_theme.dart';

import 'helpers.dart';

/// A 4x3 JPEG (valid, so Image.memory can decode it).
final jpeg1 = base64Decode(
    '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDABALDA4MChAODQ4SERATGCgaGBYWGDEjJR0oOjM9PDkzODdASFxOQERXRTc4UG1RV19iZ2hnPk1xeXBkeFxlZ2P/2wBDARESEhgVGC8aGi9jQjhCY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2P/wAARCAADAAQDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDbooorkNj/2Q==');

const farm = 'farms/zaghouan-01';

Map<String, dynamic> snapshotDoc(DateTime ts) => {
      'ts': iso(ts),
      'zone': 1,
      'reason': 'periodic',
      'frame_wh': [480, 360],
      'detections': [
        {'box': [10, 20, 30, 40], 'track_id': 4, 'confidence': 0.9},
        {'box': [100, 120, 30, 40], 'track_id': 5, 'confidence': 0.8},
      ],
      'bird_count': 2,
      'jpeg': Blob(jpeg1),
    };

Map<String, dynamic> withBehaviour(Map<String, dynamic> state, Map<String, dynamic> behaviour,
        {Map<String, dynamic>? l3}) =>
    {
      ...state,
      'decision': {
        ...(state['decision'] as Map<String, dynamic>),
        'behaviour': behaviour,
        'l3': ?l3,
      },
    };

/// The backup server serving the camera (the farm box's edge is down).
class BackupClient extends FakeClient {
  @override
  Future<CameraStatus?> status() async =>
      CameraStatus(online: true, source: 'url', visionStale: false, l3Mode: 'shadow', servedBy: 'backup');
}

/// A farm-network client whose status check can fail for a while.
class FlakyClient extends FakeClient {
  bool up = true;

  @override
  Future<CameraStatus?> status() async => up ? super.status() : null;
}

/// The farm-network client, without a network.
class FakeClient extends CameraClient {
  FakeClient({this.online = true, this.reachable = true})
      : super(const EdgeLan('http://edge.local:8080', 'camera-token-0123456789'));

  final bool online;
  final bool reachable;
  final frames$ = StreamController<CameraFrame>.broadcast();

  @override
  Future<CameraStatus?> status() async => reachable
      ? CameraStatus(online: online, source: 'video', visionStale: false, l3Mode: 'shadow')
      : null;

  @override
  Stream<CameraFrame> frames({Duration webPoll = const Duration(milliseconds: 300)}) => frames$.stream;

  @override
  Future<AlertMedia?> media(String eventId) async => null;

  @override
  void close() {}
}

class LanRepo extends FarmRepository {
  LanRepo(super.db) : super(farmId: 'zaghouan-01', zone: 1, uid: 'farmer1');

  @override
  Stream<EdgeLan?> watchEdgeLan() =>
      Stream.value(const EdgeLan('http://edge.local:8080', 'camera-token-0123456789'));
}

Future<void> pumpCamera(
  WidgetTester tester,
  FarmRepository repo, {
  ZoneState? state,
  List<FarmEvent> events = const [],
  CameraClient Function(EdgeLan)? client,
  DateTime? now,
}) async {
  tester.view.physicalSize = const Size(412, 2400);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(testApp(Scaffold(
    body: CameraScreen(
      repo: repo,
      state: state,
      events: events,
      now: now ?? t0.add(const Duration(minutes: 2)),
      onOpenEvent: (_) {},
      clientFor: client,
    ),
  )));
  await tester.pumpAndSettle();
}

void main() {
  group('MJPEG from the edge', () {
    List<int> part(String body, Map<String, String> h) {
      final b = utf8.encode(body);
      final head = h.entries.map((e) => '${e.key}: ${e.value}\r\n').join();
      return [...ascii.encode('--spgframe\r\nContent-Type: image/jpeg\r\nContent-Length: ${b.length}\r\n$head\r\n'), ...b,
        ...ascii.encode('\r\n')];
    }

    test('parts are found across chunk boundaries, with their boxes', () {
      final p = MjpegParser('spgframe');
      final bytes = [
        ...part('AAAA', {'X-SPG-Frame': '640,480', 'X-SPG-Detections': '[{"box":[1,2,3,4],"track_id":9}]'}),
        ...part('BBBBBB', {'X-SPG-Ts': '2026-11-09T10:00:00Z'}),
      ];
      final out = <MjpegPart>[];
      for (var i = 0; i < bytes.length; i += 7) {
        out.addAll(p.add(bytes.sublist(i, i + 7 > bytes.length ? bytes.length : i + 7)));
      }
      expect(out.map((e) => utf8.decode(e.body)), ['AAAA', 'BBBBBB']);
      final f = frameFromPart(out.first.headers, out.first.body);
      expect(f.size, const Size(640, 480));
      expect(f.detections.single.trackId, 9);
      expect(frameFromPart(out.last.headers, out.last.body).ts, DateTime.utc(2026, 11, 9, 10));
    });

    test('a broken detections header gives no boxes rather than an error', () {
      final f = frameFromPart({'x-spg-detections': '{not json'}, Uint8List(0));
      expect(f.detections, isEmpty);
    });
  });

  group('Camera models', () {
    test('a Firestore snapshot keeps its bytes and boxes', () {
      final s = CameraSnapshot.fromMap(snapshotDoc(t0))!;
      expect(s.jpeg, jpeg1);
      expect(s.detections.map((d) => d.trackId), [4, 5]);
      expect(s.size, const Size(480, 360));
      expect(CameraSnapshot.fromMap({'ts': iso(t0)}), isNull);
    });

    test('alert media comes as bytes (Firestore) or base64 (farm network)', () {
      final fromCloud = AlertMedia.fromMap({
        'ts': iso(t0), 'track_id': 3, 'frame_wh': [640, 480], 'frame': Blob(jpeg1), 'clip_fps': 2,
        'clip': [for (var i = 0; i < 4; i++) {'ts': iso(t0), 'jpeg': Blob(jpeg1)}],
      })!;
      expect(fromCloud.clip, hasLength(4));
      expect(fromCloud.clipLength, const Duration(seconds: 2));
      final fromLan = AlertMedia.fromMap({
        'ts': iso(t0), 'frame_b64': base64Encode(jpeg1), 'clip': [{'ts': iso(t0), 'jpeg_b64': base64Encode(jpeg1)}],
      }, decode: (v) => v is String ? base64Decode(v) : bytesOf(v))!;
      expect(fromLan.frame.jpeg, jpeg1);
      expect(fromLan.clip.single.jpeg, jpeg1);
    });

    test('invalid camera metadata leaves the alert clip playable', () {
      final data = {
        'ts': iso(t0), 'frame_wh': ['bad', 0], 'jpeg': Blob(jpeg1),
        'frame': Blob(jpeg1), 'clip_fps': 0, 'clip': [{'jpeg': Blob(jpeg1)}],
      };
      expect(CameraSnapshot.fromMap(data), isNull);
      final media = AlertMedia.fromMap(data)!;
      expect(media.frame.size, const Size(640, 480));
      expect(media.clipLength, const Duration(milliseconds: 500));
    });

    test('edge LAN settings need a camera token', () {
      expect(EdgeLan.fromMap({'base_url': 'http://x', 'camera_token': 'short'}), isNull);
      expect(EdgeLan.fromMap({'base_url': 'http://x', 'camera_token': 'camera-token-0123456789'})!.baseUrl, 'http://x');
    });
  });

  group('Event timeline', () {
    test('every step, oldest first, with the delivery delay', () {
      final e = FarmEvent.fromMap('e', {
        ...eventDoc('e', alertedAt: t0.add(const Duration(seconds: 5)), deliveredAt: t0.add(const Duration(seconds: 6))),
        'onset_at': iso(t0.subtract(const Duration(seconds: 20))),
        'acked_at': iso(t0.add(const Duration(minutes: 1))),
        'acked_by': 'farmer',
        'cleared_at': iso(t0.add(const Duration(minutes: 30))),
        'actions': [
          {'ts': iso(t0.add(const Duration(minutes: 2))), 'action': 'SMS sent', 'reason': 'not acknowledged'},
        ],
        'outcome': {'status': 'recovered', 'recovered_at': iso(t0.add(const Duration(minutes: 40)))},
        'verdict': {'value': 'confirmed', 'by': 'farmer', 'at': iso(t0.add(const Duration(minutes: 41)))},
      });
      expect(e.timeline.map((s) => s.kind),
          ['onset', 'detected', 'alerted', 'delivered', 'acked', 'action', 'cleared', 'recovered', 'verdict']);
      expect(english.stepDetail(e.timeline[3]), contains('after 1 s'));
      expect(e.confirmed, isTrue);
      expect(english.headline(e), 'Fan stopped');
    });

    test('a fallen bird from the camera has its own headline', () {
      final e = FarmEvent.fromMap('ev-f', eventDoc('ev-f', type: 'health_alert', priority: 'medium',
          observed: {'track_id': 3, 'alert_type': 'fallen', 'confidence': 0.8}));
      expect(english.headline(e), 'A chick is down');
    });

    testWidgets('the detail screen shows the timeline and acknowledges', (tester) async {
      final db = FakeFirebaseFirestore();
      await db.doc(farm).set({'members': {'farmer1': 'farmer'}});
      final repo = FarmRepository(db, farmId: 'zaghouan-01', zone: 1, uid: 'farmer1');
      final e = FarmEvent.fromMap('ev-1', eventDoc('ev-1', alertedAt: t0, deliveredAt: t0));
      await tester.pumpWidget(testApp(EventDetailScreen(
        eventId: 'ev-1', initial: e, events: const Stream.empty(), repo: repo, isFarmer: true, enabled: true,
        clock: () => t0,
      )));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('event_timeline')), findsOneWidget);
      expect(find.text('Alert sent'), findsOneWidget);
      await tester.tap(find.byKey(const Key('detail_ack')));
      await tester.pumpAndSettle();
      final sent = (await db.collection('$farm/commands').get()).docs.single.data();
      expect(sent['action'], 'ack');
      expect(sent['event_id'], 'ev-1');
    });
  });

  group('Camera tab', () {
    late FakeFirebaseFirestore db;
    setUp(() async {
      db = FakeFirebaseFirestore();
      await db.doc(farm).set({'members': {'farmer1': 'farmer'}});
    });

    FarmRepository repo() => FarmRepository(db, farmId: 'zaghouan-01', zone: 1, uid: 'farmer1');

    testWidgets('away from the farm: the latest photo with its boxes, which can be hidden', (tester) async {
      await db.doc('$farm/zones/1/camera/latest').set(snapshotDoc(t0));
      await pumpCamera(tester, repo());
      expect(find.byKey(const Key('camera_view')), findsOneWidget);
      expect(find.byKey(const Key('camera_boxes')), findsOneWidget);
      expect(find.textContaining('Latest photo, every 5 min'), findsOneWidget);
      expect(find.byKey(const Key('snapshot_old')), findsNothing);
      await tester.tap(find.byKey(const Key('boxes_toggle')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('camera_boxes')), findsNothing);
    });

    testWidgets('no photo yet says so (the camera is not bought yet)', (tester) async {
      await pumpCamera(tester, repo());
      expect(find.byKey(const Key('camera_none')), findsOneWidget);
    });

    testWidgets('an old photo means the camera may be offline', (tester) async {
      await db.doc('$farm/zones/1/camera/latest').set(snapshotDoc(t0));
      await pumpCamera(tester, repo(), now: t0.add(const Duration(minutes: 40)));
      expect(find.byKey(const Key('snapshot_old')), findsOneWidget);
    });

    testWidgets('stale vision and bad image quality are explained', (tester) async {
      await pumpCamera(tester, repo(),
          state: ZoneState.fromMap(withBehaviour(stateDoc(seenAt: t0), {'status': 'stale', 'age_s': 95})));
      expect(find.byKey(const Key('vision_stale')), findsOneWidget);
      expect(find.textContaining('95 s'), findsOneWidget);
      await pumpCamera(tester, repo(),
          state: ZoneState.fromMap(
              withBehaviour(stateDoc(seenAt: t0), {'status': 'bad_quality', 'reason': 'dark'})));
      expect(find.byKey(const Key('vision_quality')), findsOneWidget);
      expect(find.textContaining('TOO DARK'), findsOneWidget);          // bold capitals: seen at a glance
    });

    testWidgets('the behaviour panel and the L3 mode', (tester) async {
      await pumpCamera(tester, repo(),
          state: ZoneState.fromMap(withBehaviour(stateDoc(seenAt: t0), {
            'status': 'ok', 'bird_count': 5, 'activity_index': 0.46, 'huddling_index': 0.31,
            'at_walls_ratio': 0.27, 'panting_score': null,
          }, l3: {'mode': 'shadow', 'applied': false, 'correction': 0})));
      expect(find.text('46 %'), findsOneWidget);
      expect(find.text('31 %'), findsOneWidget);
      expect(find.text('27 %'), findsOneWidget);
      expect(find.text('Not measured'), findsOneWidget);
      expect(find.text('L3 shadow'), findsOneWidget);
    });

    testWidgets('on the farm network: the live stream with boxes', (tester) async {
      final client = FakeClient();
      await pumpCamera(tester, LanRepo(db), client: (_) => client);
      client.frames$.add(CameraFrame(
        ts: t0, size: const Size(640, 480), jpeg: jpeg1,
        detections: const [Detection([1, 2, 30, 30], trackId: 2)],
      ));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('live_badge')), findsOneWidget);
      expect(find.byKey(const Key('camera_boxes')), findsOneWidget);
      expect(find.textContaining('1 bird seen'), findsOneWidget);
      await client.frames$.close();
    });

    testWidgets('one missed status check does not swap the live view for the latest photo', (tester) async {
      final client = FlakyClient();
      await pumpCamera(tester, LanRepo(db), client: (_) => client);
      client.frames$.add(CameraFrame(ts: t0, size: const Size(640, 480), jpeg: jpeg1, detections: const []));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('live_badge')), findsOneWidget);
      client.up = false;                                   // a slow answer on the hotspot
      await tester.pump(const Duration(seconds: 5));
      await tester.pump();
      expect(find.byKey(const Key('live_badge')), findsOneWidget);
      client.up = true;
      await tester.pump(const Duration(seconds: 5));
      await tester.pump();
      expect(find.byKey(const Key('live_badge')), findsOneWidget);
      await client.frames$.close();
    });

    testWidgets('served by the backup server: the live badge says so', (tester) async {
      final client = BackupClient();
      await pumpCamera(tester, LanRepo(db), client: (_) => client);
      client.frames$.add(CameraFrame(ts: t0, size: const Size(640, 480), jpeg: jpeg1, detections: const []));
      await tester.pumpAndSettle();
      expect(find.text('LIVE · BACKUP SERVER'), findsOneWidget);
      expect(find.textContaining('backup server: the farm box is down'), findsOneWidget);
      await client.frames$.close();
    });

    testWidgets('no boxes from the edge: no bird count (unknown, not zero)', (tester) async {
      final client = FakeClient();
      await pumpCamera(tester, LanRepo(db), client: (_) => client);
      client.frames$.add(CameraFrame(
        ts: t0, size: const Size(640, 480), jpeg: jpeg1, detections: const [], boxesFrom: 'none',
      ));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('live_badge')), findsOneWidget);
      expect(find.textContaining('0 birds seen'), findsNothing);
      await client.frames$.close();
    });

    testWidgets('the edge says the camera is offline', (tester) async {
      final client = FakeClient(online: false);
      await pumpCamera(tester, LanRepo(db), client: (_) => client);
      client.frames$.add(CameraFrame(ts: t0, size: const Size(640, 480), jpeg: jpeg1, detections: const []));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('camera_offline')), findsOneWidget);
      expect(find.text('Camera offline'), findsOneWidget);
      await client.frames$.close();
    });

    testWidgets('health alerts open their detail', (tester) async {
      final e = FarmEvent.fromMap('ev-v', eventDoc('ev-v', type: 'health_alert', priority: 'medium',
          observed: {'track_id': 3, 'alert_type': 'inactive', 'confidence': 0.81}));
      FarmEvent? opened;
      tester.view.physicalSize = const Size(412, 2400);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(testApp(Scaffold(
        body: CameraScreen(repo: repo(), state: null, events: [e], now: t0, onOpenEvent: (x) => opened = x),
      )));
      await tester.pumpAndSettle();
      expect(find.text('A chick is not moving'), findsOneWidget);
      expect(find.textContaining('81 % sure'), findsOneWidget);
      await tester.tap(find.byKey(const Key('vision_alert_ev-v')));
      expect(opened?.id, 'ev-v');
    });

    testWidgets('an open Arabic alert shows its clip when it syncs', (tester) async {
      final e = FarmEvent.fromMap('ev-v', eventDoc('ev-v', type: 'health_alert'));
      tester.view.physicalSize = const Size(412, 1500);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(MaterialApp(
        locale: const Locale('ar'),
        supportedLocales: AppLocalizations.supportedLocales,
        localizationsDelegates: AppLocalizations.localizationsDelegates,
        home: EventDetailScreen(
          eventId: e.id,
          initial: e,
          events: const Stream.empty(),
          repo: repo(),
          isFarmer: true,
          enabled: true,
          clock: () => t0,
        ),
      ));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('alert_clip')), findsNothing);
      await db.doc('$farm/zones/1/media/${e.id}').set({
        'ts': iso(t0),
        'frame_wh': [4, 3],
        'frame': Blob(jpeg1),
        'clip_fps': 2,
        'clip': [
          {'ts': iso(t0), 'jpeg': Blob(jpeg1)},
          {'ts': iso(t0.add(const Duration(milliseconds: 500))), 'jpeg': Blob(jpeg1)},
        ],
      });
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('alert_clip')), findsOneWidget);
      final play = find.byKey(const Key('clip_play'));
      final l = tester.element(play).l;
      expect(Directionality.of(tester.element(play)), TextDirection.rtl);
      expect(tester.widget<IconButton>(play).tooltip, l.playClip);
      await tester.tap(play);
      await tester.pump(const Duration(milliseconds: 100));
      expect(tester.widget<IconButton>(play).tooltip, l.pause);
      await tester.pumpAndSettle();
    });
  });

  group('Demo mode (jury)', () {
    DemoFarm demoAt(Duration simFromStart) {
      final start = DateTime(2026, 11, 20, 9);
      var real = start;
      final d = DemoFarm(realNow: () => real);
      // 120x: one real second is two farm minutes; the day starts at 12:30
      real = start.add(Duration(milliseconds: simFromStart.inMilliseconds ~/ 120));
      return d;
    }

    test('the day plays a fan failure, an alert, its acknowledgement and recovery', () async {
      final before = demoAt(Duration.zero);
      expect(before.now.hour, 12);
      expect((await before.fetchZone()).state!.fanRunning, isTrue);

      final failing = demoAt(const Duration(minutes: 35));          // 13:05
      final s = (await failing.fetchZone()).state!;
      expect(s.fanRunning, isFalse);
      expect(s.activeAlarms, contains('fan_stopped'));
      expect(s.mainsOk, isNull);                                    // battery pilot: no mains sense
      expect(s.batteryV, isNotNull);
      final fan = (await failing.fetchEvents()).firstWhere((e) => e.type == 'fan_stopped');
      expect(fan.state, 'ACTIVE_UNACK');
      expect(fan.actions.map((a) => a.action), contains('SMS sent to 3 numbers'));
      await failing.sendFeedback(fan.id, 'ack');
      final acked = (await failing.fetchEvents()).firstWhere((e) => e.type == 'fan_stopped');
      expect(acked.state, 'ACTIVE_ACK');
      expect(acked.ackedBy, 'you');

      final recovered = demoAt(const Duration(hours: 1, minutes: 30));   // 14:00
      final after = (await recovered.fetchEvents()).firstWhere((e) => e.type == 'fan_stopped');
      expect(after.isActive, isFalse);
      expect(after.outcome, 'recovered');
      expect((await recovered.fetchZone()).state!.fanRunning, isTrue);
    });

    test('a camera alert at 15:10 comes with a frame and a clip of 10 s', () async {
      final d = demoAt(const Duration(hours: 2, minutes: 45));          // 15:15
      final chick = (await d.fetchEvents()).firstWhere((e) => e.isVision);
      expect(chick.trackId, 3);
      final m = (await d.alertMedia(chick.id))!;
      expect(m.clip, hasLength(20));
      expect(m.clipLength, const Duration(seconds: 10));
      await d.sendFeedback(chick.id, 'confirm');
      expect((await d.fetchEvents()).firstWhere((e) => e.isVision).confirmed, isTrue);
    });

    test('manual control is applied, and clamped to the safety minimum', () async {
      final d = demoAt(Duration.zero);
      final id = await d.sendManual(5);
      expect((await d.fetchZone()).state!.mode, 'MANUAL');
      expect((await d.fetchZone()).state!.fanPct, 20);
      expect(await d.watchCommand(id).last.then((c) => c.status), 'clamped');
      await d.sendAuto();
      expect((await d.fetchZone()).state!.mode, 'AUTO');
    });

    testWidgets('the whole app runs on the demo, camera included', (tester) async {
      tester.view.physicalSize = const Size(412, 1500);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final d = demoAt(const Duration(hours: 2, minutes: 45));
      await tester.pumpWidget(testApp(HomeScreen(repo: d, clock: d.clock, onSignOut: () {})));
      expect(find.byKey(const Key('offline_banner')), findsNothing);   // farm time drives the clock
      await tester.pump(const Duration(seconds: 1));
      expect(find.byKey(const Key('demo_banner')), findsOneWidget);
      expect(find.byKey(const Key('felt_gauge')), findsOneWidget);
      await tester.tap(find.widgetWithText(NavigationDestination, 'Camera'));
      await tester.pump(const Duration(seconds: 1));     // builds the tab and subscribes
      await tester.pump(const Duration(seconds: 1));     // first frames
      expect(find.byKey(const Key('live_badge')), findsOneWidget);
      expect(find.byKey(const Key('camera_view')), findsOneWidget);
      expect(find.text('A chick is not moving'), findsOneWidget);
      await tester.tap(find.byKey(const Key('vision_alert_demo-chick')));
      await tester.pump(const Duration(seconds: 1));
      await tester.pump(const Duration(seconds: 1));
      expect(find.byKey(const Key('alert_clip')), findsOneWidget);
      expect(find.byKey(const Key('event_timeline')), findsOneWidget);
      await tester.pumpWidget(const SizedBox());
      await tester.pump(const Duration(seconds: 3));
    });

    testWidgets('dark theme, camera tab', (tester) async {
      tester.view.physicalSize = const Size(412, 1500);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(testApp(
          HomeScreen(repo: demoAt(const Duration(minutes: 35)), onSignOut: () {}, initialTab: HomeTab.camera,
              clock: () => DateTime(2026, 11, 20, 13, 5).toUtc()),
          theme: SpgTheme.dark));
      await tester.pump(const Duration(seconds: 1));
      expect(find.byKey(const Key('camera_view')), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox());
      await tester.pump(const Duration(seconds: 3));
    });
  });

  test('a box flagged by the camera (hot) is read, unflagged boxes are not', () {
    final dets = Detection.listFrom([
      {'box': [1, 2, 3, 4], 'track_id': 5, 'confidence': 0.9, 'hot': true},
      {'box': [5, 6, 7, 8], 'track_id': 6, 'confidence': 0.9},
    ]);
    expect(dets.map((d) => d.hot).toList(), [true, false]);
  });
}
