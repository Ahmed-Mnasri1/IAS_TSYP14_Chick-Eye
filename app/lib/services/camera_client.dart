import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';
import 'dart:ui' show Size;

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:http/http.dart' as http;

import '../models/camera.dart';
import '../models/zone_state.dart' show parseTime;

/// One part of a multipart/x-mixed-replace stream.
class MjpegPart {
  const MjpegPart(this.headers, this.body);

  /// Header names in lower case.
  final Map<String, String> headers;
  final Uint8List body;
}

/// Splits an MJPEG stream into parts. Feed it the bytes as they arrive; each part needs a
/// Content-Length header (the edge API always sends one).
class MjpegParser {
  MjpegParser(String boundary) : _marker = ascii.encode('--$boundary');

  final List<int> _marker;
  final BytesBuilder _buf = BytesBuilder(copy: false);
  Uint8List _data = Uint8List(0);

  List<MjpegPart> add(List<int> chunk) {
    _buf.add(_data);
    _buf.add(chunk);
    _data = _buf.takeBytes();
    final parts = <MjpegPart>[];
    while (true) {
      final start = _indexOf(_data, _marker, 0);
      if (start < 0) {
        // keep a tail in case the marker is split across chunks
        if (_data.length > _marker.length) _data = Uint8List.sublistView(_data, _data.length - _marker.length);
        return parts;
      }
      final headEnd = _indexOf(_data, const [13, 10, 13, 10], start);
      if (headEnd < 0) {
        _data = Uint8List.sublistView(_data, start);
        return parts;
      }
      final lines = latin1.decode(_data.sublist(start + _marker.length, headEnd)).split('\r\n');
      final headers = <String, String>{
        for (final l in lines)
          if (l.contains(':')) l.substring(0, l.indexOf(':')).trim().toLowerCase(): l.substring(l.indexOf(':') + 1).trim(),
      };
      final length = int.tryParse(headers['content-length'] ?? '');
      final bodyStart = headEnd + 4;
      if (length == null) {
        _data = Uint8List.sublistView(_data, bodyStart);   // unusable part: skip it
        continue;
      }
      if (_data.length < bodyStart + length) {
        _data = Uint8List.sublistView(_data, start);
        return parts;
      }
      parts.add(MjpegPart(headers, Uint8List.fromList(_data.sublist(bodyStart, bodyStart + length))));
      _data = Uint8List.sublistView(_data, bodyStart + length);
    }
  }

  static int _indexOf(Uint8List data, List<int> pattern, int from) {
    outer:
    for (var i = from; i <= data.length - pattern.length; i++) {
      for (var j = 0; j < pattern.length; j++) {
        if (data[i + j] != pattern[j]) continue outer;
      }
      return i;
    }
    return -1;
  }
}

/// A frame from the edge's headers: X-SPG-Ts, X-SPG-Frame (w,h), X-SPG-Detections (JSON).
CameraFrame frameFromPart(Map<String, String> headers, Uint8List jpeg, {DateTime? fallbackTs}) {
  final wh = (headers['x-spg-frame'] ?? '').split(',').map(double.tryParse).toList();
  Object? dets;
  try {
    dets = jsonDecode(headers['x-spg-detections'] ?? '[]');
  } on FormatException {
    dets = const [];
  }
  return CameraFrame(
    ts: parseTime(headers['x-spg-ts']) ?? fallbackTs ?? DateTime.now().toUtc(),
    size: wh.length == 2 && wh[0] != null && wh[1] != null ? Size(wh[0]!, wh[1]!) : const Size(640, 480),
    detections: Detection.listFrom(dets),
    jpeg: jpeg,
    boxesFrom: headers['x-spg-boxes-from'],
  );
}

/// The edge's camera on the farm network (backend/edge_api/camera.py). Uses the read-only camera
/// token, never the API token.
class CameraClient {
  CameraClient(this.lan, {http.Client? client, this.timeout = const Duration(seconds: 2)})
      : _http = client ?? http.Client();

  final EdgeLan lan;
  final http.Client _http;
  final Duration timeout;

  Uri _uri(String leaf, [Map<String, String> q = const {}]) =>
      Uri.parse('${lan.baseUrl}/zones/${lan.zone}/camera/$leaf').replace(queryParameters: {...q, 'token': lan.cameraToken});

  Map<String, String> get _auth => {'Authorization': 'Bearer ${lan.cameraToken}'};

  /// Null when the edge cannot be reached: the phone is not on the farm network.
  Future<CameraStatus?> status() async {
    try {
      final r = await _http.get(_uri('status'), headers: _auth).timeout(timeout);
      if (r.statusCode != 200) return null;
      return CameraStatus.fromMap(jsonDecode(r.body) as Map<String, dynamic>);
    } on Exception {
      return null;
    }
  }

  Future<AlertMedia?> media(String eventId) async {
    try {
      final r = await _http.get(_uri('media/$eventId'), headers: _auth).timeout(timeout * 3);
      if (r.statusCode != 200) return null;
      return AlertMedia.fromMap(jsonDecode(r.body) as Map<String, dynamic>,
          decode: (v) => v is String ? base64Decode(v) : bytesOf(v));
    } on Exception {
      return null;
    }
  }

  /// Live frames: the MJPEG stream, or frame by frame in a browser (which cannot stream it).
  Stream<CameraFrame> frames({Duration webPoll = const Duration(milliseconds: 300)}) =>
      kIsWeb ? _poll(webPoll) : _stream();

  Stream<CameraFrame> _stream() async* {
    final req = http.Request('GET', _uri('stream.mjpg'))..headers.addAll(_auth);
    final res = await _http.send(req).timeout(timeout);
    if (res.statusCode != 200) throw http.ClientException('camera answered ${res.statusCode}');
    final type = res.headers['content-type'] ?? '';
    final boundary = RegExp(r'boundary=([^;]+)').firstMatch(type)?.group(1) ?? 'spgframe';
    final parser = MjpegParser(boundary);
    await for (final chunk in res.stream) {
      for (final p in parser.add(chunk)) {
        yield frameFromPart(p.headers, p.body);
      }
    }
  }

  Stream<CameraFrame> _poll(Duration every) async* {
    while (true) {
      final r = await _http.get(_uri('frame.jpg'), headers: _auth).timeout(timeout);
      if (r.statusCode != 200) throw http.ClientException('camera answered ${r.statusCode}');
      yield frameFromPart(r.headers, r.bodyBytes);
      await Future<void>.delayed(every);
    }
  }

  void close() => _http.close();
}
