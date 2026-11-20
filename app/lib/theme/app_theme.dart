import 'package:flutter/material.dart';

/// Spacing scale. Use these, not arbitrary values.
class Insets {
  static const xs = 4.0;
  static const s = 8.0;
  static const m = 12.0;
  static const l = 16.0;
  static const xl = 24.0;
  static const xxl = 32.0;
}

class Corners {
  static const chip = 10.0;
  static const control = 14.0;
  static const card = 18.0;
}

/// Comfortable with work gloves in the barn.
const minTouchTarget = 56.0;

enum Severity { ok, warning, critical, info, neutral }

class StatusTone {
  const StatusTone(this.color, this.container, this.onContainer);

  final Color color;
  final Color container;
  final Color onContainer;
}

/// The colours that carry meaning. They are always paired with an icon or a word.
@immutable
class SpgStatus extends ThemeExtension<SpgStatus> {
  const SpgStatus(this.tones);

  final Map<Severity, StatusTone> tones;

  StatusTone tone(Severity s) => tones[s]!;

  @override
  SpgStatus copyWith({Map<Severity, StatusTone>? tones}) =>
      SpgStatus(tones ?? this.tones);

  @override
  SpgStatus lerp(SpgStatus? other, double t) =>
      other == null || t < 0.5 ? this : other;
}

class SpgTheme {
  static const seed = Color(0xFF0F766E);

  static const lightStatus = SpgStatus({
    Severity.ok: StatusTone(Color(0xFF15803D), Color(0xFFDCFCE7), Color(0xFF14532D)),
    Severity.warning: StatusTone(Color(0xFFB45309), Color(0xFFFEF3C7), Color(0xFF78350F)),
    Severity.critical: StatusTone(Color(0xFFB91C1C), Color(0xFFFEE2E2), Color(0xFF7F1D1D)),
    Severity.info: StatusTone(Color(0xFF1D4ED8), Color(0xFFDBEAFE), Color(0xFF1E3A8A)),
    Severity.neutral: StatusTone(Color(0xFF52606D), Color(0xFFE6EBEF), Color(0xFF2F3B45)),
  });

  static const darkStatus = SpgStatus({
    Severity.ok: StatusTone(Color(0xFF4ADE80), Color(0xFF0F3D24), Color(0xFFBBF7D0)),
    Severity.warning: StatusTone(Color(0xFFFBBF24), Color(0xFF4A3207), Color(0xFFFDE68A)),
    Severity.critical: StatusTone(Color(0xFFF87171), Color(0xFF4C1616), Color(0xFFFECACA)),
    Severity.info: StatusTone(Color(0xFF60A5FA), Color(0xFF16305C), Color(0xFFBFDBFE)),
    Severity.neutral: StatusTone(Color(0xFF9AA7B2), Color(0xFF2A3339), Color(0xFFD5DDE3)),
  });

  static final light = _build(Brightness.light, lightStatus);
  static final dark = _build(Brightness.dark, darkStatus);

  /// Arabic: Tajawal, bundled like Manrope (whatever it lacks falls back to Manrope).
  static final lightArabic = _build(Brightness.light, lightStatus, font: arabicFont);
  static final darkArabic = _build(Brightness.dark, darkStatus, font: arabicFont);

  static const latinFont = 'Manrope';
  static const arabicFont = 'Tajawal';

  static ThemeData forLanguage(String language, Brightness brightness) => language == 'ar'
      ? (brightness == Brightness.dark ? darkArabic : lightArabic)
      : (brightness == Brightness.dark ? dark : light);

  static ThemeData _build(Brightness brightness, SpgStatus status, {String font = latinFont}) {
    final colors = ColorScheme.fromSeed(seedColor: seed, brightness: brightness);
    final fallback = font == latinFont ? null : const [latinFont];
    const button = RoundedRectangleBorder(
        borderRadius: BorderRadius.all(Radius.circular(Corners.control)));
    final buttonText = TextStyle(
        fontFamily: font, fontFamilyFallback: fallback, fontSize: 16, fontWeight: FontWeight.w700);
    const buttonSize = Size(minTouchTarget, minTouchTarget);
    return ThemeData(
      useMaterial3: true,
      colorScheme: colors,
      fontFamily: font,
      fontFamilyFallback: fallback,
      extensions: [status],
      scaffoldBackgroundColor: colors.surface,
      appBarTheme: AppBarTheme(
        backgroundColor: colors.surface,
        scrolledUnderElevation: 0,
        titleTextStyle: TextStyle(
            fontFamily: font,
            fontFamilyFallback: fallback,
            fontSize: 20,
            fontWeight: FontWeight.w800,
            color: colors.onSurface),
      ),
      cardTheme: CardThemeData(
        elevation: 0,
        margin: EdgeInsets.zero,
        clipBehavior: Clip.antiAlias,
        color: colors.surfaceContainerLow,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(Corners.card),
          side: BorderSide(color: colors.outlineVariant.withValues(alpha: 0.6)),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
            minimumSize: buttonSize, shape: button, textStyle: buttonText),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
            minimumSize: buttonSize, shape: button, textStyle: buttonText),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: colors.surfaceContainerLow,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(Corners.control),
          borderSide: BorderSide.none,
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        height: 76,
        backgroundColor: colors.surfaceContainer,
        indicatorColor: colors.primaryContainer,
        labelTextStyle: WidgetStatePropertyAll(TextStyle(
            fontFamily: font, fontFamilyFallback: fallback, fontSize: 13, fontWeight: FontWeight.w700)),
      ),
      sliderTheme: const SliderThemeData(trackHeight: 14),
      snackBarTheme: const SnackBarThemeData(behavior: SnackBarBehavior.floating),
    );
  }
}

extension SpgContext on BuildContext {
  SpgStatus get status =>
      Theme.of(this).extension<SpgStatus>() ?? SpgTheme.lightStatus;

  bool get reduceMotion => MediaQuery.maybeDisableAnimationsOf(this) ?? false;
}

/// Digits of equal width, so a changing reading does not shift the layout.
const tabularFigures = [FontFeature.tabularFigures()];
