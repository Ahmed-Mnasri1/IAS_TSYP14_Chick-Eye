import 'package:flutter/widgets.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:intl/intl.dart';

import '../models/band.dart';
import '../models/camera.dart';
import '../models/command_status.dart';
import '../models/decision_why.dart';
import '../models/farm_event.dart';
import '../models/weather.dart';
import '../models/zone_state.dart';
import 'app_localizations.dart';

export 'app_localizations.dart';

/// The languages of the app: English and Arabic (right to left).
const supportedLanguages = ['en', 'ar'];

/// English, for code that runs outside a widget (and the tests).
final AppLocalizations english = lookupAppLocalizations(const Locale('en'));

extension L10nContext on BuildContext {
  /// The app's texts. English when no localizations are installed (bare widget tests).
  AppLocalizations get l => AppLocalizations.of(this) ?? english;
}

var _dateDataLoaded = false;

/// Month names for every language intl knows. They ship with intl and load synchronously.
void _loadDateData() {
  if (_dateDataLoaded) return;
  initializeDateFormatting();
  _dateDataLoaded = true;
}

/// Eastern Arabic digits back to 0-9: the farm's numbers stay the same in both languages.
String westernDigits(String s) => s.replaceAllMapped(
    RegExp('[٠-٩۰-۹]'),
    (m) => '${(m[0]!.codeUnitAt(0) & 0xF) % 10}');

/// Texts that depend on the farm's data: alert types, states, durations, dates.
extension SpgTexts on AppLocalizations {
  bool get isArabic => localeName.startsWith('ar');

  /// A date or time in this language, always with 0-9 digits.
  String date(String pattern, DateTime t) {
    _loadDateData();
    return westernDigits(DateFormat(pattern, localeName).format(t.toLocal()));
  }

  String dateTime(DateTime t) => date('d MMM HH:mm', t);

  String ago(DateTime t, DateTime now) {
    final d = now.difference(t);
    if (d.inSeconds < 60) return justNow;
    if (d.inMinutes < 60) return minutesAgo(d.inMinutes);
    if (d.inHours < 24) return hoursAgo(d.inHours);
    return daysAgo(d.inDays);
  }

  /// 12 s, 4 min, 2 h 5 min.
  String duration(Duration d) {
    if (d.inSeconds < 1) return underASecond;
    if (d.inSeconds < 90) return durSeconds(d.inSeconds);
    if (d.inMinutes < 120) return durMinutes(d.inMinutes);
    final m = d.inMinutes % 60;
    return m == 0 ? durHours(d.inHours) : durJoin(durHours(d.inHours), durMinutes(m));
  }

  /// A gap between two steps of a timeline: seconds, then minutes and seconds, then hours and minutes.
  String gap(Duration d) {
    if (d.inSeconds < 60) return durSeconds(d.inSeconds);
    if (d.inMinutes < 60) {
      final s = d.inSeconds % 60;
      return s == 0 ? durMinutes(d.inMinutes) : durJoin(durMinutes(d.inMinutes), durSeconds(s));
    }
    return durJoin(durHours(d.inHours), durMinutes(d.inMinutes % 60));
  }

  String mode(String m) => switch (m) {
        'AUTO' => modeAuto,
        'MANUAL' => modeManual,
        'FALLBACK' => modeFallback,
        _ => isArabic ? modeUnknown : m,
      };

  String band(BandPosition p) => switch (p) {
        BandPosition.farBelow => bandFarBelow,
        BandPosition.below => bandBelow,
        BandPosition.inside => bandInside,
        BandPosition.above => bandAbove,
        BandPosition.farAbove => bandFarAbove,
      };

  String priority(String p) => switch (p) {
        'critical' => priorityCritical,
        'high' => priorityHigh,
        'medium' => priorityMedium,
        _ => priorityLow,
      };

  /// The alert's title as a farmer reads it.
  String headline(FarmEvent e) => e.type == 'health_alert'
      ? switch (e.alertType) {
          'inactive' => evChickInactive,
          'isolated' => evChickIsolated,
          'huddling' => evFlockHuddling,
          'lame' => evChickLame,
          'fallen' => evChickFallen,
          _ => evHealthAlert,
        }
      : alarmName(e.type);

