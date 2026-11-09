import '../models/zone_state.dart';

enum LinkKind { loading, online, phoneOffline, farmOffline }

/// Whether the data on screen is live. Commands are allowed only when it is: a command sent
/// without a live view of the farm could move the fan blindly.
class LinkStatus {
  const LinkStatus(this.kind, {this.since});

  final LinkKind kind;

  /// The last moment the farm was heard from, when known.
  final DateTime? since;

  bool get commandsAllowed => kind == LinkKind.online;

  static LinkStatus evaluate({
    required ZoneSnapshot? snapshot,
    required DateTime now,
    required Duration offlineAfter,
  }) {
    if (snapshot == null) return const LinkStatus(LinkKind.loading);
    final seen = snapshot.state?.edgeSeenAt;
    if (snapshot.fromCache) return LinkStatus(LinkKind.phoneOffline, since: seen);
    if (seen == null || now.difference(seen) > offlineAfter) {
      return LinkStatus(LinkKind.farmOffline, since: seen);
    }
    return LinkStatus(LinkKind.online, since: seen);
  }
}
