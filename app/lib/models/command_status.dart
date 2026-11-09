/// The status the bridge writes back on farms/{farm}/commands/{id}.
class CommandStatus {
  const CommandStatus(this.status, {this.reason, this.fanPct});

  final String status;
  final String? reason;
  final num? fanPct;

  factory CommandStatus.fromMap(Map<String, dynamic> d) => CommandStatus(
        d['status'] as String? ?? 'pending',
        reason: d['reason'] as String?,
        fanPct: d['fan_pct'] as num?,
      );

  bool get isFinal => status != 'pending' && status != 'sent';

  String get label => switch (status) {
        'pending' => 'Sending to the farm…',
        'sent' => 'Sent, waiting for the controller…',
        'applied' => 'Applied',
        'clamped' => 'Applied, but safety limited the fan to $fanPct %',
        'unconfirmed' => 'Sent, but the controller did not confirm it',
        'expired' => 'Expired before reaching the farm. Not applied.',
        'rejected' => 'Rejected: ${reason ?? 'no reason given'}',
        _ => status,
      };
}
