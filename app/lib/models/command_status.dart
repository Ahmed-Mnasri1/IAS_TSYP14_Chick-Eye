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

  /// Its words: AppLocalizations.command.
  bool get isFinal => status != 'pending' && status != 'sent';
}
