import '../theme/app_theme.dart';

/// Where a temperature sits against the age-curve band.
enum BandPosition {
  farBelow(Severity.critical),
  below(Severity.warning),
  inside(Severity.ok),
  above(Severity.warning),
  farAbove(Severity.critical);

  const BandPosition(this.severity);

  /// Its words are in the app's languages: AppLocalizations.band.
  final Severity severity;
}

/// Within this much of the band it is a warning; further away it is critical.
const bandWarningWidthC = 1.5;

BandPosition classifyBand(double value, double low, double high) {
  if (value < low - bandWarningWidthC) return BandPosition.farBelow;
  if (value < low) return BandPosition.below;
  if (value <= high) return BandPosition.inside;
  if (value <= high + bandWarningWidthC) return BandPosition.above;
  return BandPosition.farAbove;
}
