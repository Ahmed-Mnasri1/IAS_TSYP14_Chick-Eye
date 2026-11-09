import 'zone_state.dart' show parseTime;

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
  });

  final DateTime? onsetAt;

  /// When the problem began; the detection time if the onset is unknown.
  DateTime? get startedAt => onsetAt ?? detectedAt;

  String get statusLabel => switch (state) {
        'ACTIVE_UNACK' => 'Active',
        'ACTIVE_ACK' => 'Acknowledged',
        'RTN_UNACK' => 'Cleared, not acknowledged',
        _ => 'Cleared',
      };

  final String id;
  final String type;
  final String priority;
  final String state;
  final DateTime? detectedAt;
  final DateTime? alertedAt;
  final DateTime? deliveredAt;
  final String diagnosis;
  final String verdict;

  factory FarmEvent.fromMap(String id, Map<String, dynamic> d) {
    final diagnosis = d['diagnosis'];
    final verdict = d['verdict'];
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
      onsetAt: parseTime(d['onset_at']),
    );
  }

  String get title => type.replaceAll('_', ' ');

  bool get needsAck => state == 'ACTIVE_UNACK' || state == 'RTN_UNACK';

  bool get isActive => state == 'ACTIVE_UNACK' || state == 'ACTIVE_ACK';
}
