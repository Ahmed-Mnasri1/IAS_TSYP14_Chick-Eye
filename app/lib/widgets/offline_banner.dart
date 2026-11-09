import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../services/link_status.dart';

String formatLocal(DateTime t) => DateFormat('d MMM HH:mm').format(t.toLocal());

class OfflineBanner extends StatelessWidget {
  const OfflineBanner({super.key, required this.link});

  final LinkStatus link;

  @override
  Widget build(BuildContext context) {
    final since = link.since == null ? null : formatLocal(link.since!);
    final String? text = switch (link.kind) {
      LinkKind.online || LinkKind.loading => null,
      LinkKind.phoneOffline => since == null
          ? 'No connection on this phone. Commands are disabled.'
          : 'No connection on this phone. Last data from $since. Commands are disabled.',
      LinkKind.farmOffline => since == null
          ? 'No data from the farm yet. Commands are disabled.'
          : 'Farm offline since $since. The fan keeps running on its own. Commands are disabled.',
    };
    if (text == null) return const SizedBox.shrink();
    final colors = Theme.of(context).colorScheme;
    return Container(
      key: const Key('offline_banner'),
      width: double.infinity,
      color: colors.errorContainer,
      padding: const EdgeInsets.all(12),
      child: Text(text, style: TextStyle(color: colors.onErrorContainer)),
    );
  }
}
