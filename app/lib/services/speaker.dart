import 'package:flutter/foundation.dart';
import 'package:flutter_tts/flutter_tts.dart';

/// Reads a text aloud with the phone's own voice (no internet needed once the voice is
/// installed). An interface so that the tests need no phone.
abstract interface class Speaker {
  /// False when this phone has no voice for [language] (en or ar).
  Future<bool> speak(String text, String language);
  Future<void> stop();

  /// Called when the reading ends by itself.
  set onDone(VoidCallback? f);
}

class DeviceSpeaker implements Speaker {
  DeviceSpeaker() {
    _tts.setCompletionHandler(() => _onDone?.call());
    _tts.setCancelHandler(() => _onDone?.call());
    _tts.setErrorHandler((_) => _onDone?.call());
  }

  final FlutterTts _tts = FlutterTts();
  VoidCallback? _onDone;

  @override
  set onDone(VoidCallback? f) => _onDone = f;

  /// The first one the phone has: Arabic voices come under several regions.
  static const _locales = {
    'ar': ['ar-SA', 'ar-TN', 'ar-EG', 'ar'],
    'en': ['en-US', 'en-GB', 'en'],
  };

  @override
  Future<bool> speak(String text, String language) async {
    try {
      String? chosen;
      for (final locale in _locales[language] ?? [language]) {
        final ok = await _tts.isLanguageAvailable(locale);
        if (ok == true) {
          chosen = locale;
          break;
        }
      }
      if (chosen == null) return false;
      await _tts.setLanguage(chosen);
      await _tts.setSpeechRate(kIsWeb ? 0.9 : 0.45);
      await _tts.speak(text);
      return true;
    } on Exception catch (e) {
      debugPrint('read-aloud failed: $e');
      return false;
    }
  }

  @override
  Future<void> stop() async {
    try {
      await _tts.stop();
    } on Exception catch (e) {
      debugPrint('read-aloud stop failed: $e');
    }
  }
}
