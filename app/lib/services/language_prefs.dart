import 'dart:ui' show Locale;

import 'package:shared_preferences/shared_preferences.dart';

import '../l10n/l10n.dart';

/// The language the farmer chose in the menu, kept on this phone.
class LanguagePrefs {
  static const _key = 'language';

  /// The saved choice, or null when the farmer never chose (or the storage is unavailable).
  static Future<String?> load() async {
    try {
      final v = (await SharedPreferences.getInstance()).getString(_key);
      return supportedLanguages.contains(v) ? v : null;
    } on Exception {
      return null;
    }
  }

  static Future<void> save(String language) async {
    try {
      await (await SharedPreferences.getInstance()).setString(_key, language);
    } on Exception {
      // the choice then lasts until the app closes
    }
  }

  /// The saved choice; otherwise Arabic on a phone set to Arabic, English on any other.
  static String initial(String? saved, Locale device) =>
      saved ?? (device.languageCode == 'ar' ? 'ar' : 'en');
}