  /// An alarm or event code (fan_stopped...) in words.
  String alarmName(String type) => switch (type) {
        'fan_stopped' => evFanStopped,
        'fan_stuck_on' => evFanStuckOn,
        'power_loss' => evPowerLoss,
        'battery_low' => evBatteryLow,
        'battery_critical' => evBatteryCritical,
        'sensor_failure' => evSensorFailure,
        'sensor_degraded' => evSensorDegraded,
        'heat_emergency' => evHeatEmergency,
        'cold_emergency' => evColdEmergency,
        'heat_stress' => evHeatStress,
        'cold_stress' => evColdStress,
        'high_humidity' => evHighHumidity,
        'low_humidity' => evLowHumidity,
        'edge_silent' => evEdgeSilent,
        'sms_unavailable' => evSmsUnavailable,
        'fallback_mode' => evFallbackMode,
        'manual_override' => evManualOverride,
        'health_alert' => evHealthAlert,
        'behaviour_not_climate' => evBehaviourNotClimate,
        'camera_blocked' => evCameraBlocked,
        'internet_lost' => evInternetLost,
        _ when isArabic || type.isEmpty => evOther,
        _ => type[0].toUpperCase() + type.substring(1).replaceAll('_', ' '),
      };

  /// What the alert means and what to do, from its type.
  String advice(String type) => switch (type) {
        'fan_stopped' => advFanStopped,
        'fan_stuck_on' => advFanStuckOn,
        'power_loss' => advPowerLoss,
        'battery_low' => advBatteryLow,
        'battery_critical' => advBatteryCritical,
        'sensor_failure' => advSensorFailure,
        'sensor_degraded' => advSensorDegraded,
        'heat_emergency' => advHeatEmergency,
        'cold_emergency' => advColdEmergency,
        'heat_stress' => advHeatStress,
        'cold_stress' => advColdStress,
        'high_humidity' => advHighHumidity,
        'low_humidity' => advLowHumidity,
        'edge_silent' => advEdgeSilent,
        'sms_unavailable' => advSmsUnavailable,
        'fallback_mode' => advFallbackMode,
        'manual_override' => advManualOverride,
        'health_alert' => advHealthAlert,
        'behaviour_not_climate' => advBehaviourNotClimate,
        'camera_blocked' => advCameraBlocked,
        'internet_lost' => advInternetLost,
        _ => advOther,
      };

  /// The farm box writes its diagnosis in English, with the figures. Other languages get the
  /// meaning of the alert type instead.
  String diagnosis(FarmEvent e) => !isArabic && e.diagnosis.isNotEmpty ? e.diagnosis : advice(e.type);

  String eventStatus(FarmEvent e) => switch (e.state) {
        'ACTIVE_UNACK' => statusActive,
        'ACTIVE_ACK' => statusAcked,
        'RTN_UNACK' => statusClearedNotAcked,
        _ => statusCleared,
      };

  String stepTitle(TimelineStep s) => switch (s.kind) {
        'onset' => stepOnset,
        'detected' => stepDetected,
        'alerted' => stepAlerted,
        'delivered' => stepDelivered,
        'action' => _action(s.action ?? ''),
        'acked' => stepAcked,
        'verdict' => s.confirmed ? stepConfirmed : stepFalseAlarm,
        'cleared' => stepCleared,
        'recovered' => stepRecovered,
        _ => s.kind,
      };

  String stepDetail(TimelineStep s) => switch (s.kind) {
        'onset' => stepOnsetDetail,
        'detected' => switch (s.source) {
            'controller' => bySafetyController,
            'vision' => byCamera,
            'agent' => byAgent,
            'farmer' => byFarmer,
            _ => onTheFarm,
          },
        'alerted' => stepAlertedDetail,
        'delivered' => s.after == null ? deliveredDetail : deliveredAfter(duration(s.after!)),
        // the reason is the farm box's own words, in English
        'action' => isArabic ? '' : _sentence(s.reason ?? ''),
        'acked' => s.who == null ? byTheFarmer : _by(s.who!),
        'verdict' => s.who == null ? feedbackImproves : _by(s.who!),
        'cleared' => stepClearedDetail,
        'recovered' => s.after == null ? recoveredPlain : recoveredAfter(duration(s.after!)),
        _ => '',
      };

  /// The demo acknowledges as "you"; a real record names the person.
  String _by(String who) => who == 'you' ? byYou : byWho(who);

  /// An action logged by the farm box. English keeps its words; Arabic names the known kinds.
  String _action(String a) {
    if (!isArabic) return _sentence(a);
    final stage = RegExp(r'fan stage (\d+).*?\((\d+) ?%\)').firstMatch(a);
    if (stage != null) return actionFanStage(stage[1]!, stage[2]!);
    final low = a.toLowerCase();
    if (low.contains('sms')) return actionSms;
    if (low.contains('minimum ventilation')) return actionMinVent;
    if (low.contains('turning again')) return actionFanBack;
    return actionOther;
  }

