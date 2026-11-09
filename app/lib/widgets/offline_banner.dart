import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../services/link_status.dart';
import '../theme/app_theme.dart';

String formatLocal(DateTime t) => DateFormat('d MMM HH:mm').format(t.toLocal());

/// How long ago, in a farmer's words.
String timeSince(DateTime t, DateTime now) {
  final d = now.difference(t);
  if (d.inSeconds < 60) return 'just now';
  if (d.inMinutes < 60) return '${d.inMinutes} min ago';
  if (d.inHours < 24) return '${d.inHours} h ago';
  return d.inDays == 1 ? '1 day ago' : '${d.inDays} days ago';
}

class OfflineBanner extends StatelessWidget {
  const OfflineBanner({super.key, required this.link});

  final LinkStatus link;

  String? get _text {
    final since = link.since == null ? null : formatLocal(link.since!);
    return switch (link.kind) {
      LinkKind.online || LinkKind.loading => null,
      LinkKind.phoneOffline => since == null
          ? 'No connection on this phone. Commands are disabled.'
          : 'No connection on this phone. Last data from $since. Commands are disabled.',
      LinkKind.farmOffline => since == null
          ? 'No data from the farm yet. Commands are disabled.'
          : 'Farm offline since $since. The fan keeps running on its own. Commands are disabled.',
    };
  }

  @override
  Widget build(BuildContext context) {
    final text = _text;
    final tone = context.status.tone(Severity.critical);
    final content = text == null
        ? const SizedBox(width: double.infinity)
        : Semantics(
            liveRegion: true,
            child: Container(
              key: const Key('offline_banner'),
              width: double.infinity,
              color: tone.container,
              padding: const EdgeInsets.symmetric(horizontal: Insets.l, vertical: Insets.m),
              child: Row(
                children: [
                  Icon(
                    link.kind == LinkKind.phoneOffline ? Icons.wifi_off : Icons.cloud_off,
                    color: tone.onContainer,
                  ),
                  const SizedBox(width: Insets.m),
                  Expanded(
                    child: Text(text,
                        style: TextStyle(color: tone.onContainer, fontWeight: FontWeight.w600)),
                  ),
                ],
              ),
            ),
          );
    // AnimatedSize cannot run with a zero duration
    if (context.reduceMotion) return content;
    return AnimatedSize(
      duration: const Duration(milliseconds: 250),
      curve: Curves.easeOut,
      alignment: Alignment.topCenter,
      child: content,
    );
  }
}
