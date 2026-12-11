// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'Smart Poultry Guardian';

  @override
  String get appTitleDemo => 'SPG · Demo farm';

  @override
  String get loginTagline => 'Climate, alerts and camera for your flock';

  @override
  String get email => 'Email';

  @override
  String get password => 'Password';

  @override
  String get showPassword => 'Show the password';

  @override
  String get hidePassword => 'Hide the password';

  @override
  String get signIn => 'Sign in';

  @override
  String get signInFailed => 'Sign-in failed. Check the email and password.';

  @override
  String get or => 'or';

  @override
  String get tryDemo => 'Try the demo farm';

  @override
  String get demoHint =>
      'A simulated day with a fan failure and a camera alert. No account, no real data.';

  @override
  String get language => 'Language';

  @override
  String get tabLive => 'Live';

  @override
  String get tabCamera => 'Camera';

  @override
  String get tabAlerts => 'Alerts';

  @override
  String get tabHistory => 'History';

  @override
  String get tabControl => 'Control';

  @override
  String get farmStatus => 'Farm status';

  @override
  String get more => 'More';

  @override
  String get themeSystem => 'Theme: like the phone';

  @override
  String get themeLight => 'Theme: light';

  @override
  String get themeDark => 'Theme: dark';

  @override
  String get demoStart => 'Demo mode (jury)';

  @override
  String get demoLeave => 'Leave the demo';

  @override
  String get backToSignIn => 'Back to sign-in';

  @override
  String get signOut => 'Sign out';

  @override
  String get demoBanner =>
      'Demo: a simulated day, 2 min per second. No real data.';

  @override
  String get leave => 'Leave';

  @override
  String get refreshFailed => 'Could not refresh. Check the connection.';

  @override
  String get sent => 'Sent';

  @override
  String get notSent => 'Not sent. Check the connection and try again.';

  @override
  String get loading => 'Loading';

  @override
  String get justNow => 'just now';

  @override
  String minutesAgo(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count min ago',
    );
    return '$_temp0';
  }

  @override
  String hoursAgo(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count h ago',
    );
    return '$_temp0';
  }

  @override
  String daysAgo(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count days ago',
      one: '1 day ago',
    );
    return '$_temp0';
  }

  @override
  String get underASecond => 'under a second';

  @override
  String durSeconds(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count s',
    );
    return '$_temp0';
  }

  @override
  String durMinutes(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count min',
    );
    return '$_temp0';
  }

  @override
  String durHours(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count h',
    );
    return '$_temp0';
  }

  @override
  String durJoin(String first, String second) {
    return '$first $second';
  }

  @override
  String get phoneOffline =>
      'No connection on this phone. Commands are disabled.';

  @override
  String phoneOfflineSince(String since) {
    return 'No connection on this phone. Last data from $since. Commands are disabled.';
  }

  @override
  String get farmNoData => 'No data from the farm yet. Commands are disabled.';

  @override
  String farmOfflineSince(String since) {
    return 'Farm offline since $since. The fan keeps running on its own. Commands are disabled.';
  }

  @override
  String get waitingFarmTitle => 'Waiting for the farm';

  @override
  String get waitingFarmMessage =>
      'Readings appear here as soon as the farm sends its first update.';

  @override
  String updatedAt(String time) {
    return 'Updated $time';
  }

  @override
  String get airTemperature => 'Air temperature';

  @override
  String get feltTemperature => 'Felt temperature';

  @override
  String get air => 'Air';

  @override
  String get humidity => 'Humidity';

  @override
  String get chickAge => 'Chick age';

  @override
  String dayN(String day) {
    return 'Day $day';
  }

  @override
  String get target => 'Target';

  @override
  String bandRange(String low, String high) {
    return 'Band $low to $high °C';
  }

  @override
  String alarmStrip(int count, String list) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count alarms',
      one: 'Alarm',
    );
    return '$_temp0: $list';
  }

  @override
  String get celsius => '°C';

  @override
  String get fan => 'Fan';

  @override
  String rpm(String value) {
    return '$value rpm';
  }

  @override
  String get running => 'Running';

  @override
  String get stopped => 'Stopped';

  @override
  String whyFan(String pct) {
    return 'Why the fan is at $pct %';
  }

  @override
  String get modeNoteFallback =>
      'The farm box is silent, so the controller on the farm runs a plain thermostat on its own.';

  @override
  String get modeNoteManual =>
      'The farmer set the fan by hand. It stays so until someone goes back to automatic.';

  @override
  String get agentNotDecided => 'The climate agent has not decided yet.';

  @override
  String askedApplied(String asked, String applied) {
    return 'Asked $asked %, applied $applied %.';
  }

  @override
  String climateCold(String felt, String low, String high) {
    return 'Felt temperature $felt °C, below the band of $low to $high °C: the fan stays low to keep the chicks warm.';
  }

  @override
  String climateOk(String felt, String low, String high) {
    return 'Felt temperature $felt °C, inside the band of $low to $high °C: the fan renews the air without cooling too much.';
  }

  @override
  String climateHot(String felt, String low, String high) {
    return 'Felt temperature $felt °C, above the band of $low to $high °C: the fan turns faster to cool the chicks.';
  }

  @override
  String get flockFromCamera => 'Flock, from the camera';

  @override
  String birdsSeen(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count birds seen',
      one: '1 bird seen',
    );
    return '$_temp0';
  }

  @override
  String activityPct(String pct) {
    return 'activity $pct %';
  }

  @override
  String get huddlingCold => 'huddling: they may be cold';

  @override
  String get wallsHot => 'at the walls: they may be hot';

  @override
  String get visionNoRecent => 'No recent analysis from the camera';

  @override
  String get visionPoorImage => 'The image is too poor to judge';

  @override
  String get visionMissingBirds => 'The camera does not see every bird';

  @override
  String get visionNoData => 'No camera data yet';

  @override
  String get mainsOk => 'Mains OK';

  @override
  String get mainsLost => 'Mains LOST';

  @override
  String batteryV(String volts) {
    return 'Battery $volts V';
  }

  @override
  String get sensorsOk => 'Sensors OK';

  @override
  String get sensorsDegraded => 'Sensors degraded';

  @override
  String get sensorsFailed => 'Sensors failed';

  @override
  String get sensorsUnknown => 'Sensors unknown';

  @override
  String get bandFarBelow => 'Far below band';

  @override
  String get bandBelow => 'Below band';

  @override
  String get bandInside => 'In band';

  @override
  String get bandAbove => 'Above band';

  @override
  String get bandFarAbove => 'Far above band';

  @override
  String get noReading => 'No reading';

  @override
  String get modeAuto => 'AUTO';

  @override
  String get modeManual => 'MANUAL';

  @override
  String get modeFallback => 'FALLBACK';

  @override
  String get modeUnknown => '?';

  @override
  String get safetyColdLockoutTitle => 'Cold lockout';

  @override
  String get safetyColdLockout =>
      'The air is too cold for the chicks, so the fan is held at minimum ventilation.';

  @override
  String get safetyHeatEmergencyTitle => 'Heat emergency';

  @override
  String get safetyHeatEmergency =>
      'The air is dangerously hot, so the fan is forced to full speed.';

  @override
  String get safetyMinVentTitle => 'Minimum ventilation';

  @override
  String get safetyMinVent =>
      'The chicks always need fresh air, so the fan cannot go lower at this age.';

  @override
  String get safetyMaxFanTitle => 'Draught limit';

  @override
  String get safetyMaxFan =>
      'Young chicks must not be in a strong draught, so the fan cannot go higher at this age.';

  @override
  String get safetySlewTitle => 'Changing gradually';

  @override
  String get safetySlew =>
      'The fan speed changes step by step, and is still on its way.';

  @override
  String get safetyNoSensorTitle => 'No valid sensor';

  @override
  String get safetyNoSensor =>
      'No temperature probe can be trusted, so the fan keeps its last speed.';

  @override
  String get safetyOtherTitle => 'Safety rule';

  @override
  String get safetyOther => 'A safety rule changed the fan speed.';

  @override
  String get flockBehaviour => 'Flock behaviour';

  @override
  String get cameraHealthAlerts => 'Health alerts from the camera';

  @override
  String activeCount(int count) {
    return '$count active';
  }

  @override
  String get noUnusualChicken =>
      'No chicken has looked unusual. When one does, its clip and a frame with it highlighted appear here, for you to confirm or reject. The app never names a disease.';

  @override
  String get imagesPrivate =>
      'Images are only for the members of this farm: they need your sign-in (Firestore rules) or the farm camera key on the farm network. They are never public.';

  @override
  String get cameraLive => 'Live';

  @override
  String get latestPhoto => 'Latest photo';

  @override
  String get hideBoxes => 'Hide the boxes';

  @override
  String get showBoxes => 'Show the boxes';

  @override
  String get cameraOffline => 'Camera offline';

  @override
  String get notOnFarmNetwork => 'Not on the farm network';

  @override
  String get cameraOfflineMessage =>
      'No image for a few seconds. The fan control does not depend on the camera.';

  @override
  String get notOnFarmNetworkMessage =>
      'Live video works on the farm Wi-Fi. Showing the latest photo instead.';

  @override
  String get demoPen => 'Demo pen';

  @override
  String get liveFromFarm => 'Live from the farm';

  @override
  String get boxesFromVision => 'boxes from the last vision message';

  @override
  String get noCameraPhoto => 'No camera photo yet';

  @override
  String get noCameraPhotoMessage =>
      'The farm sends a small photo every 5 minutes once the camera is connected, and one with every camera alert.';

  @override
  String get photoOfAlert => 'Photo of a camera alert';

  @override
  String get latestPhotoEvery5 => 'Latest photo, every 5 min';

  @override
  String birdsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count birds',
      one: '1 bird',
    );
    return '$_temp0';
  }

  @override
  String noNewPhoto(int minutes) {
    return 'No new photo for $minutes min: the camera or the farm box may be offline.';
  }

  @override
  String get liveNeedsFarmNetwork =>
      'Live video needs the farm network: the free cloud plan has no video streaming.';

  @override
  String get visionStale =>
      'Vision stale: no analysis for over 60 s. The behaviour figures are paused; the fan follows the temperature only.';

  @override
  String visionStaleAge(int seconds) {
    return 'Vision stale: no analysis for over 60 s ($seconds s). The behaviour figures are paused; the fan follows the temperature only.';
  }

  @override
  String qualityIgnored(String reason) {
    return '$reason. The behaviour figures are ignored until the image is good again.';
  }

  @override
  String get l3ActiveTip =>
      'The behaviour may move the fan by one stage, in C half-days only, and never alone.';

  @override
  String get l3ShadowTip =>
      'Shadow mode: the behaviour is logged and compared, it never moves the fan.';

  @override
  String get l3Active => 'L3 active';

  @override
  String get l3Shadow => 'L3 shadow';

  @override
  String get liveBadge => 'LIVE';

  @override
  String get liveBadgeDemo => 'LIVE · DEMO';

  @override
  String get liveBadgeBackup => 'LIVE · BACKUP SERVER';

  @override
  String get liveFromBackup =>
      'Live from the backup server: the farm box is down';

  @override
  String get tryAgain => 'Try again';

  @override
  String get behBirds => 'Birds seen';

  @override
  String get behBirdsCaption => 'by the camera';

  @override
  String get behActivity => 'Activity';

  @override
  String get behActivityCaption => 'how much they move';

  @override
  String get behHuddling => 'Huddling';

  @override
  String get behHuddlingCaption => 'high: they may be cold';

  @override
  String get behWalls => 'At the walls';

  @override
  String get behWallsCaption => 'high: they may be hot';

  @override
  String get behPanting => 'Panting';

  @override
  String get notMeasured => 'Not measured';

  @override
  String get pantingNotYet => 'the model cannot see it yet';

  @override
  String get shareOfBirds => 'share of birds';

  @override
  String get trendRising => 'rising';

  @override
  String get trendFalling => 'falling';

  @override
  String get trendSteady => 'steady';

  @override
  String birdN(String id) {
    return 'Bird #$id';
  }

  @override
  String percentSure(String pct) {
    return '$pct % sure';
  }

  @override
  String get statusConfirmed => 'Confirmed';

  @override
  String get statusFalseAlarm => 'False alarm';

  @override
  String get qualityGood => 'Image quality good';

  @override
  String get qualityDark => 'Too dark to see the birds';

  @override
  String get qualityLighting => 'Light changed suddenly';

  @override
  String get qualityBlur => 'Image blurred';

  @override
  String get qualityBad => 'Bad image quality';

  @override
  String get cameraImageOfPen => 'Camera image of the pen';

  @override
  String get pause => 'Pause';

  @override
  String get play => 'Play';

  @override
  String get playClip => 'Play the clip';

  @override
  String clipPosition(String at, String total) {
    return '$at / $total s';
  }

  @override
  String get filterActive => 'Needs you';

  @override
  String get filterAll => 'All';

  @override
  String get filterClimate => 'Climate';

  @override
  String get filterCamera => 'Camera';

  @override
  String get allClear => 'All clear';

  @override
  String get noAlertsYet =>
      'No alerts so far. You will be notified if something needs you.';

  @override
  String get nothingInList =>
      'Nothing in this list. Other alerts are under All.';

  @override
  String get priorityCritical => 'CRITICAL';

  @override
  String get priorityHigh => 'HIGH';

  @override
  String get priorityMedium => 'MEDIUM';

  @override
  String get priorityLow => 'LOW';

  @override
  String get statusActive => 'Active';

  @override
  String get statusAcked => 'Acknowledged';

  @override
  String get statusClearedNotAcked => 'Cleared, not acknowledged';

  @override
  String get statusCleared => 'Cleared';

  @override
  String get acknowledge => 'Acknowledge';

  @override
  String get confirm => 'Confirm';

  @override
  String get falseAlarm => 'False alarm';

  @override
  String get clipAndTimeline => 'Clip and timeline ›';

  @override
  String get timelineLink => 'Timeline ›';

  @override
  String get visionObservation => 'Vision observation';

  @override
  String birdTrack(String id) {
    return 'Bird track #$id';
  }

  @override
  String get detectionLocation => 'Detection location';

  @override
  String get positionOnly => 'Position only — no camera snapshot was attached.';

  @override
  String boxPx(String box) {
    return 'Box: $box px';
  }

  @override
  String get noClip => 'No short clip is attached to this alert.';

  @override
  String get previewClip => 'Preview short clip';

  @override
  String get demoClipDetails => 'Demo clip details';

  @override
  String get snapshotUnavailable => 'Snapshot unavailable';

  @override
  String get bird => 'Bird';

  @override
  String get healthAlertClip => 'Health alert clip';

  @override
  String get simulatorClip =>
      'This is a simulator-only clip reference. No video file is stored for this alert.';

  @override
  String get clipLoadFailed => 'Could not load the clip.';

  @override
  String get close => 'Close';

  @override
  String get evFanStopped => 'Fan stopped';

  @override
  String get advFanStopped =>
      'The fan is asked to turn but does not. Check its power and that nothing blocks it.';

  @override
  String get evFanStuckOn => 'Fan will not stop';

  @override
  String get advFanStuckOn =>
      'The fan keeps turning when it should stop. Check the fan wiring.';

  @override
  String get evPowerLoss => 'Power lost';

  @override
  String get advPowerLoss =>
      'The 12 V supply is lost. The farm runs on its battery: check the power.';

  @override
  String get evBatteryLow => 'Battery low';

  @override
  String get advBatteryLow => 'The battery is getting low. Recharge it soon.';

  @override
  String get evBatteryCritical => 'Battery nearly empty';

  @override
  String get advBatteryCritical =>
      'The battery is nearly empty. Recharge it now or the system will stop.';

  @override
  String get evSensorFailure => 'No temperature sensor';

  @override
  String get advSensorFailure =>
      'No temperature reading can be trusted. The fan keeps its last speed: check the sensors.';

  @override
  String get evSensorDegraded => 'A sensor disagrees';

  @override
  String get advSensorDegraded =>
      'The two sensors do not agree. The system uses the more reliable one: check them soon.';

  @override
  String get evHeatEmergency => 'Dangerously hot';

  @override
  String get advHeatEmergency =>
      'The air is dangerously hot for the chicks. The fan is at full speed: go to the pen now.';

  @override
  String get evColdEmergency => 'Dangerously cold';

  @override
  String get advColdEmergency =>
      'The air is dangerously cold for the chicks. The fan is at its minimum: check the heating now.';

  @override
  String get evHeatStress => 'Too warm for the chicks';

  @override
  String get advHeatStress =>
      'The pen is warmer than the chicks need. The fan turns faster.';

  @override
  String get evColdStress => 'Too cold for the chicks';

  @override
  String get advColdStress =>
      'The pen is colder than the chicks need. This system does not control the heating: check the heater.';

  @override
  String get evHighHumidity => 'Humidity high';

  @override
  String get advHighHumidity =>
      'The air is too humid. Check the litter and the drinkers.';

  @override
  String get evLowHumidity => 'Humidity low';

  @override
  String get advLowHumidity => 'The air is too dry for the chicks.';

  @override
  String get evEdgeSilent => 'Farm box silent';

  @override
  String get advEdgeSilent =>
      'The farm box sends nothing. The controller keeps the fan running on its own.';

  @override
  String get evSmsUnavailable => 'SMS cannot be sent';

  @override
  String get advSmsUnavailable =>
      'Alert SMS cannot be sent. Check the gateway phone and its credit.';

  @override
  String get evFallbackMode => 'Backup thermostat in charge';

  @override
  String get advFallbackMode =>
      'The controller runs a simple thermostat on its own until the farm box is back.';

  @override
  String get evManualOverride => 'Manual fan control';

  @override
  String get advManualOverride =>
      'The fan is set by hand. Go back to automatic when you are done.';

  @override
  String get evHealthAlert => 'A chick looks unusual';

  @override
  String get advHealthAlert =>
      'The camera noticed a chick that behaves differently from the others. Look at it: only you can tell.';

  @override
  String get evBehaviourNotClimate => 'Behaviour not explained by climate';

  @override
  String get advBehaviourNotClimate =>
      'The chicks behave in a way the temperature does not explain. Look at the pen.';

  @override
  String get evCameraBlocked => 'Camera blocked';

  @override
  String get advCameraBlocked =>
      'No vision for now: uncover or clean the lens. Until it sees again, check the birds yourself.';

  @override
  String get evInternetLost => 'Farm box offline (no internet)';

  @override
  String get advInternetLost =>
      'The farm box lost the internet. The fan keeps running on its own; alerts go by SMS until it is back.';

  @override
  String get evChickInactive => 'A chick is not moving';

  @override
  String get evChickIsolated => 'A chick is alone';

  @override
  String get evFlockHuddling => 'The flock is huddling';

  @override
  String get evChickLame => 'A chick is limping';

  @override
  String get evChickFallen => 'A chick is down';

  @override
  String get evOther => 'Alert';

  @override
  String get advOther => 'Look at the details on the farm.';

  @override
  String get alertTitle => 'Alert';

  @override
  String began(String ago) {
    return 'began $ago';
  }

  @override
  String get ackSnack => 'Acknowledged. The SMS reminders stop.';

  @override
  String get confirmSnack =>
      'Confirmed. Thank you: this improves the detection.';

  @override
  String get rejectSnack => 'Marked as a false alarm. Thank you.';

  @override
  String get buttonsDisabledOffline =>
      'Buttons are disabled while the farm or this phone is offline.';

  @override
  String get whatHappened => 'What happened';

  @override
  String get mediaNotAvailable =>
      'The frame and clip of this alert are not available yet. They come with the next sync from the farm.';

  @override
  String get theBird => 'The bird';

  @override
  String birdHighlighted(String id) {
    return 'Bird #$id, highlighted in red';
  }

  @override
  String clipBefore(String seconds) {
    return 'Clip, $seconds s before the alert';
  }

  @override
  String get stepOnset => 'Problem began';

  @override
  String get stepOnsetDetail => 'First sign in the readings';

  @override
  String get stepDetected => 'Detected';

  @override
  String get bySafetyController => 'By the safety controller on the farm';

  @override
  String get byCamera => 'By the camera';

  @override
  String get byAgent => 'By the climate agent';

  @override
  String get byFarmer => 'Reported by a farmer';

  @override
  String get onTheFarm => 'On the farm';

  @override
  String get stepAlerted => 'Alert sent';

  @override
  String get stepAlertedDetail => 'Push notification to the farm team';

  @override
  String get stepDelivered => 'Reached the phone';

  @override
  String get deliveredDetail => 'On the farmer\'s phone';

  @override
  String deliveredAfter(String duration) {
    return 'On the farmer\'s phone after $duration';
  }

  @override
  String get stepAcked => 'Acknowledged';

  @override
  String get byTheFarmer => 'By the farmer';

  @override
  String byWho(String who) {
    return 'By $who';
  }

  @override
  String get byYou => 'By you';

  @override
  String get stepConfirmed => 'Confirmed';

  @override
  String get stepFalseAlarm => 'Marked as false alarm';

  @override
  String get feedbackImproves => 'Feedback improves the detection';

  @override
  String get stepCleared => 'Cleared';

  @override
  String get stepClearedDetail => 'The condition is gone';

  @override
  String get stepRecovered => 'Back to normal';

  @override
  String get recoveredPlain => 'Recovered';

  @override
  String recoveredAfter(String duration) {
    return 'Recovered after $duration';
  }

  @override
  String actionFanStage(String stage, String pct) {
    return 'Fan stage $stage ($pct %)';
  }

  @override
  String get actionSms => 'SMS sent';

  @override
  String get actionMinVent => 'Fan held at minimum ventilation';

  @override
  String get actionFanBack => 'Fan turning again';

  @override
  String get actionOther => 'Automatic action on the farm';

  @override
  String get onlyFarmer => 'Only the farmer can control the fan.';

  @override
  String get commandsDisabled =>
      'Commands are disabled while the farm or this phone is offline.';

  @override
  String get fanSpeed => 'Fan speed';

  @override
  String get presetMin => 'Min';

  @override
  String get presetMax => 'Max';

  @override
  String get setManual => 'Set manual speed';

  @override
  String setFanQ(String pct) {
    return 'Set the fan to $pct %?';
  }

  @override
  String get manualStays =>
      'It stays in manual until you go back to AUTO. Safety limits still apply.';

  @override
  String setTo(String pct) {
    return 'Set to $pct %';
  }

  @override
  String get backToAuto => 'Back to AUTO';

  @override
  String get backToAutoQ => 'Go back to AUTO?';

  @override
  String get systemControlsAgain => 'The system will control the fan again.';

  @override
  String get requested => 'Requested';

  @override
  String get applied => 'Applied';

  @override
  String get cancel => 'Cancel';

  @override
  String get cmdPending => 'Sending to the farm…';

  @override
  String get cmdSent => 'Sent, waiting for the controller…';

  @override
  String get cmdApplied => 'Applied';

  @override
  String cmdClamped(String pct) {
    return 'Applied, but safety limited the fan to $pct %';
  }

  @override
  String get cmdUnconfirmed => 'Sent, but the controller did not confirm it';

  @override
  String get cmdExpired => 'Expired before reaching the farm. Not applied.';

  @override
  String cmdRejected(String reason) {
    return 'Rejected: $reason';
  }

  @override
  String get noReasonGiven => 'no reason given';

  @override
  String get range6h => '6 h';

  @override
  String get range24h => '24 h';

  @override
  String get range7d => '7 d';

  @override
  String get refresh => 'Refresh';

  @override
  String get historyFailed => 'Could not load the history';

  @override
  String get historyFailedMessage =>
      'Check the connection, then pull down to try again.';

  @override
  String get noHistory => 'No history yet';

  @override
  String get noHistoryMessage =>
      'The farm saves a point every 5 minutes. Check back soon.';

  @override
  String get chartTemperature => 'Temperature';

  @override
  String get chartActivity => 'Flock: activity';

  @override
  String get chartHuddling => 'Flock: huddling';

  @override
  String get chartHelp =>
      'Pinch or use the buttons to zoom, drag to move along the time, touch a curve to read it.';

  @override
  String inBandSummary(String pct, String span) {
    return 'Air temperature in the target band $pct % of the last $span.';
  }

  @override
  String get targetBand => 'Target band';

  @override
  String get zoomIn => 'Zoom in';

  @override
  String get resetZoom => 'Reset the zoom';

  @override
  String chartStats(String min, String avg, String max, String unit) {
    return 'min $min · avg $avg · max $max $unit';
  }

  @override
  String get demoPenSimulated => 'Demo pen (simulated)';

  @override
  String get pilotFarm => 'Zaghouan pilot farm';

  @override
  String zoneN(String zone) {
    return 'Zone $zone';
  }

  @override
  String get noTelemetry => 'No telemetry';

  @override
  String get systemHealthy => 'System healthy';

  @override
  String get needsAttention => 'Needs attention';

  @override
  String lastUpdate(String ago) {
    return 'Last update $ago';
  }

  @override
  String get devices => 'Devices & connections';

  @override
  String get edgeGateway => 'Edge gateway';

  @override
  String get waitingFirstTelemetry => 'Waiting for first telemetry';

  @override
  String lastSeen(String ago) {
    return 'Last seen $ago';
  }

  @override
  String get linkConnecting => 'Connecting';

  @override
  String get linkOnline => 'Online';

  @override
  String get linkPhoneOffline => 'Phone offline';

  @override
  String get linkFarmOffline => 'Farm offline';

  @override
  String get climateSensors => 'Climate sensors';

  @override
  String get noSensorReading => 'No sensor reading received';

  @override
  String tempHumidity(String status) {
    return 'Temperature and humidity · $status';
  }

  @override
  String get ventilationFan => 'Ventilation fan';

  @override
  String get waitingController => 'Waiting for controller telemetry';

  @override
  String appliedOutput(String pct) {
    return 'Applied output $pct%';
  }

  @override
  String get mainsPower => 'Mains power';

  @override
  String get powerAvailable => 'Power available at the controller';

  @override
  String get powerLossReported => 'Power loss reported by the controller';

  @override
  String get available => 'Available';

  @override
  String get unavailable => 'Unavailable';

  @override
  String get batteryPack => 'Battery (12 V pack)';

  @override
  String get batteryNotMeasured => 'Not measured by this controller';

  @override
  String batteryDetail(String volts) {
    return '$volts V. Recharge below 11.1 V; an SMS goes out at 10.5 V.';
  }

  @override
  String get batteryNotFitted => 'Not fitted';

  @override
  String get batteryCritical => 'Critical';

  @override
  String get batteryLowLabel => 'Low';

  @override
  String get batteryGood => 'Good';

  @override
  String get visionCamera => 'Vision camera';

  @override
  String get camAnalysing => 'Analysing';

  @override
  String get camStale => 'Stale';

  @override
  String get camBadImage => 'Bad image';

  @override
  String get camBirdsMissing => 'Birds missing';

  @override
  String get camNotConnected => 'Not connected';

  @override
  String get camNoData => 'No data';

  @override
  String camDetailOk(String birds, String age) {
    return '$birds birds seen, analysis $age s old';
  }

  @override
  String get camNoVision60 => 'No vision message for over 60 s';

  @override
  String get camImageIgnored => 'Image too dark or changing: indices ignored';

  @override
  String get camNoDataBox => 'No camera data has reached the farm box yet';

  @override
  String get camWaitingFirst => 'Waiting for the first vision message';

  @override
  String get farmFootnote =>
      'Statuses come from the latest edge telemetry. The camera status comes from the vision messages the farm box received (contract v1). This pilot runs on a battery: there is no mains to watch.';

  @override
  String get sensorHealthy => 'Healthy';

  @override
  String get sensorDegraded => 'Degraded';

  @override
  String get sensorNoReadings => 'No readings';

  @override
  String get sensorUnknown => 'Unknown';

  @override
  String get weatherTomorrow => 'Tomorrow\'s weather';

  @override
  String weatherMinMax(String min, String max) {
    return 'Min $min °C · Max $max °C';
  }

  @override
  String get weatherPushTitle => 'Weather warning for tomorrow';

  @override
  String weatherHeat(String max) {
    return 'Tomorrow up to $max °C: heat risk. Check the fan and keep the drinkers full early in the day.';
  }

  @override
  String weatherCold(String min) {
    return 'Tomorrow down to $min °C: cold night. Check the farm heater and close the draughts this evening.';
  }

  @override
  String get weatherNoWarning => 'No heat or cold warning for tomorrow.';

  @override
  String get weatherNoData => 'Tomorrow\'s forecast is not available yet.';

  @override
  String weatherUpdated(String ago) {
    return 'Forecast updated $ago';
  }

  @override
  String get weatherStale =>
      'Old forecast: the farm has had no internet since then.';

  @override
  String get weatherAdviceOnly =>
      'Advice only: the fan control does not use it.';

  @override
  String get whyButton => 'Why?';

  @override
  String whyTitle(String pct) {
    return 'Why $pct %?';
  }

  @override
  String whyAboveBand(String pct, String t, String hi, String age) {
    return '$pct % because $t °C > band max $hi °C (age $age d)';
  }

  @override
  String whyAboveThreshold(
    String pct,
    String t,
    String thr,
    String lo,
    String hi,
    String age,
  ) {
    return '$pct % because $t °C > $thr °C, the step-up point (band $lo–$hi °C, age $age d)';
  }

  @override
  String whyBelow(String pct, String t, String thr, String age) {
    return '$pct % because $t °C < $thr °C, the step-down point (age $age d)';
  }

  @override
  String whyCold(String pct, String t, String lo, String age) {
    return '$pct % (minimum ventilation) because $t °C < band min $lo °C (age $age d)';
  }

  @override
  String whyHumid(String pct, String rh, String rhMax, String age) {
    return '$pct % because humidity $rh % > $rhMax % (age $age d)';
  }

  @override
  String whyRise(String pct, String t, String age) {
    return '$pct % because a rise is expected: $t °C now (age $age d)';
  }

  @override
  String whyFall(String pct, String t, String age) {
    return '$pct % because a fall is expected: $t °C now (age $age d)';
  }

  @override
  String whyDwell(String pct, String min, String t) {
    return '$pct % kept: the fan changed less than $min min ago ($t °C)';
  }

  @override
  String whyInBand(String pct, String t, String lo, String hi, String age) {
    return '$pct % because $t °C is within the band $lo–$hi °C (age $age d)';
  }

  @override
  String whyHold(String pct, String t, String lo, String hi, String age) {
    return '$pct % kept: $t °C, band $lo–$hi °C (age $age d)';
  }

  @override
  String whyBehaviour(String pct, String t, String age) {
    return '$pct % because the chicks\' behaviour on camera confirms it ($t °C, age $age d)';
  }

  @override
  String get whyNoSensor =>
      'No valid temperature reading: the fan keeps its setting.';

  @override
  String get whyManual => 'Manual mode: this is advice only.';

  @override
  String whyFeltNoteText(String air, String rh) {
    return 'Felt temperature (air $air °C, humidity $rh %), which the fan control uses.';
  }

  @override
  String get whyNone => 'No decision recorded yet.';

  @override
  String get fanDecisions => 'Fan changes';

  @override
  String get tabAssistant => 'Assistant';

  @override
  String get assistantIntro =>
      'Ask about your farm. I answer only from the farm\'s own data, and I never change the fan.';

  @override
  String get assistantReadOnly => 'Read only';

  @override
  String get askTemperature => 'Current temperature';

  @override
  String get askFan => 'Fan status';

  @override
  String get askAlerts => 'Active alerts';

  @override
  String get askWhatToDo => 'What should I do now?';

  @override
  String get askTomorrow => 'Tomorrow\'s weather';

  @override
  String get assistantEmpty => 'Tap a question above.';

  @override
  String get assistantLoading => 'Loading the advice…';

  @override
  String get ansNoReading => 'I have no reading from the farm yet.';

  @override
  String ansAir(String temp) {
    return 'The air in the pen is $temp °C.';
  }

  @override
  String ansBand(String low, String high, String position) {
    return 'Today the chicks need $low to $high °C: $position.';
  }

  @override
  String ansHumidity(String rh) {
    return 'Humidity is $rh %.';
  }

  @override
  String get ansNoAir =>
      'No temperature can be trusted right now: the sensors have a problem.';

  @override
  String ansLastReading(String ago) {
    return 'Last reading $ago.';
  }

  @override
  String ansStale(String ago) {
    return 'Careful: the farm has not reported since $ago. This may be out of date.';
  }

  @override
  String get ansStaleNever =>
      'Careful: the farm is not reporting. This may be out of date.';

  @override
  String ansFanRuns(String pct) {
    return 'The fan runs at $pct %.';
  }

  @override
  String get ansFanStill => 'The fan is stopped.';

  @override
  String ansFanRpm(String rpm) {
    return 'It turns at $rpm rpm.';
  }

  @override
  String ansFanMode(String mode) {
    return 'Mode: $mode.';
  }

  @override
  String get ansFanReadOnly =>
      'I cannot change the fan: use the Control tab for that.';

  @override
  String get ansNoAlerts => 'No alert is open.';

  @override
  String ansAlertCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count alerts are open:',
      one: 'One alert is open:',
    );
    return '$_temp0';
  }

  @override
  String ansAlertLine(String name, String priority, String ago) {
    return '$name ($priority), since $ago';
  }

  @override
  String ansTomorrow(String min, String max) {
    return 'Tomorrow: minimum $min °C, maximum $max °C.';
  }

  @override
  String get todoTooHot => 'Too hot';

  @override
  String get todoTooCold => 'Too cold';

  @override
  String get todoNoData => 'No live data';

  @override
  String get todoAllClear => 'All is well';

  @override
  String get readAloud => 'Read aloud';

  @override
  String get stopReading => 'Stop reading';

  @override
  String get readAloudUnavailable =>
      'This phone has no voice for this language.';

  @override
  String get spokenDegrees => 'degrees';

  @override
  String get spokenPercent => 'percent';
}