  static String _sentence(String s) =>
      s.isEmpty ? s : s[0].toUpperCase() + s.substring(1).replaceAll('_', ' ');

  String command(CommandStatus c) => switch (c.status) {
        'pending' => cmdPending,
        'sent' => cmdSent,
        'applied' => cmdApplied,
        'clamped' => cmdClamped('${c.fanPct}'),
        'unconfirmed' => cmdUnconfirmed,
        'expired' => cmdExpired,
        'rejected' => cmdRejected(c.reason ?? noReasonGiven),
        _ => c.status,
      };

  String quality(ImageQuality q) => q.ok
      ? qualityGood
      : switch (q.reason) {
          'dark' => qualityDark,
          'lighting_event' => qualityLighting,
          'blur' => qualityBlur,
          _ => qualityBad,
        };

  /// Why the fan is where it is. English shows the climate agent's own explanation; Arabic
  /// says the same from the figures (felt temperature against the age band).
  String? climateExplanation(ZoneState s) {
    if (!isArabic) return s.explanation;
    final felt = s.feltC ?? s.tAirC;
    if (felt == null) return null;
    final f = felt.toStringAsFixed(1), lo = s.bandLow.toStringAsFixed(1), hi = s.bandHigh.toStringAsFixed(1);
    if (felt < s.bandLow) return climateCold(f, lo, hi);
    if (felt > s.bandHigh) return climateHot(f, lo, hi);
    return climateOk(f, lo, hi);
  }

  /// One short sentence for "Why?": the fan output, the temperature, the limit it was compared
  /// with and the rule, e.g. "60 % because 29.4 °C > band max 27.1 °C (age 12 d)".
  String whySentence(DecisionWhy w) {
    String f1(double? v) => v == null ? '--' : v.toStringAsFixed(1);
    String f0(double? v) => v == null ? '--' : v.toStringAsFixed(0);
    final pct = f0(w.fanPct), t = f1(w.shownC), lo = f1(w.bandLow), hi = f1(w.bandHigh), age = f0(w.ageDays);
    final above = w.shownC != null && w.bandHigh != null && w.shownC! > w.bandHigh!;
    final text = switch (w.rule) {
      'NO_VALID_SENSOR' => whyNoSensor,
      'COLD_MIN_VENT' => whyCold(pct, t, lo, age),
      'L3_BEHAVIOUR' => whyBehaviour(pct, t, age),
      'DWELL_HOLD' => whyDwell(pct, '${((w.dwellS ?? 60) / 60).ceil()}', t),
      'L2_PREDICTED_RISE' => whyRise(pct, t, age),
      'L2_PREDICTED_FALL' => whyFall(pct, t, age),
      'FELT_T_ABOVE_THRESHOLD' when above || w.thresholdC == null => whyAboveBand(pct, t, hi, age),
      'FELT_T_ABOVE_THRESHOLD' => whyAboveThreshold(pct, t, f1(w.thresholdC), lo, hi, age),
      'FELT_T_BELOW_THRESHOLD' when w.thresholdC != null => whyBelow(pct, t, f1(w.thresholdC), age),
      'HUMIDITY_EXTRA_VENT' => whyHumid(pct, f0(w.rhPct), f0(w.rhMaxPct), age),
      'IN_BAND_HOLD' => whyInBand(pct, t, lo, hi, age),
      _ => whyHold(pct, t, lo, hi, age),
    };
    return w.manual ? '${text.endsWith('.') ? text : '$text.'} $whyManual' : text;
  }

  /// The felt temperature, explained once under the sentence (null when it equals the air).
  String? whyFeltNote(DecisionWhy w) => w.feltC == null || w.tAirC == null
      ? null
      : whyFeltNoteText(w.tAirC!.toStringAsFixed(1), w.rhPct?.toStringAsFixed(0) ?? '--');

  /// Tomorrow's advisory in words, or that there is none.
  String weatherAdvice(WeatherInfo w) {
    String f0(double? v) => v == null ? '--' : v.toStringAsFixed(0);
    if (!w.hasForecast) return weatherNoData;
    final parts = [
      if (w.advisories.contains('heat')) weatherHeat(f0(w.tMax)),
      if (w.advisories.contains('cold')) weatherCold(f0(w.tMin)),
    ];
    return parts.isEmpty ? weatherNoWarning : parts.join(' ');
  }

  String sensors(String status) => switch (status) {
        'ok' => sensorsOk,
        'degraded' => sensorsDegraded,
        'failed' => sensorsFailed,
        _ => sensorsUnknown,
      };
}
