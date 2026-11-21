import 'package:flutter/material.dart';

import '../l10n/l10n.dart';
import '../services/link_status.dart';
import '../theme/app_theme.dart';

/// Day, month and time, in the app's language (English by default).
String formatLocal(DateTime t, [AppLocalizations? l]) => (l ?? english).dateTime(t);

/// How long ago, in a farmer's words.
String timeSince(DateTime t, DateTime now, [AppLocalizations? l]) => (l ?? english).ago(t, now);

class OfflineBanner extends StatelessWidget {
  const OfflineBanner({super.key, required this.link});

  final LinkStatus link;

  String? _text(AppLocalizations l) {
    final since = link.since == null ? null : l.dateTime(link.since!);
    return switch (link.kind) {
      LinkKind.online || LinkKind.loading => null,
      LinkKind.phoneOffline => since == null ? l.phoneOffline : l.phoneOfflineSince(since),
      LinkKind.farmOffline => since == null ? l.farmNoData : l.farmOfflineSince(since),
    };
  }

  @override
  Widget build(BuildContext context) {
    final text = _text(context.l);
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
