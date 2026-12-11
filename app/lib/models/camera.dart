import 'dart:typed_data';
import 'dart:ui' show Offset, Size;

import 'package:cloud_firestore/cloud_firestore.dart' show Blob;

import 'zone_state.dart' show parseTime;

double? _num(Object? v) => v is num ? v.toDouble() : null;

Size? _frameSize(Object? value) {
  if (value case [num width, num height]) {
    if (width.isFinite && width > 0 && height.isFinite && height > 0) {
      return Size(width.toDouble(), height.toDouble());
    }
  }
  return null;
}

/// Firestore bytes (Blob) or raw bytes.
Uint8List? bytesOf(Object? v) => switch (v) {
      Blob b => b.bytes,
      Uint8List u => u,
      List<int> l => Uint8List.fromList(l),
      _ => null,
    };

/// One bird box of the vision contract v1: x, y, w, h in pixels of the frame.
class Detection {
  const Detection(this.box, {this.trackId, this.confidence, this.hot = false});

  final List<double> box;
  final int? trackId;
  final double? confidence;

  /// Flagged by the camera (flipped, isolated) and not yet acknowledged in the app: drawn red.
  final bool hot;

  static List<Detection> listFrom(Object? v) => [
        if (v is List)
          for (final d in v)
            if (d is Map && d['box'] is List && (d['box'] as List).length == 4)
              Detection(
                (d['box'] as List).map((e) => (e as num).toDouble()).toList(),
                trackId: d['track_id'] is int ? d['track_id'] as int : null,
                confidence: _num(d['confidence']),
                hot: d['hot'] == true,
              ),
      ];
}

/// A pen drawn by the app itself (demo mode): the chicks' positions, in frame pixels.
class PenScene {
  const PenScene(this.birds, {this.still});

  final List<Offset> birds;

  /// The track id of a bird that is not moving (the demo's odd chicken), if any.
  final int? still;
}

/// One frame for the viewer: a JPEG from the camera, or a scene the app draws (demo).
class CameraFrame {
  const CameraFrame({
    required this.ts,
    required this.size,
    required this.detections,
    this.jpeg,
    this.scene,
    this.boxesFrom,
  });

  final DateTime ts;
  final Size size;
  final List<Detection> detections;
  final Uint8List? jpeg;
  final PenScene? scene;

  /// "source" (the camera's own tracker), "vision" (the latest vision message) or null.
  final String? boxesFrom;
}

class ImageQuality {
  const ImageQuality(this.ok, this.reason);

  final bool ok;
  final String? reason;

  static ImageQuality? from(Object? v) =>
      v is Map && v['ok'] is bool ? ImageQuality(v['ok'] as bool, v['reason'] as String?) : null;
}

/// zones/{z}/camera/latest: the latest snapshot, mirrored by the bridge (remote view).
class CameraSnapshot {
  const CameraSnapshot({
    required this.ts,
    required this.jpeg,
    required this.size,
    required this.detections,
    this.reason = 'periodic',
    this.eventId,
    this.birdCount,
    this.quality,
  });

  final DateTime ts;
  final Uint8List jpeg;
  final Size size;
  final List<Detection> detections;
  final String reason;
  final String? eventId;
  final int? birdCount;
  final ImageQuality? quality;

  static CameraSnapshot? fromMap(Map<String, dynamic>? d) {
    if (d == null) return null;
    final jpeg = bytesOf(d['jpeg']);
    final ts = parseTime(d['ts']);
    final size = _frameSize(d['frame_wh']);
    if (jpeg == null || ts == null || size == null) return null;
    return CameraSnapshot(
      ts: ts,
      jpeg: jpeg,
      size: size,
      detections: Detection.listFrom(d['detections']),
      reason: d['reason'] as String? ?? 'periodic',
      eventId: d['event_id'] as String?,
      birdCount: d['bird_count'] is int ? d['bird_count'] as int : null,
      quality: ImageQuality.from(d['image_quality']),
    );
  }

