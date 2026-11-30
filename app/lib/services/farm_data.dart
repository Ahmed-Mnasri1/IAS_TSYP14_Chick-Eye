import '../models/camera.dart';
import '../models/command_status.dart';
import '../models/farm_event.dart';
import '../models/history_point.dart';
import '../models/weather.dart';
import '../models/zone_state.dart';

/// Everything the screens read and send. Two implementations: [FarmRepository] (the real farm,
/// through Firestore) and [DemoFarm] (a scripted day for the jury, which touches no real data).
abstract interface class FarmData {
  String get farmId;
  int get zone;

  /// True for the demo: the app says so on every screen.
  bool get isDemo;

  Stream<ZoneSnapshot> watchZone();
  Stream<List<FarmEvent>> watchEvents({int limit = 50});
  Stream<String?> watchRole();

  Future<List<HistoryPoint>> history({required int limit});
  Future<List<HistoryPoint>> historySampled({
    required DateTime now,
    required Duration span,
    Duration step = const Duration(minutes: 30),
  });

  Future<ZoneSnapshot> fetchZone();
  Future<List<FarmEvent>> fetchEvents({int limit = 50});

  Stream<CommandStatus> watchCommand(String id);
  Future<String> sendManual(num fanPct);
  Future<String> sendAuto();
  Future<String> sendFeedback(String eventId, String action);

  /// Tomorrow's forecast and its heat/cold advisory (null: none yet). Advice only.
  Stream<WeatherInfo?> watchWeather();

  /// Remote view of the Camera tab: the latest snapshot the farm sent (null: none yet).
  Stream<CameraSnapshot?> watchCameraSnapshot();

  /// A health alert's frame and clip, as mirrored to the cloud.
  Future<AlertMedia?> alertMedia(String eventId);
  Stream<AlertMedia?> watchAlertMedia(String eventId);

  /// Where the camera is on the farm network (null: not configured).
  Stream<EdgeLan?> watchEdgeLan();

  /// The live camera, when the app produces it itself (demo). Null for a real farm: the live view
  /// then comes from the edge over the farm network (CameraClient).
  Stream<CameraFrame>? liveFrames();
}
