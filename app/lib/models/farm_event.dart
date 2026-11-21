import 'zone_state.dart' show parseTime;

/// One step of an event's story, for the timeline view. Its words come from
/// AppLocalizations.stepTitle and stepDetail, in the app's language.
class TimelineStep {
  const TimelineStep(this.at, this.kind,
      {this.source, this.after, this.action, this.reason, this.who, this.confirmed = false});

  final DateTime at;

  /// onset, detected, alerted, delivered, action, acked, verdict, cleared, recovered
  final String kind;

  /// detected: controller, vision, agent or farmer.
  final String? source;

  /// delivered: since the alert; recovered: since the problem began.
  final Duration? after;

  /// action: the farm box's own words.
  final String? action;
  final String? reason;

  /// acked or verdict: who did it.
  final String? who;

  /// verdict: confirmed (true) or a false alarm.
  final bool confirmed;
}

/// farms/{farm}/events/{id}: the shared event record (shared/schemas/event.schema.json).
class FarmEvent {
  const FarmEvent({
    required this.id,
    required this.type,
    required this.priority,
    required this.state,
    required this.detectedAt,
    required this.alertedAt,
    required this.deliveredAt,
    required this.diagnosis,
    required this.verdict,
    this.onsetAt,
    this.birdBox,
    this.frameWh,
    this.trackId,
    this.confidence,
    this.clipUrl,
    this.snapshotUrl,
    this.source,
    this.ackedAt,
    this.ackedBy,
    this.clearedAt,
    this.actions = const [],
    this.outcome = 'pending',
    this.recoveredAt,
    this.verdictBy,
    this.verdictAt,
    this.occurrences = 1,
    this.alertType,
  });

  final DateTime? onsetAt;

  /// When the problem began; the detection time if the onset is unknown.
  DateTime? get startedAt => onsetAt ?? detectedAt;

  final String id;
  final String type;
  final String priority;
  final String state;
  final DateTime? detectedAt;
  final DateTime? alertedAt;
  final DateTime? deliveredAt;
  final String diagnosis;

  /// none, confirmed or rejected (older records: confirm or reject).
  final String verdict;
  final List<double>? birdBox;
  final List<double>? frameWh;
  final int? trackId;
  final double? confidence;
  final String? clipUrl;
  final String? snapshotUrl;
  final String? source;
  final DateTime? ackedAt;
  final String? ackedBy;
  final DateTime? clearedAt;
  final List<({DateTime at, String action, String reason})> actions;
  final String outcome;
  final DateTime? recoveredAt;
  final String? verdictBy;
  final DateTime? verdictAt;
  final int occurrences;

  /// For a vision health alert: inactive, lame, isolated...
  final String? alertType;

  bool get confirmed => verdict == 'confirmed' || verdict == 'confirm';
  bool get rejected => verdict == 'rejected' || verdict == 'reject';
  bool get isVision => type == 'health_alert';

  factory FarmEvent.fromMap(String id, Map<String, dynamic> d) {
    final diagnosis = d['diagnosis'];
    final verdict = d['verdict'];
    final observed = d['observed'];
    final media = d['media'];
    final outcome = d['outcome'];
    final rawBirdBox = observed is Map ? observed['bird_box'] : null;
    final rawFrameWh = observed is Map ? observed['frame_wh'] : null;
    final rawTrackId = observed is Map ? observed['track_id'] : null;
    final rawConfidence = observed is Map ? observed['confidence'] : null;
    final rawClipUrl = media is Map ? media['clip_url'] : null;
    final rawSnapshotUrl = media is Map ? media['snapshot_url'] : null;
    return FarmEvent(
      id: id,
      type: d['type'] as String? ?? '?',
      priority: d['priority'] as String? ?? 'low',
      state: d['state'] as String? ?? 'CLOSED',
      detectedAt: parseTime(d['detected_at']),
      alertedAt: parseTime(d['alerted_at']),
      deliveredAt: parseTime(d['delivered_at']),
      diagnosis: diagnosis is Map ? diagnosis['text'] as String? ?? '' : '',
      verdict: verdict is Map ? verdict['value'] as String? ?? 'none' : 'none',
      verdictBy: verdict is Map ? verdict['by'] as String? : null,
      verdictAt: verdict is Map ? parseTime(verdict['at']) : null,
      onsetAt: parseTime(d['onset_at']),
      source: d['source'] as String?,
      ackedAt: parseTime(d['acked_at']),
      ackedBy: d['acked_by'] as String?,
      clearedAt: parseTime(d['cleared_at']),
      actions: [
        if (d['actions'] is List)
          for (final a in d['actions'] as List)
            if (a is Map && parseTime(a['ts']) != null)
              (
                at: parseTime(a['ts'])!,
                action: a['action'] as String? ?? '',
                reason: a['reason'] as String? ?? '',
              ),
      ],
      outcome: outcome is Map ? outcome['status'] as String? ?? 'pending' : 'pending',
      recoveredAt: outcome is Map ? parseTime(outcome['recovered_at']) : null,
      occurrences: d['occurrences'] is int ? d['occurrences'] as int : 1,
      alertType: observed is Map ? observed['alert_type'] as String? : null,
      birdBox: rawBirdBox is List
          ? rawBirdBox.whereType<num>().map((v) => v.toDouble()).toList()
          : null,
      frameWh: rawFrameWh is List
          ? rawFrameWh.whereType<num>().map((v) => v.toDouble()).toList()
          : null,
      trackId: rawTrackId is int ? rawTrackId : null,
      confidence: rawConfidence is num ? rawConfidence.toDouble() : null,
      clipUrl: rawClipUrl is String && rawClipUrl.isNotEmpty ? rawClipUrl : null,
      snapshotUrl: rawSnapshotUrl is String && rawSnapshotUrl.isNotEmpty
          ? rawSnapshotUrl
          : null,
    );
  }

  String get title => type.replaceAll('_', ' ');

  bool get needsAck => state == 'ACTIVE_UNACK' || state == 'RTN_UNACK';

  bool get isActive => state == 'ACTIVE_UNACK' || state == 'ACTIVE_ACK';

  /// Everything that happened to this event, oldest first.
  List<TimelineStep> get timeline {
    final steps = <TimelineStep>[
      if (onsetAt != null && detectedAt != null && onsetAt!.isBefore(detectedAt!))
        TimelineStep(onsetAt!, 'onset'),
      if (detectedAt != null) TimelineStep(detectedAt!, 'detected', source: source),
      if (alertedAt != null) TimelineStep(alertedAt!, 'alerted'),
      if (deliveredAt != null)
        TimelineStep(deliveredAt!, 'delivered',
            after: alertedAt == null ? null : deliveredAt!.difference(alertedAt!)),
      for (final a in actions) TimelineStep(a.at, 'action', action: a.action, reason: a.reason),
      if (ackedAt != null) TimelineStep(ackedAt!, 'acked', who: ackedBy),
      if (verdictAt != null && verdict != 'none')
        TimelineStep(verdictAt!, 'verdict', confirmed: confirmed, who: verdictBy),
      if (clearedAt != null) TimelineStep(clearedAt!, 'cleared'),
      if (recoveredAt != null && outcome == 'recovered')
        TimelineStep(recoveredAt!, 'recovered',
            after: startedAt == null ? null : recoveredAt!.difference(startedAt!)),
    ];
    steps.sort((a, b) => a.at.compareTo(b.at));
    return steps;
  }
}