  CameraFrame get frame => CameraFrame(ts: ts, size: size, detections: detections, jpeg: jpeg);
}

/// A health alert's evidence: the frame with the bird highlighted and up to 10 s of clip.
class AlertMedia {
  const AlertMedia({
    required this.frame,
    required this.clip,
    required this.clipFps,
    this.trackId,
    this.ts,
  });

  final CameraFrame frame;
  final List<CameraFrame> clip;
  final double clipFps;
  final int? trackId;
  final DateTime? ts;

  Duration get clipLength =>
      Duration(milliseconds: (clip.length / clipFps * 1000).round());

  /// zones/{z}/media/{event} (bytes) or the edge API's /camera/media/{event} (base64).
  static AlertMedia? fromMap(Map<String, dynamic>? d, {Uint8List? Function(Object?)? decode}) {
    if (d == null) return null;
    final dec = decode ?? bytesOf;
    final frame = dec(d['frame'] ?? d['frame_b64']);
    final fps = _num(d['clip_fps']);
    final ts = parseTime(d['ts']) ?? DateTime.now().toUtc();
    if (frame == null) return null;
    final size = _frameSize(d['frame_wh']) ?? const Size(640, 480);
    final clip = <CameraFrame>[
      if (d['clip'] is List)
        for (final c in d['clip'] as List)
          if (c is Map && dec(c['jpeg'] ?? c['jpeg_b64']) != null)
            CameraFrame(
              ts: parseTime(c['ts']) ?? ts,
              size: size,
              detections: const [],
              jpeg: dec(c['jpeg'] ?? c['jpeg_b64']),
            ),
    ];
    return AlertMedia(
      frame: CameraFrame(ts: ts, size: size, detections: const [], jpeg: frame),
      clip: clip,
      clipFps: fps != null && fps.isFinite && fps > 0 ? fps : 2,
      trackId: d['track_id'] is int ? d['track_id'] as int : null,
      ts: ts,
    );
  }
}

/// farms/{farm}/private/edge_lan: where the edge's camera is on the farm network (members only).
class EdgeLan {
  const EdgeLan(this.baseUrl, this.cameraToken, {this.zone = 1});

  final String baseUrl;
  final String cameraToken;
  final int zone;

  static EdgeLan? fromMap(Map<String, dynamic>? d) {
    final url = d?['base_url'];
    final token = d?['camera_token'];
    if (url is! String || token is! String || url.isEmpty || token.length < 16) return null;
    return EdgeLan(url, token, zone: d?['zone'] is int ? d!['zone'] as int : 1);
  }
}

/// The edge camera's own report (GET /zones/{z}/camera/status).
class CameraStatus {
  const CameraStatus({
    required this.online,
    required this.source,
    this.frameAge,
    this.visionStale,
    this.visionAge,
    this.quality,
    this.l3Mode,
    this.servedBy = 'edge',
  });

  /// "backup": the backup server is serving the camera, the farm box's edge is down.
  final String servedBy;
  bool get fromBackup => servedBy == 'backup';
  final bool online;
  final String source;
  final double? frameAge;
  final bool? visionStale;
  final double? visionAge;
  final ImageQuality? quality;
  final String? l3Mode;

  factory CameraStatus.fromMap(Map<String, dynamic> d) {
    final v = d['vision'];
    return CameraStatus(
      online: d['online'] == true,
      source: d['source'] as String? ?? '?',
      frameAge: _num(d['frame_age_s']),
      visionStale: v is Map ? v['stale'] as bool? : null,
      visionAge: v is Map ? _num(v['age_s']) : null,
      quality: v is Map ? ImageQuality.from(v['image_quality']) : null,
      l3Mode: d['l3_mode'] as String?,
      servedBy: d['served_by'] as String? ?? 'edge',
    );
  }
}
