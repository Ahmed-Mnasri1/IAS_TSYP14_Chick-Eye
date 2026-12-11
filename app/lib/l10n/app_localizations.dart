import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_ar.dart';
import 'app_localizations_en.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'l10n/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations? of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations);
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('ar'),
    Locale('en'),
  ];

  /// No description provided for @appTitle.
  ///
  /// In en, this message translates to:
  /// **'Smart Poultry Guardian'**
  String get appTitle;

  /// No description provided for @appTitleDemo.
  ///
  /// In en, this message translates to:
  /// **'SPG · Demo farm'**
  String get appTitleDemo;

  /// No description provided for @loginTagline.
  ///
  /// In en, this message translates to:
  /// **'Climate, alerts and camera for your flock'**
  String get loginTagline;

  /// No description provided for @email.
  ///
  /// In en, this message translates to:
  /// **'Email'**
  String get email;

  /// No description provided for @password.
  ///
  /// In en, this message translates to:
  /// **'Password'**
  String get password;

  /// No description provided for @showPassword.
  ///
  /// In en, this message translates to:
  /// **'Show the password'**
  String get showPassword;

  /// No description provided for @hidePassword.
  ///
  /// In en, this message translates to:
  /// **'Hide the password'**
  String get hidePassword;

  /// No description provided for @signIn.
  ///
  /// In en, this message translates to:
  /// **'Sign in'**
  String get signIn;

  /// No description provided for @signInFailed.
  ///
  /// In en, this message translates to:
  /// **'Sign-in failed. Check the email and password.'**
  String get signInFailed;

  /// No description provided for @or.
  ///
  /// In en, this message translates to:
  /// **'or'**
  String get or;

  /// No description provided for @tryDemo.
  ///
  /// In en, this message translates to:
  /// **'Try the demo farm'**
  String get tryDemo;

  /// No description provided for @demoHint.
  ///
  /// In en, this message translates to:
  /// **'A simulated day with a fan failure and a camera alert. No account, no real data.'**
  String get demoHint;

  /// No description provided for @language.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get language;

  /// No description provided for @tabLive.
  ///
  /// In en, this message translates to:
  /// **'Live'**
  String get tabLive;

  /// No description provided for @tabCamera.
  ///
  /// In en, this message translates to:
  /// **'Camera'**
  String get tabCamera;

  /// No description provided for @tabAlerts.
  ///
  /// In en, this message translates to:
  /// **'Alerts'**
  String get tabAlerts;

  /// No description provided for @tabHistory.
  ///
  /// In en, this message translates to:
  /// **'History'**
  String get tabHistory;

  /// No description provided for @tabControl.
  ///
  /// In en, this message translates to:
  /// **'Control'**
  String get tabControl;

  /// No description provided for @farmStatus.
  ///
  /// In en, this message translates to:
  /// **'Farm status'**
  String get farmStatus;

  /// No description provided for @more.
  ///
  /// In en, this message translates to:
  /// **'More'**
  String get more;

  /// No description provided for @themeSystem.
  ///
  /// In en, this message translates to:
  /// **'Theme: like the phone'**
  String get themeSystem;

  /// No description provided for @themeLight.
  ///
  /// In en, this message translates to:
  /// **'Theme: light'**
  String get themeLight;

  /// No description provided for @themeDark.
  ///
  /// In en, this message translates to:
  /// **'Theme: dark'**
  String get themeDark;

  /// No description provided for @demoStart.
  ///
  /// In en, this message translates to:
  /// **'Demo mode (jury)'**
  String get demoStart;

  /// No description provided for @demoLeave.
  ///
  /// In en, this message translates to:
  /// **'Leave the demo'**
  String get demoLeave;

  /// No description provided for @backToSignIn.
  ///
  /// In en, this message translates to:
  /// **'Back to sign-in'**
  String get backToSignIn;

  /// No description provided for @signOut.
  ///
  /// In en, this message translates to:
  /// **'Sign out'**
  String get signOut;

  /// No description provided for @demoBanner.
  ///
  /// In en, this message translates to:
  /// **'Demo: a simulated day, 2 min per second. No real data.'**
  String get demoBanner;

  /// No description provided for @leave.
  ///
  /// In en, this message translates to:
  /// **'Leave'**
  String get leave;

  /// No description provided for @refreshFailed.
  ///
  /// In en, this message translates to:
  /// **'Could not refresh. Check the connection.'**
  String get refreshFailed;

  /// No description provided for @sent.
  ///
  /// In en, this message translates to:
  /// **'Sent'**
  String get sent;

  /// No description provided for @notSent.
  ///
  /// In en, this message translates to:
  /// **'Not sent. Check the connection and try again.'**
  String get notSent;

  /// No description provided for @loading.
  ///
  /// In en, this message translates to:
  /// **'Loading'**
  String get loading;

  /// No description provided for @justNow.
  ///
  /// In en, this message translates to:
  /// **'just now'**
  String get justNow;

  /// No description provided for @minutesAgo.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, other{{count} min ago}}'**
  String minutesAgo(int count);

  /// No description provided for @hoursAgo.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, other{{count} h ago}}'**
  String hoursAgo(int count);

  /// No description provided for @daysAgo.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 day ago} other{{count} days ago}}'**
  String daysAgo(int count);

  /// No description provided for @underASecond.
  ///
  /// In en, this message translates to:
  /// **'under a second'**
  String get underASecond;

  /// No description provided for @durSeconds.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, other{{count} s}}'**
  String durSeconds(int count);

  /// No description provided for @durMinutes.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, other{{count} min}}'**
  String durMinutes(int count);

  /// No description provided for @durHours.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, other{{count} h}}'**
  String durHours(int count);

  /// No description provided for @durJoin.
  ///
  /// In en, this message translates to:
  /// **'{first} {second}'**
  String durJoin(String first, String second);

  /// No description provided for @phoneOffline.
  ///
  /// In en, this message translates to:
  /// **'No connection on this phone. Commands are disabled.'**
  String get phoneOffline;

  /// No description provided for @phoneOfflineSince.
  ///
  /// In en, this message translates to:
  /// **'No connection on this phone. Last data from {since}. Commands are disabled.'**
  String phoneOfflineSince(String since);

  /// No description provided for @farmNoData.
  ///
  /// In en, this message translates to:
  /// **'No data from the farm yet. Commands are disabled.'**
  String get farmNoData;

  /// No description provided for @farmOfflineSince.
  ///
  /// In en, this message translates to:
  /// **'Farm offline since {since}. The fan keeps running on its own. Commands are disabled.'**
  String farmOfflineSince(String since);

  /// No description provided for @waitingFarmTitle.
  ///
  /// In en, this message translates to:
  /// **'Waiting for the farm'**
  String get waitingFarmTitle;

  /// No description provided for @waitingFarmMessage.
  ///
  /// In en, this message translates to:
  /// **'Readings appear here as soon as the farm sends its first update.'**
  String get waitingFarmMessage;

  /// No description provided for @updatedAt.
  ///
  /// In en, this message translates to:
  /// **'Updated {time}'**
  String updatedAt(String time);

  /// No description provided for @airTemperature.
  ///
  /// In en, this message translates to:
  /// **'Air temperature'**
  String get airTemperature;

  /// No description provided for @feltTemperature.
  ///
  /// In en, this message translates to:
  /// **'Felt temperature'**
  String get feltTemperature;

  /// No description provided for @air.
  ///
  /// In en, this message translates to:
  /// **'Air'**
  String get air;

  /// No description provided for @humidity.
  ///
  /// In en, this message translates to:
  /// **'Humidity'**
  String get humidity;

  /// No description provided for @chickAge.
  ///
  /// In en, this message translates to:
  /// **'Chick age'**
  String get chickAge;

  /// No description provided for @dayN.
  ///
  /// In en, this message translates to:
  /// **'Day {day}'**
  String dayN(String day);

  /// No description provided for @target.
  ///
  /// In en, this message translates to:
  /// **'Target'**
  String get target;

  /// No description provided for @bandRange.
  ///
  /// In en, this message translates to:
  /// **'Band {low} to {high} °C'**
  String bandRange(String low, String high);

  /// No description provided for @alarmStrip.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Alarm} other{{count} alarms}}: {list}'**
  String alarmStrip(int count, String list);

  /// No description provided for @celsius.
  ///
  /// In en, this message translates to:
  /// **'°C'**
  String get celsius;

  /// No description provided for @fan.
  ///
  /// In en, this message translates to:
  /// **'Fan'**
  String get fan;

  /// No description provided for @rpm.
  ///
  /// In en, this message translates to:
  /// **'{value} rpm'**
  String rpm(String value);

  /// No description provided for @running.
  ///
  /// In en, this message translates to:
  /// **'Running'**
  String get running;

  /// No description provided for @stopped.
  ///
  /// In en, this message translates to:
  /// **'Stopped'**
  String get stopped;

  /// No description provided for @whyFan.
  ///
  /// In en, this message translates to:
  /// **'Why the fan is at {pct} %'**
  String whyFan(String pct);

  /// No description provided for @modeNoteFallback.
  ///
  /// In en, this message translates to:
  /// **'The farm box is silent, so the controller on the farm runs a plain thermostat on its own.'**
  String get modeNoteFallback;

  /// No description provided for @modeNoteManual.
  ///
  /// In en, this message translates to:
  /// **'The farmer set the fan by hand. It stays so until someone goes back to automatic.'**
  String get modeNoteManual;

  /// No description provided for @agentNotDecided.
  ///
  /// In en, this message translates to:
  /// **'The climate agent has not decided yet.'**
  String get agentNotDecided;

  /// No description provided for @askedApplied.
  ///
  /// In en, this message translates to:
  /// **'Asked {asked} %, applied {applied} %.'**
  String askedApplied(String asked, String applied);

  /// No description provided for @climateCold.
  ///
  /// In en, this message translates to:
  /// **'Felt temperature {felt} °C, below the band of {low} to {high} °C: the fan stays low to keep the chicks warm.'**
  String climateCold(String felt, String low, String high);

  /// No description provided for @climateOk.
  ///
  /// In en, this message translates to:
  /// **'Felt temperature {felt} °C, inside the band of {low} to {high} °C: the fan renews the air without cooling too much.'**
  String climateOk(String felt, String low, String high);

  /// No description provided for @climateHot.
  ///
  /// In en, this message translates to:
  /// **'Felt temperature {felt} °C, above the band of {low} to {high} °C: the fan turns faster to cool the chicks.'**
  String climateHot(String felt, String low, String high);

  /// No description provided for @flockFromCamera.
  ///
  /// In en, this message translates to:
  /// **'Flock, from the camera'**
  String get flockFromCamera;

  /// No description provided for @birdsSeen.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 bird seen} other{{count} birds seen}}'**
  String birdsSeen(int count);

  /// No description provided for @activityPct.
  ///
  /// In en, this message translates to:
  /// **'activity {pct} %'**
  String activityPct(String pct);

  /// No description provided for @huddlingCold.
  ///
  /// In en, this message translates to:
  /// **'huddling: they may be cold'**
  String get huddlingCold;

  /// No description provided for @wallsHot.
  ///
  /// In en, this message translates to:
  /// **'at the walls: they may be hot'**
  String get wallsHot;

  /// No description provided for @visionNoRecent.
  ///
  /// In en, this message translates to:
  /// **'No recent analysis from the camera'**
  String get visionNoRecent;

  /// No description provided for @visionPoorImage.
  ///
  /// In en, this message translates to:
  /// **'The image is too poor to judge'**
  String get visionPoorImage;

  /// No description provided for @visionMissingBirds.
  ///
  /// In en, this message translates to:
  /// **'The camera does not see every bird'**
  String get visionMissingBirds;

  /// No description provided for @visionNoData.
  ///
  /// In en, this message translates to:
  /// **'No camera data yet'**
  String get visionNoData;

  /// No description provided for @mainsOk.
  ///
  /// In en, this message translates to:
  /// **'Mains OK'**
  String get mainsOk;

  /// No description provided for @mainsLost.
  ///
  /// In en, this message translates to:
  /// **'Mains LOST'**
  String get mainsLost;

  /// No description provided for @batteryV.
  ///
  /// In en, this message translates to:
  /// **'Battery {volts} V'**
  String batteryV(String volts);

  /// No description provided for @sensorsOk.
  ///
  /// In en, this message translates to:
  /// **'Sensors OK'**
  String get sensorsOk;

  /// No description provided for @sensorsDegraded.
  ///
  /// In en, this message translates to:
  /// **'Sensors degraded'**
  String get sensorsDegraded;

  /// No description provided for @sensorsFailed.
  ///
  /// In en, this message translates to:
  /// **'Sensors failed'**
  String get sensorsFailed;

  /// No description provided for @sensorsUnknown.
  ///
  /// In en, this message translates to:
  /// **'Sensors unknown'**
  String get sensorsUnknown;

  /// No description provided for @bandFarBelow.
  ///
  /// In en, this message translates to:
  /// **'Far below band'**
  String get bandFarBelow;

  /// No description provided for @bandBelow.
  ///
  /// In en, this message translates to:
  /// **'Below band'**
  String get bandBelow;

  /// No description provided for @bandInside.
  ///
  /// In en, this message translates to:
  /// **'In band'**
  String get bandInside;

  /// No description provided for @bandAbove.
  ///
  /// In en, this message translates to:
  /// **'Above band'**
  String get bandAbove;

  /// No description provided for @bandFarAbove.
  ///
  /// In en, this message translates to:
  /// **'Far above band'**
  String get bandFarAbove;

  /// No description provided for @noReading.
  ///
  /// In en, this message translates to:
  /// **'No reading'**
  String get noReading;

  /// No description provided for @modeAuto.
  ///
  /// In en, this message translates to:
  /// **'AUTO'**
  String get modeAuto;

  /// No description provided for @modeManual.
  ///
  /// In en, this message translates to:
  /// **'MANUAL'**
  String get modeManual;

  /// No description provided for @modeFallback.
  ///
  /// In en, this message translates to:
  /// **'FALLBACK'**
  String get modeFallback;

  /// No description provided for @modeUnknown.
  ///
  /// In en, this message translates to:
  /// **'?'**
  String get modeUnknown;

  /// No description provided for @safetyColdLockoutTitle.
  ///
  /// In en, this message translates to:
  /// **'Cold lockout'**
  String get safetyColdLockoutTitle;

  /// No description provided for @safetyColdLockout.
  ///
  /// In en, this message translates to:
  /// **'The air is too cold for the chicks, so the fan is held at minimum ventilation.'**
  String get safetyColdLockout;

  /// No description provided for @safetyHeatEmergencyTitle.
  ///
  /// In en, this message translates to:
  /// **'Heat emergency'**
  String get safetyHeatEmergencyTitle;

  /// No description provided for @safetyHeatEmergency.
  ///
  /// In en, this message translates to:
  /// **'The air is dangerously hot, so the fan is forced to full speed.'**
  String get safetyHeatEmergency;

  /// No description provided for @safetyMinVentTitle.
  ///
  /// In en, this message translates to:
  /// **'Minimum ventilation'**
  String get safetyMinVentTitle;

  /// No description provided for @safetyMinVent.
  ///
  /// In en, this message translates to:
  /// **'The chicks always need fresh air, so the fan cannot go lower at this age.'**
  String get safetyMinVent;

  /// No description provided for @safetyMaxFanTitle.
  ///
  /// In en, this message translates to:
  /// **'Draught limit'**
  String get safetyMaxFanTitle;

  /// No description provided for @safetyMaxFan.
  ///
  /// In en, this message translates to:
  /// **'Young chicks must not be in a strong draught, so the fan cannot go higher at this age.'**
  String get safetyMaxFan;

  /// No description provided for @safetySlewTitle.
  ///
  /// In en, this message translates to:
  /// **'Changing gradually'**
  String get safetySlewTitle;

  /// No description provided for @safetySlew.
  ///
  /// In en, this message translates to:
  /// **'The fan speed changes step by step, and is still on its way.'**
  String get safetySlew;

  /// No description provided for @safetyNoSensorTitle.
  ///
  /// In en, this message translates to:
  /// **'No valid sensor'**
  String get safetyNoSensorTitle;

  /// No description provided for @safetyNoSensor.
  ///
  /// In en, this message translates to:
  /// **'No temperature probe can be trusted, so the fan keeps its last speed.'**
  String get safetyNoSensor;

  /// No description provided for @safetyOtherTitle.
  ///
  /// In en, this message translates to:
  /// **'Safety rule'**
  String get safetyOtherTitle;

  /// No description provided for @safetyOther.
  ///
  /// In en, this message translates to:
  /// **'A safety rule changed the fan speed.'**
  String get safetyOther;

  /// No description provided for @flockBehaviour.
  ///
  /// In en, this message translates to:
  /// **'Flock behaviour'**
  String get flockBehaviour;

  /// No description provided for @cameraHealthAlerts.
  ///
  /// In en, this message translates to:
  /// **'Health alerts from the camera'**
  String get cameraHealthAlerts;

  /// No description provided for @activeCount.
  ///
  /// In en, this message translates to:
  /// **'{count} active'**
  String activeCount(int count);

  /// No description provided for @noUnusualChicken.
  ///
  /// In en, this message translates to:
  /// **'No chicken has looked unusual. When one does, its clip and a frame with it highlighted appear here, for you to confirm or reject. The app never names a disease.'**
  String get noUnusualChicken;

  /// No description provided for @imagesPrivate.
  ///
  /// In en, this message translates to:
  /// **'Images are only for the members of this farm: they need your sign-in (Firestore rules) or the farm camera key on the farm network. They are never public.'**
  String get imagesPrivate;

  /// No description provided for @cameraLive.
  ///
  /// In en, this message translates to:
  /// **'Live'**
  String get cameraLive;

  /// No description provided for @latestPhoto.
  ///
  /// In en, this message translates to:
  /// **'Latest photo'**
  String get latestPhoto;

  /// No description provided for @hideBoxes.
  ///
  /// In en, this message translates to:
  /// **'Hide the boxes'**
  String get hideBoxes;

  /// No description provided for @showBoxes.
  ///
  /// In en, this message translates to:
  /// **'Show the boxes'**
  String get showBoxes;

  /// No description provided for @cameraOffline.
  ///
  /// In en, this message translates to:
  /// **'Camera offline'**
  String get cameraOffline;

  /// No description provided for @notOnFarmNetwork.
  ///
  /// In en, this message translates to:
  /// **'Not on the farm network'**
  String get notOnFarmNetwork;

  /// No description provided for @cameraOfflineMessage.
  ///
  /// In en, this message translates to:
  /// **'No image for a few seconds. The fan control does not depend on the camera.'**
  String get cameraOfflineMessage;

  /// No description provided for @notOnFarmNetworkMessage.
  ///
  /// In en, this message translates to:
  /// **'Live video works on the farm Wi-Fi. Showing the latest photo instead.'**
  String get notOnFarmNetworkMessage;

  /// No description provided for @demoPen.
  ///
  /// In en, this message translates to:
  /// **'Demo pen'**
  String get demoPen;

  /// No description provided for @liveFromFarm.
  ///
  /// In en, this message translates to:
  /// **'Live from the farm'**
  String get liveFromFarm;

  /// No description provided for @boxesFromVision.
  ///
  /// In en, this message translates to:
  /// **'boxes from the last vision message'**
  String get boxesFromVision;

  /// No description provided for @noCameraPhoto.
  ///
  /// In en, this message translates to:
  /// **'No camera photo yet'**
  String get noCameraPhoto;

  /// No description provided for @noCameraPhotoMessage.
  ///
  /// In en, this message translates to:
  /// **'The farm sends a small photo every 5 minutes once the camera is connected, and one with every camera alert.'**
  String get noCameraPhotoMessage;

  /// No description provided for @photoOfAlert.
  ///
  /// In en, this message translates to:
  /// **'Photo of a camera alert'**
  String get photoOfAlert;

  /// No description provided for @latestPhotoEvery5.
  ///
  /// In en, this message translates to:
  /// **'Latest photo, every 5 min'**
  String get latestPhotoEvery5;

  /// No description provided for @birdsCount.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 bird} other{{count} birds}}'**
  String birdsCount(int count);

  /// No description provided for @noNewPhoto.
  ///
  /// In en, this message translates to:
  /// **'No new photo for {minutes} min: the camera or the farm box may be offline.'**
  String noNewPhoto(int minutes);

  /// No description provided for @liveNeedsFarmNetwork.
  ///
  /// In en, this message translates to:
  /// **'Live video needs the farm network: the free cloud plan has no video streaming.'**
  String get liveNeedsFarmNetwork;

  /// No description provided for @visionStale.
  ///
  /// In en, this message translates to:
  /// **'Vision stale: no analysis for over 60 s. The behaviour figures are paused; the fan follows the temperature only.'**
  String get visionStale;

  /// No description provided for @visionStaleAge.
  ///
  /// In en, this message translates to:
  /// **'Vision stale: no analysis for over 60 s ({seconds} s). The behaviour figures are paused; the fan follows the temperature only.'**
  String visionStaleAge(int seconds);

  /// No description provided for @qualityIgnored.
  ///
  /// In en, this message translates to:
  /// **'{reason}. The behaviour figures are ignored until the image is good again.'**
  String qualityIgnored(String reason);

  /// No description provided for @l3ActiveTip.
  ///
  /// In en, this message translates to:
  /// **'The behaviour may move the fan by one stage, in C half-days only, and never alone.'**
  String get l3ActiveTip;

  /// No description provided for @l3ShadowTip.
  ///
  /// In en, this message translates to:
  /// **'Shadow mode: the behaviour is logged and compared, it never moves the fan.'**
  String get l3ShadowTip;

  /// No description provided for @l3Active.
  ///
  /// In en, this message translates to:
  /// **'L3 active'**
  String get l3Active;

  /// No description provided for @l3Shadow.
  ///
  /// In en, this message translates to:
  /// **'L3 shadow'**
  String get l3Shadow;

  /// No description provided for @liveBadge.
  ///
  /// In en, this message translates to:
  /// **'LIVE'**
  String get liveBadge;

  /// No description provided for @liveBadgeDemo.
  ///
  /// In en, this message translates to:
  /// **'LIVE · DEMO'**
  String get liveBadgeDemo;

  /// No description provided for @liveBadgeBackup.
  ///
  /// In en, this message translates to:
  /// **'LIVE · BACKUP SERVER'**
  String get liveBadgeBackup;

  /// No description provided for @liveFromBackup.
  ///
  /// In en, this message translates to:
  /// **'Live from the backup server: the farm box is down'**
  String get liveFromBackup;

  /// No description provided for @tryAgain.
  ///
  /// In en, this message translates to:
  /// **'Try again'**
  String get tryAgain;

  /// No description provided for @behBirds.
  ///
  /// In en, this message translates to:
  /// **'Birds seen'**
  String get behBirds;

  /// No description provided for @behBirdsCaption.
  ///
  /// In en, this message translates to:
  /// **'by the camera'**
  String get behBirdsCaption;

  /// No description provided for @behActivity.
  ///
  /// In en, this message translates to:
  /// **'Activity'**
  String get behActivity;

  /// No description provided for @behActivityCaption.
  ///
  /// In en, this message translates to:
  /// **'how much they move'**
  String get behActivityCaption;

  /// No description provided for @behHuddling.
  ///
  /// In en, this message translates to:
  /// **'Huddling'**
  String get behHuddling;

  /// No description provided for @behHuddlingCaption.
  ///
  /// In en, this message translates to:
  /// **'high: they may be cold'**
  String get behHuddlingCaption;

  /// No description provided for @behWalls.
  ///
  /// In en, this message translates to:
  /// **'At the walls'**
  String get behWalls;

  /// No description provided for @behWallsCaption.
  ///
  /// In en, this message translates to:
  /// **'high: they may be hot'**
  String get behWallsCaption;

  /// No description provided for @behPanting.
  ///
  /// In en, this message translates to:
  /// **'Panting'**
  String get behPanting;

  /// No description provided for @notMeasured.
  ///
  /// In en, this message translates to:
  /// **'Not measured'**
  String get notMeasured;

  /// No description provided for @pantingNotYet.
  ///
  /// In en, this message translates to:
  /// **'the model cannot see it yet'**
  String get pantingNotYet;

  /// No description provided for @shareOfBirds.
  ///
  /// In en, this message translates to:
  /// **'share of birds'**
  String get shareOfBirds;

  /// No description provided for @trendRising.
  ///
  /// In en, this message translates to:
  /// **'rising'**
  String get trendRising;

  /// No description provided for @trendFalling.
  ///
  /// In en, this message translates to:
  /// **'falling'**
  String get trendFalling;

  /// No description provided for @trendSteady.
  ///
  /// In en, this message translates to:
  /// **'steady'**
  String get trendSteady;

  /// No description provided for @birdN.
  ///
  /// In en, this message translates to:
  /// **'Bird #{id}'**
  String birdN(String id);

  /// No description provided for @percentSure.
  ///
  /// In en, this message translates to:
  /// **'{pct} % sure'**
  String percentSure(String pct);

  /// No description provided for @statusConfirmed.
  ///
  /// In en, this message translates to:
  /// **'Confirmed'**
  String get statusConfirmed;

  /// No description provided for @statusFalseAlarm.
  ///
  /// In en, this message translates to:
  /// **'False alarm'**
  String get statusFalseAlarm;

  /// No description provided for @qualityGood.
  ///
  /// In en, this message translates to:
  /// **'Image quality good'**
  String get qualityGood;

  /// No description provided for @qualityDark.
  ///
  /// In en, this message translates to:
  /// **'Too dark to see the birds'**
  String get qualityDark;

  /// No description provided for @qualityLighting.
  ///
  /// In en, this message translates to:
  /// **'Light changed suddenly'**
  String get qualityLighting;

  /// No description provided for @qualityBlur.
  ///
  /// In en, this message translates to:
  /// **'Image blurred'**
  String get qualityBlur;

  /// No description provided for @qualityBad.
  ///
  /// In en, this message translates to:
  /// **'Bad image quality'**
  String get qualityBad;

  /// No description provided for @cameraImageOfPen.
  ///
  /// In en, this message translates to:
  /// **'Camera image of the pen'**
  String get cameraImageOfPen;

  /// No description provided for @pause.
  ///
  /// In en, this message translates to:
  /// **'Pause'**
  String get pause;

  /// No description provided for @play.
  ///
  /// In en, this message translates to:
  /// **'Play'**
  String get play;

  /// No description provided for @playClip.
  ///
  /// In en, this message translates to:
  /// **'Play the clip'**
  String get playClip;

  /// No description provided for @clipPosition.
  ///
  /// In en, this message translates to:
  /// **'{at} / {total} s'**
  String clipPosition(String at, String total);

  /// No description provided for @filterActive.
  ///
  /// In en, this message translates to:
  /// **'Needs you'**
  String get filterActive;

  /// No description provided for @filterAll.
  ///
  /// In en, this message translates to:
  /// **'All'**
  String get filterAll;

  /// No description provided for @filterClimate.
  ///
  /// In en, this message translates to:
  /// **'Climate'**
  String get filterClimate;

  /// No description provided for @filterCamera.
  ///
  /// In en, this message translates to:
  /// **'Camera'**
  String get filterCamera;

  /// No description provided for @allClear.
  ///
  /// In en, this message translates to:
  /// **'All clear'**
  String get allClear;

  /// No description provided for @noAlertsYet.
  ///
  /// In en, this message translates to:
  /// **'No alerts so far. You will be notified if something needs you.'**
  String get noAlertsYet;

  /// No description provided for @nothingInList.
  ///
  /// In en, this message translates to:
  /// **'Nothing in this list. Other alerts are under All.'**
  String get nothingInList;

  /// No description provided for @priorityCritical.
  ///
  /// In en, this message translates to:
  /// **'CRITICAL'**
  String get priorityCritical;

  /// No description provided for @priorityHigh.
  ///
  /// In en, this message translates to:
  /// **'HIGH'**
  String get priorityHigh;

  /// No description provided for @priorityMedium.
  ///
  /// In en, this message translates to:
  /// **'MEDIUM'**
  String get priorityMedium;

  /// No description provided for @priorityLow.
  ///
  /// In en, this message translates to:
  /// **'LOW'**
  String get priorityLow;

  /// No description provided for @statusActive.
  ///
  /// In en, this message translates to:
  /// **'Active'**
  String get statusActive;

  /// No description provided for @statusAcked.
  ///
  /// In en, this message translates to:
  /// **'Acknowledged'**
  String get statusAcked;

  /// No description provided for @statusClearedNotAcked.
  ///
  /// In en, this message translates to:
  /// **'Cleared, not acknowledged'**
  String get statusClearedNotAcked;

  /// No description provided for @statusCleared.
  ///
  /// In en, this message translates to:
  /// **'Cleared'**
  String get statusCleared;

  /// No description provided for @acknowledge.
  ///
  /// In en, this message translates to:
  /// **'Acknowledge'**
  String get acknowledge;

  /// No description provided for @confirm.
  ///
  /// In en, this message translates to:
  /// **'Confirm'**
  String get confirm;

  /// No description provided for @falseAlarm.
  ///
  /// In en, this message translates to:
  /// **'False alarm'**
  String get falseAlarm;

  /// No description provided for @clipAndTimeline.
  ///
  /// In en, this message translates to:
  /// **'Clip and timeline ›'**
  String get clipAndTimeline;

  /// No description provided for @timelineLink.
  ///
  /// In en, this message translates to:
  /// **'Timeline ›'**
  String get timelineLink;

  /// No description provided for @visionObservation.
  ///
  /// In en, this message translates to:
  /// **'Vision observation'**
  String get visionObservation;

  /// No description provided for @birdTrack.
  ///
  /// In en, this message translates to:
  /// **'Bird track #{id}'**
  String birdTrack(String id);

  /// No description provided for @detectionLocation.
  ///
  /// In en, this message translates to:
  /// **'Detection location'**
  String get detectionLocation;

  /// No description provided for @positionOnly.
  ///
  /// In en, this message translates to:
  /// **'Position only — no camera snapshot was attached.'**
  String get positionOnly;

  /// No description provided for @boxPx.
  ///
  /// In en, this message translates to:
  /// **'Box: {box} px'**
  String boxPx(String box);

  /// No description provided for @noClip.
  ///
  /// In en, this message translates to:
  /// **'No short clip is attached to this alert.'**
  String get noClip;

  /// No description provided for @previewClip.
  ///
  /// In en, this message translates to:
  /// **'Preview short clip'**
  String get previewClip;

  /// No description provided for @demoClipDetails.
  ///
  /// In en, this message translates to:
  /// **'Demo clip details'**
  String get demoClipDetails;

  /// No description provided for @snapshotUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Snapshot unavailable'**
  String get snapshotUnavailable;

  /// No description provided for @bird.
  ///
  /// In en, this message translates to:
  /// **'Bird'**
  String get bird;

  /// No description provided for @healthAlertClip.
  ///
  /// In en, this message translates to:
  /// **'Health alert clip'**
  String get healthAlertClip;

  /// No description provided for @simulatorClip.
  ///
  /// In en, this message translates to:
  /// **'This is a simulator-only clip reference. No video file is stored for this alert.'**
  String get simulatorClip;

  /// No description provided for @clipLoadFailed.
  ///
  /// In en, this message translates to:
  /// **'Could not load the clip.'**
  String get clipLoadFailed;

  /// No description provided for @close.
  ///
  /// In en, this message translates to:
  /// **'Close'**
  String get close;

  /// No description provided for @evFanStopped.
  ///
  /// In en, this message translates to:
  /// **'Fan stopped'**
  String get evFanStopped;

  /// No description provided for @advFanStopped.
  ///
  /// In en, this message translates to:
  /// **'The fan is asked to turn but does not. Check its power and that nothing blocks it.'**
  String get advFanStopped;

  /// No description provided for @evFanStuckOn.
  ///
  /// In en, this message translates to:
  /// **'Fan will not stop'**
  String get evFanStuckOn;

  /// No description provided for @advFanStuckOn.
  ///
  /// In en, this message translates to:
  /// **'The fan keeps turning when it should stop. Check the fan wiring.'**
  String get advFanStuckOn;

  /// No description provided for @evPowerLoss.
  ///
  /// In en, this message translates to:
  /// **'Power lost'**
  String get evPowerLoss;

  /// No description provided for @advPowerLoss.
  ///
  /// In en, this message translates to:
  /// **'The 12 V supply is lost. The farm runs on its battery: check the power.'**
  String get advPowerLoss;

  /// No description provided for @evBatteryLow.
  ///
  /// In en, this message translates to:
  /// **'Battery low'**
  String get evBatteryLow;

  /// No description provided for @advBatteryLow.
  ///
  /// In en, this message translates to:
  /// **'The battery is getting low. Recharge it soon.'**
  String get advBatteryLow;

  /// No description provided for @evBatteryCritical.
  ///
  /// In en, this message translates to:
  /// **'Battery nearly empty'**
  String get evBatteryCritical;

  /// No description provided for @advBatteryCritical.
  ///
  /// In en, this message translates to:
  /// **'The battery is nearly empty. Recharge it now or the system will stop.'**
  String get advBatteryCritical;

  /// No description provided for @evSensorFailure.
  ///
  /// In en, this message translates to:
  /// **'No temperature sensor'**
  String get evSensorFailure;

  /// No description provided for @advSensorFailure.
  ///
  /// In en, this message translates to:
  /// **'No temperature reading can be trusted. The fan keeps its last speed: check the sensors.'**
  String get advSensorFailure;

  /// No description provided for @evSensorDegraded.
  ///
  /// In en, this message translates to:
  /// **'A sensor disagrees'**
  String get evSensorDegraded;

  /// No description provided for @advSensorDegraded.
  ///
  /// In en, this message translates to:
  /// **'The two sensors do not agree. The system uses the more reliable one: check them soon.'**
  String get advSensorDegraded;

  /// No description provided for @evHeatEmergency.
  ///
  /// In en, this message translates to:
  /// **'Dangerously hot'**
  String get evHeatEmergency;

  /// No description provided for @advHeatEmergency.
  ///
  /// In en, this message translates to:
  /// **'The air is dangerously hot for the chicks. The fan is at full speed: go to the pen now.'**
  String get advHeatEmergency;

  /// No description provided for @evColdEmergency.
  ///
  /// In en, this message translates to:
  /// **'Dangerously cold'**
  String get evColdEmergency;

  /// No description provided for @advColdEmergency.
  ///
  /// In en, this message translates to:
  /// **'The air is dangerously cold for the chicks. The fan is at its minimum: check the heating now.'**
  String get advColdEmergency;

  /// No description provided for @evHeatStress.
  ///
  /// In en, this message translates to:
  /// **'Too warm for the chicks'**
  String get evHeatStress;

  /// No description provided for @advHeatStress.
  ///
  /// In en, this message translates to:
  /// **'The pen is warmer than the chicks need. The fan turns faster.'**
  String get advHeatStress;

  /// No description provided for @evColdStress.
  ///
  /// In en, this message translates to:
  /// **'Too cold for the chicks'**
  String get evColdStress;

  /// No description provided for @advColdStress.
  ///
  /// In en, this message translates to:
  /// **'The pen is colder than the chicks need. This system does not control the heating: check the heater.'**
  String get advColdStress;

  /// No description provided for @evHighHumidity.
  ///
  /// In en, this message translates to:
  /// **'Humidity high'**
  String get evHighHumidity;

  /// No description provided for @advHighHumidity.
  ///
  /// In en, this message translates to:
  /// **'The air is too humid. Check the litter and the drinkers.'**
  String get advHighHumidity;

  /// No description provided for @evLowHumidity.
  ///
  /// In en, this message translates to:
  /// **'Humidity low'**
  String get evLowHumidity;

  /// No description provided for @advLowHumidity.
  ///
  /// In en, this message translates to:
  /// **'The air is too dry for the chicks.'**
  String get advLowHumidity;

  /// No description provided for @evEdgeSilent.
  ///
  /// In en, this message translates to:
  /// **'Farm box silent'**
  String get evEdgeSilent;

  /// No description provided for @advEdgeSilent.
  ///
  /// In en, this message translates to:
  /// **'The farm box sends nothing. The controller keeps the fan running on its own.'**
  String get advEdgeSilent;

  /// No description provided for @evSmsUnavailable.
  ///
  /// In en, this message translates to:
  /// **'SMS cannot be sent'**
  String get evSmsUnavailable;

  /// No description provided for @advSmsUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Alert SMS cannot be sent. Check the gateway phone and its credit.'**
  String get advSmsUnavailable;

  /// No description provided for @evFallbackMode.
  ///
  /// In en, this message translates to:
  /// **'Backup thermostat in charge'**
  String get evFallbackMode;

  /// No description provided for @advFallbackMode.
  ///
  /// In en, this message translates to:
  /// **'The controller runs a simple thermostat on its own until the farm box is back.'**
  String get advFallbackMode;

  /// No description provided for @evManualOverride.
  ///
  /// In en, this message translates to:
  /// **'Manual fan control'**
  String get evManualOverride;

  /// No description provided for @advManualOverride.
  ///
  /// In en, this message translates to:
  /// **'The fan is set by hand. Go back to automatic when you are done.'**
  String get advManualOverride;

  /// No description provided for @evHealthAlert.
  ///
  /// In en, this message translates to:
  /// **'A chick looks unusual'**
  String get evHealthAlert;

  /// No description provided for @advHealthAlert.
  ///
  /// In en, this message translates to:
  /// **'The camera noticed a chick that behaves differently from the others. Look at it: only you can tell.'**
  String get advHealthAlert;

  /// No description provided for @evBehaviourNotClimate.
  ///
  /// In en, this message translates to:
  /// **'Behaviour not explained by climate'**
  String get evBehaviourNotClimate;

  /// No description provided for @advBehaviourNotClimate.
  ///
  /// In en, this message translates to:
  /// **'The chicks behave in a way the temperature does not explain. Look at the pen.'**
  String get advBehaviourNotClimate;

  /// No description provided for @evCameraBlocked.
  ///
  /// In en, this message translates to:
  /// **'Camera blocked'**
  String get evCameraBlocked;

  /// No description provided for @advCameraBlocked.
  ///
  /// In en, this message translates to:
  /// **'No vision for now: uncover or clean the lens. Until it sees again, check the birds yourself.'**
  String get advCameraBlocked;

  /// No description provided for @evInternetLost.
  ///
  /// In en, this message translates to:
  /// **'Farm box offline (no internet)'**
  String get evInternetLost;

  /// No description provided for @advInternetLost.
  ///
  /// In en, this message translates to:
  /// **'The farm box lost the internet. The fan keeps running on its own; alerts go by SMS until it is back.'**
  String get advInternetLost;

  /// No description provided for @evChickInactive.
  ///
  /// In en, this message translates to:
  /// **'A chick is not moving'**
  String get evChickInactive;

  /// No description provided for @evChickIsolated.
  ///
  /// In en, this message translates to:
  /// **'A chick is alone'**
  String get evChickIsolated;

  /// No description provided for @evFlockHuddling.
  ///
  /// In en, this message translates to:
  /// **'The flock is huddling'**
  String get evFlockHuddling;

  /// No description provided for @evChickLame.
  ///
  /// In en, this message translates to:
  /// **'A chick is limping'**
  String get evChickLame;

  /// No description provided for @evChickFallen.
  ///
  /// In en, this message translates to:
  /// **'A chick is down'**
  String get evChickFallen;

  /// No description provided for @evOther.
  ///
  /// In en, this message translates to:
  /// **'Alert'**
  String get evOther;

  /// No description provided for @advOther.
  ///
  /// In en, this message translates to:
  /// **'Look at the details on the farm.'**
  String get advOther;

  /// No description provided for @alertTitle.
  ///
  /// In en, this message translates to:
  /// **'Alert'**
  String get alertTitle;

  /// No description provided for @began.
  ///
  /// In en, this message translates to:
  /// **'began {ago}'**
  String began(String ago);

  /// No description provided for @ackSnack.
  ///
  /// In en, this message translates to:
  /// **'Acknowledged. The SMS reminders stop.'**
  String get ackSnack;

  /// No description provided for @confirmSnack.
  ///
  /// In en, this message translates to:
  /// **'Confirmed. Thank you: this improves the detection.'**
  String get confirmSnack;

  /// No description provided for @rejectSnack.
  ///
  /// In en, this message translates to:
  /// **'Marked as a false alarm. Thank you.'**
  String get rejectSnack;

  /// No description provided for @buttonsDisabledOffline.
  ///
  /// In en, this message translates to:
  /// **'Buttons are disabled while the farm or this phone is offline.'**
  String get buttonsDisabledOffline;

  /// No description provided for @whatHappened.
  ///
  /// In en, this message translates to:
  /// **'What happened'**
  String get whatHappened;

  /// No description provided for @mediaNotAvailable.
  ///
  /// In en, this message translates to:
  /// **'The frame and clip of this alert are not available yet. They come with the next sync from the farm.'**
  String get mediaNotAvailable;

  /// No description provided for @theBird.
  ///
  /// In en, this message translates to:
  /// **'The bird'**
  String get theBird;

  /// No description provided for @birdHighlighted.
  ///
  /// In en, this message translates to:
  /// **'Bird #{id}, highlighted in red'**
  String birdHighlighted(String id);

  /// No description provided for @clipBefore.
  ///
  /// In en, this message translates to:
  /// **'Clip, {seconds} s before the alert'**
  String clipBefore(String seconds);

  /// No description provided for @stepOnset.
  ///
  /// In en, this message translates to:
  /// **'Problem began'**
  String get stepOnset;

  /// No description provided for @stepOnsetDetail.
  ///
  /// In en, this message translates to:
  /// **'First sign in the readings'**
  String get stepOnsetDetail;

  /// No description provided for @stepDetected.
  ///
  /// In en, this message translates to:
  /// **'Detected'**
  String get stepDetected;

  /// No description provided for @bySafetyController.
  ///
  /// In en, this message translates to:
  /// **'By the safety controller on the farm'**
  String get bySafetyController;

  /// No description provided for @byCamera.
  ///
  /// In en, this message translates to:
  /// **'By the camera'**
  String get byCamera;

  /// No description provided for @byAgent.
  ///
  /// In en, this message translates to:
  /// **'By the climate agent'**
  String get byAgent;

  /// No description provided for @byFarmer.
  ///
  /// In en, this message translates to:
  /// **'Reported by a farmer'**
  String get byFarmer;

  /// No description provided for @onTheFarm.
  ///
  /// In en, this message translates to:
  /// **'On the farm'**
  String get onTheFarm;

  /// No description provided for @stepAlerted.
  ///
  /// In en, this message translates to:
  /// **'Alert sent'**
  String get stepAlerted;

  /// No description provided for @stepAlertedDetail.
  ///
  /// In en, this message translates to:
  /// **'Push notification to the farm team'**
  String get stepAlertedDetail;

  /// No description provided for @stepDelivered.
  ///
  /// In en, this message translates to:
  /// **'Reached the phone'**
  String get stepDelivered;

  /// No description provided for @deliveredDetail.
  ///
  /// In en, this message translates to:
  /// **'On the farmer\'s phone'**
  String get deliveredDetail;

  /// No description provided for @deliveredAfter.
  ///
  /// In en, this message translates to:
  /// **'On the farmer\'s phone after {duration}'**
  String deliveredAfter(String duration);

  /// No description provided for @stepAcked.
  ///
  /// In en, this message translates to:
  /// **'Acknowledged'**
  String get stepAcked;

  /// No description provided for @byTheFarmer.
  ///
  /// In en, this message translates to:
  /// **'By the farmer'**
  String get byTheFarmer;

  /// No description provided for @byWho.
  ///
  /// In en, this message translates to:
  /// **'By {who}'**
  String byWho(String who);

  /// No description provided for @byYou.
  ///
  /// In en, this message translates to:
  /// **'By you'**
  String get byYou;

  /// No description provided for @stepConfirmed.
  ///
  /// In en, this message translates to:
  /// **'Confirmed'**
  String get stepConfirmed;

  /// No description provided for @stepFalseAlarm.
  ///
  /// In en, this message translates to:
  /// **'Marked as false alarm'**
  String get stepFalseAlarm;

  /// No description provided for @feedbackImproves.
  ///
  /// In en, this message translates to:
  /// **'Feedback improves the detection'**
  String get feedbackImproves;

  /// No description provided for @stepCleared.
  ///
  /// In en, this message translates to:
  /// **'Cleared'**
  String get stepCleared;

  /// No description provided for @stepClearedDetail.
  ///
  /// In en, this message translates to:
  /// **'The condition is gone'**
  String get stepClearedDetail;

  /// No description provided for @stepRecovered.
  ///
  /// In en, this message translates to:
  /// **'Back to normal'**
  String get stepRecovered;

  /// No description provided for @recoveredPlain.
  ///
  /// In en, this message translates to:
  /// **'Recovered'**
  String get recoveredPlain;

  /// No description provided for @recoveredAfter.
  ///
  /// In en, this message translates to:
  /// **'Recovered after {duration}'**
  String recoveredAfter(String duration);

  /// No description provided for @actionFanStage.
  ///
  /// In en, this message translates to:
  /// **'Fan stage {stage} ({pct} %)'**
  String actionFanStage(String stage, String pct);

  /// No description provided for @actionSms.
  ///
  /// In en, this message translates to:
  /// **'SMS sent'**
  String get actionSms;

  /// No description provided for @actionMinVent.
  ///
  /// In en, this message translates to:
  /// **'Fan held at minimum ventilation'**
  String get actionMinVent;

  /// No description provided for @actionFanBack.
  ///
  /// In en, this message translates to:
  /// **'Fan turning again'**
  String get actionFanBack;

  /// No description provided for @actionOther.
  ///
  /// In en, this message translates to:
  /// **'Automatic action on the farm'**
  String get actionOther;

  /// No description provided for @onlyFarmer.
  ///
  /// In en, this message translates to:
  /// **'Only the farmer can control the fan.'**
  String get onlyFarmer;

  /// No description provided for @commandsDisabled.
  ///
  /// In en, this message translates to:
  /// **'Commands are disabled while the farm or this phone is offline.'**
  String get commandsDisabled;

  /// No description provided for @fanSpeed.
  ///
  /// In en, this message translates to:
  /// **'Fan speed'**
  String get fanSpeed;

  /// No description provided for @presetMin.
  ///
  /// In en, this message translates to:
  /// **'Min'**
  String get presetMin;

  /// No description provided for @presetMax.
  ///
  /// In en, this message translates to:
  /// **'Max'**
  String get presetMax;

  /// No description provided for @setManual.
  ///
  /// In en, this message translates to:
  /// **'Set manual speed'**
  String get setManual;

  /// No description provided for @setFanQ.
  ///
  /// In en, this message translates to:
  /// **'Set the fan to {pct} %?'**
  String setFanQ(String pct);

  /// No description provided for @manualStays.
  ///
  /// In en, this message translates to:
  /// **'It stays in manual until you go back to AUTO. Safety limits still apply.'**
  String get manualStays;

  /// No description provided for @setTo.
  ///
  /// In en, this message translates to:
  /// **'Set to {pct} %'**
  String setTo(String pct);

  /// No description provided for @backToAuto.
  ///
  /// In en, this message translates to:
  /// **'Back to AUTO'**
  String get backToAuto;

  /// No description provided for @backToAutoQ.
  ///
  /// In en, this message translates to:
  /// **'Go back to AUTO?'**
  String get backToAutoQ;

  /// No description provided for @systemControlsAgain.
  ///
  /// In en, this message translates to:
  /// **'The system will control the fan again.'**
  String get systemControlsAgain;

  /// No description provided for @requested.
  ///
  /// In en, this message translates to:
  /// **'Requested'**
  String get requested;

  /// No description provided for @applied.
  ///
  /// In en, this message translates to:
  /// **'Applied'**
  String get applied;

  /// No description provided for @cancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get cancel;

  /// No description provided for @cmdPending.
  ///
  /// In en, this message translates to:
  /// **'Sending to the farm…'**
  String get cmdPending;

  /// No description provided for @cmdSent.
  ///
  /// In en, this message translates to:
  /// **'Sent, waiting for the controller…'**
  String get cmdSent;

  /// No description provided for @cmdApplied.
  ///
  /// In en, this message translates to:
  /// **'Applied'**
  String get cmdApplied;

  /// No description provided for @cmdClamped.
  ///
  /// In en, this message translates to:
  /// **'Applied, but safety limited the fan to {pct} %'**
  String cmdClamped(String pct);

  /// No description provided for @cmdUnconfirmed.
  ///
  /// In en, this message translates to:
  /// **'Sent, but the controller did not confirm it'**
  String get cmdUnconfirmed;

  /// No description provided for @cmdExpired.
  ///
  /// In en, this message translates to:
  /// **'Expired before reaching the farm. Not applied.'**
  String get cmdExpired;

  /// No description provided for @cmdRejected.
  ///
  /// In en, this message translates to:
  /// **'Rejected: {reason}'**
  String cmdRejected(String reason);

  /// No description provided for @noReasonGiven.
  ///
  /// In en, this message translates to:
  /// **'no reason given'**
  String get noReasonGiven;

  /// No description provided for @range6h.
  ///
  /// In en, this message translates to:
  /// **'6 h'**
  String get range6h;

  /// No description provided for @range24h.
  ///
  /// In en, this message translates to:
  /// **'24 h'**
  String get range24h;

  /// No description provided for @range7d.
  ///
  /// In en, this message translates to:
  /// **'7 d'**
  String get range7d;

  /// No description provided for @refresh.
  ///
  /// In en, this message translates to:
  /// **'Refresh'**
  String get refresh;

  /// No description provided for @historyFailed.
  ///
  /// In en, this message translates to:
  /// **'Could not load the history'**
  String get historyFailed;

  /// No description provided for @historyFailedMessage.
  ///
  /// In en, this message translates to:
  /// **'Check the connection, then pull down to try again.'**
  String get historyFailedMessage;

  /// No description provided for @noHistory.
  ///
  /// In en, this message translates to:
  /// **'No history yet'**
  String get noHistory;

  /// No description provided for @noHistoryMessage.
  ///
  /// In en, this message translates to:
  /// **'The farm saves a point every 5 minutes. Check back soon.'**
  String get noHistoryMessage;

  /// No description provided for @chartTemperature.
  ///
  /// In en, this message translates to:
  /// **'Temperature'**
  String get chartTemperature;

  /// No description provided for @chartActivity.
  ///
  /// In en, this message translates to:
  /// **'Flock: activity'**
  String get chartActivity;

  /// No description provided for @chartHuddling.
  ///
  /// In en, this message translates to:
  /// **'Flock: huddling'**
  String get chartHuddling;

  /// No description provided for @chartHelp.
  ///
  /// In en, this message translates to:
  /// **'Pinch or use the buttons to zoom, drag to move along the time, touch a curve to read it.'**
  String get chartHelp;

  /// No description provided for @inBandSummary.
  ///
  /// In en, this message translates to:
  /// **'Air temperature in the target band {pct} % of the last {span}.'**
  String inBandSummary(String pct, String span);

  /// No description provided for @targetBand.
  ///
  /// In en, this message translates to:
  /// **'Target band'**
  String get targetBand;

  /// No description provided for @zoomIn.
  ///
  /// In en, this message translates to:
  /// **'Zoom in'**
  String get zoomIn;

  /// No description provided for @resetZoom.
  ///
  /// In en, this message translates to:
  /// **'Reset the zoom'**
  String get resetZoom;

  /// No description provided for @chartStats.
  ///
  /// In en, this message translates to:
  /// **'min {min} · avg {avg} · max {max} {unit}'**
  String chartStats(String min, String avg, String max, String unit);

  /// No description provided for @demoPenSimulated.
  ///
  /// In en, this message translates to:
  /// **'Demo pen (simulated)'**
  String get demoPenSimulated;

  /// No description provided for @pilotFarm.
  ///
  /// In en, this message translates to:
  /// **'Zaghouan pilot farm'**
  String get pilotFarm;

  /// No description provided for @zoneN.
  ///
  /// In en, this message translates to:
  /// **'Zone {zone}'**
  String zoneN(String zone);

  /// No description provided for @noTelemetry.
  ///
  /// In en, this message translates to:
  /// **'No telemetry'**
  String get noTelemetry;

  /// No description provided for @systemHealthy.
  ///
  /// In en, this message translates to:
  /// **'System healthy'**
  String get systemHealthy;

  /// No description provided for @needsAttention.
  ///
  /// In en, this message translates to:
  /// **'Needs attention'**
  String get needsAttention;

  /// No description provided for @lastUpdate.
  ///
  /// In en, this message translates to:
  /// **'Last update {ago}'**
  String lastUpdate(String ago);

  /// No description provided for @devices.
  ///
  /// In en, this message translates to:
  /// **'Devices & connections'**
  String get devices;

  /// No description provided for @edgeGateway.
  ///
  /// In en, this message translates to:
  /// **'Edge gateway'**
  String get edgeGateway;

  /// No description provided for @waitingFirstTelemetry.
  ///
  /// In en, this message translates to:
  /// **'Waiting for first telemetry'**
  String get waitingFirstTelemetry;

  /// No description provided for @lastSeen.
  ///
  /// In en, this message translates to:
  /// **'Last seen {ago}'**
  String lastSeen(String ago);

  /// No description provided for @linkConnecting.
  ///
  /// In en, this message translates to:
  /// **'Connecting'**
  String get linkConnecting;

  /// No description provided for @linkOnline.
  ///
  /// In en, this message translates to:
  /// **'Online'**
  String get linkOnline;

  /// No description provided for @linkPhoneOffline.
  ///
  /// In en, this message translates to:
  /// **'Phone offline'**
  String get linkPhoneOffline;

  /// No description provided for @linkFarmOffline.
  ///
  /// In en, this message translates to:
  /// **'Farm offline'**
  String get linkFarmOffline;

  /// No description provided for @climateSensors.
  ///
  /// In en, this message translates to:
  /// **'Climate sensors'**
  String get climateSensors;

  /// No description provided for @noSensorReading.
  ///
  /// In en, this message translates to:
  /// **'No sensor reading received'**
  String get noSensorReading;

  /// No description provided for @tempHumidity.
  ///
  /// In en, this message translates to:
  /// **'Temperature and humidity · {status}'**
  String tempHumidity(String status);

  /// No description provided for @ventilationFan.
  ///
  /// In en, this message translates to:
  /// **'Ventilation fan'**
  String get ventilationFan;

  /// No description provided for @waitingController.
  ///
  /// In en, this message translates to:
  /// **'Waiting for controller telemetry'**
  String get waitingController;

  /// No description provided for @appliedOutput.
  ///
  /// In en, this message translates to:
  /// **'Applied output {pct}%'**
  String appliedOutput(String pct);

  /// No description provided for @mainsPower.
  ///
  /// In en, this message translates to:
  /// **'Mains power'**
  String get mainsPower;

  /// No description provided for @powerAvailable.
  ///
  /// In en, this message translates to:
  /// **'Power available at the controller'**
  String get powerAvailable;

  /// No description provided for @powerLossReported.
  ///
  /// In en, this message translates to:
  /// **'Power loss reported by the controller'**
  String get powerLossReported;

  /// No description provided for @available.
  ///
  /// In en, this message translates to:
  /// **'Available'**
  String get available;

  /// No description provided for @unavailable.
  ///
  /// In en, this message translates to:
  /// **'Unavailable'**
  String get unavailable;

  /// No description provided for @batteryPack.
  ///
  /// In en, this message translates to:
  /// **'Battery (12 V pack)'**
  String get batteryPack;

  /// No description provided for @batteryNotMeasured.
  ///
  /// In en, this message translates to:
  /// **'Not measured by this controller'**
  String get batteryNotMeasured;

  /// No description provided for @batteryDetail.
  ///
  /// In en, this message translates to:
  /// **'{volts} V. Recharge below 11.1 V; an SMS goes out at 10.5 V.'**
  String batteryDetail(String volts);

  /// No description provided for @batteryNotFitted.
  ///
  /// In en, this message translates to:
  /// **'Not fitted'**
  String get batteryNotFitted;

  /// No description provided for @batteryCritical.
  ///
  /// In en, this message translates to:
  /// **'Critical'**
  String get batteryCritical;

  /// No description provided for @batteryLowLabel.
  ///
  /// In en, this message translates to:
  /// **'Low'**
  String get batteryLowLabel;

  /// No description provided for @batteryGood.
  ///
  /// In en, this message translates to:
  /// **'Good'**
  String get batteryGood;

  /// No description provided for @visionCamera.
  ///
  /// In en, this message translates to:
  /// **'Vision camera'**
  String get visionCamera;

  /// No description provided for @camAnalysing.
  ///
  /// In en, this message translates to:
  /// **'Analysing'**
  String get camAnalysing;

  /// No description provided for @camStale.
  ///
  /// In en, this message translates to:
  /// **'Stale'**
  String get camStale;

  /// No description provided for @camBadImage.
  ///
  /// In en, this message translates to:
  /// **'Bad image'**
  String get camBadImage;

  /// No description provided for @camBirdsMissing.
  ///
  /// In en, this message translates to:
  /// **'Birds missing'**
  String get camBirdsMissing;

  /// No description provided for @camNotConnected.
  ///
  /// In en, this message translates to:
  /// **'Not connected'**
  String get camNotConnected;

  /// No description provided for @camNoData.
  ///
  /// In en, this message translates to:
  /// **'No data'**
  String get camNoData;

  /// No description provided for @camDetailOk.
  ///
  /// In en, this message translates to:
  /// **'{birds} birds seen, analysis {age} s old'**
  String camDetailOk(String birds, String age);

  /// No description provided for @camNoVision60.
  ///
  /// In en, this message translates to:
  /// **'No vision message for over 60 s'**
  String get camNoVision60;

  /// No description provided for @camImageIgnored.
  ///
  /// In en, this message translates to:
  /// **'Image too dark or changing: indices ignored'**
  String get camImageIgnored;

  /// No description provided for @camNoDataBox.
  ///
  /// In en, this message translates to:
  /// **'No camera data has reached the farm box yet'**
  String get camNoDataBox;

  /// No description provided for @camWaitingFirst.
  ///
  /// In en, this message translates to:
  /// **'Waiting for the first vision message'**
  String get camWaitingFirst;

  /// No description provided for @farmFootnote.
  ///
  /// In en, this message translates to:
  /// **'Statuses come from the latest edge telemetry. The camera status comes from the vision messages the farm box received (contract v1). This pilot runs on a battery: there is no mains to watch.'**
  String get farmFootnote;

  /// No description provided for @sensorHealthy.
  ///
  /// In en, this message translates to:
  /// **'Healthy'**
  String get sensorHealthy;

  /// No description provided for @sensorDegraded.
  ///
  /// In en, this message translates to:
  /// **'Degraded'**
  String get sensorDegraded;

  /// No description provided for @sensorNoReadings.
  ///
  /// In en, this message translates to:
  /// **'No readings'**
  String get sensorNoReadings;

  /// No description provided for @sensorUnknown.
  ///
  /// In en, this message translates to:
  /// **'Unknown'**
  String get sensorUnknown;

  /// No description provided for @weatherTomorrow.
  ///
  /// In en, this message translates to:
  /// **'Tomorrow\'s weather'**
  String get weatherTomorrow;

  /// No description provided for @weatherMinMax.
  ///
  /// In en, this message translates to:
  /// **'Min {min} °C · Max {max} °C'**
  String weatherMinMax(String min, String max);

  /// No description provided for @weatherPushTitle.
  ///
  /// In en, this message translates to:
  /// **'Weather warning for tomorrow'**
  String get weatherPushTitle;

  /// No description provided for @weatherHeat.
  ///
  /// In en, this message translates to:
  /// **'Tomorrow up to {max} °C: heat risk. Check the fan and keep the drinkers full early in the day.'**
  String weatherHeat(String max);

  /// No description provided for @weatherCold.
  ///
  /// In en, this message translates to:
  /// **'Tomorrow down to {min} °C: cold night. Check the farm heater and close the draughts this evening.'**
  String weatherCold(String min);

  /// No description provided for @weatherNoWarning.
  ///
  /// In en, this message translates to:
  /// **'No heat or cold warning for tomorrow.'**
  String get weatherNoWarning;

  /// No description provided for @weatherNoData.
  ///
  /// In en, this message translates to:
  /// **'Tomorrow\'s forecast is not available yet.'**
  String get weatherNoData;

  /// No description provided for @weatherUpdated.
  ///
  /// In en, this message translates to:
  /// **'Forecast updated {ago}'**
  String weatherUpdated(String ago);

  /// No description provided for @weatherStale.
  ///
  /// In en, this message translates to:
  /// **'Old forecast: the farm has had no internet since then.'**
  String get weatherStale;

  /// No description provided for @weatherAdviceOnly.
  ///
  /// In en, this message translates to:
  /// **'Advice only: the fan control does not use it.'**
  String get weatherAdviceOnly;

  /// No description provided for @whyButton.
  ///
  /// In en, this message translates to:
  /// **'Why?'**
  String get whyButton;

  /// No description provided for @whyTitle.
  ///
  /// In en, this message translates to:
  /// **'Why {pct} %?'**
  String whyTitle(String pct);

  /// No description provided for @whyAboveBand.
  ///
  /// In en, this message translates to:
  /// **'{pct} % because {t} °C > band max {hi} °C (age {age} d)'**
  String whyAboveBand(String pct, String t, String hi, String age);

  /// No description provided for @whyAboveThreshold.
  ///
  /// In en, this message translates to:
  /// **'{pct} % because {t} °C > {thr} °C, the step-up point (band {lo}–{hi} °C, age {age} d)'**
  String whyAboveThreshold(
    String pct,
    String t,
    String thr,
    String lo,
    String hi,
    String age,
  );

  /// No description provided for @whyBelow.
  ///
  /// In en, this message translates to:
  /// **'{pct} % because {t} °C < {thr} °C, the step-down point (age {age} d)'**
  String whyBelow(String pct, String t, String thr, String age);

  /// No description provided for @whyCold.
  ///
  /// In en, this message translates to:
  /// **'{pct} % (minimum ventilation) because {t} °C < band min {lo} °C (age {age} d)'**
  String whyCold(String pct, String t, String lo, String age);

  /// No description provided for @whyHumid.
  ///
  /// In en, this message translates to:
  /// **'{pct} % because humidity {rh} % > {rhMax} % (age {age} d)'**
  String whyHumid(String pct, String rh, String rhMax, String age);

  /// No description provided for @whyRise.
  ///
  /// In en, this message translates to:
  /// **'{pct} % because a rise is expected: {t} °C now (age {age} d)'**
  String whyRise(String pct, String t, String age);

  /// No description provided for @whyFall.
  ///
  /// In en, this message translates to:
  /// **'{pct} % because a fall is expected: {t} °C now (age {age} d)'**
  String whyFall(String pct, String t, String age);

  /// No description provided for @whyDwell.
  ///
  /// In en, this message translates to:
  /// **'{pct} % kept: the fan changed less than {min} min ago ({t} °C)'**
  String whyDwell(String pct, String min, String t);

  /// No description provided for @whyInBand.
  ///
  /// In en, this message translates to:
  /// **'{pct} % because {t} °C is within the band {lo}–{hi} °C (age {age} d)'**
  String whyInBand(String pct, String t, String lo, String hi, String age);

  /// No description provided for @whyHold.
  ///
  /// In en, this message translates to:
  /// **'{pct} % kept: {t} °C, band {lo}–{hi} °C (age {age} d)'**
  String whyHold(String pct, String t, String lo, String hi, String age);

  /// No description provided for @whyBehaviour.
  ///
  /// In en, this message translates to:
  /// **'{pct} % because the chicks\' behaviour on camera confirms it ({t} °C, age {age} d)'**
  String whyBehaviour(String pct, String t, String age);

  /// No description provided for @whyNoSensor.
  ///
  /// In en, this message translates to:
  /// **'No valid temperature reading: the fan keeps its setting.'**
  String get whyNoSensor;

  /// No description provided for @whyManual.
  ///
  /// In en, this message translates to:
  /// **'Manual mode: this is advice only.'**
  String get whyManual;

  /// No description provided for @whyFeltNoteText.
  ///
  /// In en, this message translates to:
  /// **'Felt temperature (air {air} °C, humidity {rh} %), which the fan control uses.'**
  String whyFeltNoteText(String air, String rh);

  /// No description provided for @whyNone.
  ///
  /// In en, this message translates to:
  /// **'No decision recorded yet.'**
  String get whyNone;

  /// No description provided for @fanDecisions.
  ///
  /// In en, this message translates to:
  /// **'Fan changes'**
  String get fanDecisions;

  /// No description provided for @tabAssistant.
  ///
  /// In en, this message translates to:
  /// **'Assistant'**
  String get tabAssistant;

  /// No description provided for @assistantIntro.
  ///
  /// In en, this message translates to:
  /// **'Ask about your farm. I answer only from the farm\'s own data, and I never change the fan.'**
  String get assistantIntro;

  /// No description provided for @assistantReadOnly.
  ///
  /// In en, this message translates to:
  /// **'Read only'**
  String get assistantReadOnly;

  /// No description provided for @askTemperature.
  ///
  /// In en, this message translates to:
  /// **'Current temperature'**
  String get askTemperature;

  /// No description provided for @askFan.
  ///
  /// In en, this message translates to:
  /// **'Fan status'**
  String get askFan;

  /// No description provided for @askAlerts.
  ///
  /// In en, this message translates to:
  /// **'Active alerts'**
  String get askAlerts;

  /// No description provided for @askWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'What should I do now?'**
  String get askWhatToDo;

  /// No description provided for @askTomorrow.
  ///
  /// In en, this message translates to:
  /// **'Tomorrow\'s weather'**
  String get askTomorrow;

  /// No description provided for @assistantEmpty.
  ///
  /// In en, this message translates to:
  /// **'Tap a question above.'**
  String get assistantEmpty;

  /// No description provided for @assistantLoading.
  ///
  /// In en, this message translates to:
  /// **'Loading the advice…'**
  String get assistantLoading;

  /// No description provided for @ansNoReading.
  ///
  /// In en, this message translates to:
  /// **'I have no reading from the farm yet.'**
  String get ansNoReading;

  /// No description provided for @ansAir.
  ///
  /// In en, this message translates to:
  /// **'The air in the pen is {temp} °C.'**
  String ansAir(String temp);

  /// No description provided for @ansBand.
  ///
  /// In en, this message translates to:
  /// **'Today the chicks need {low} to {high} °C: {position}.'**
  String ansBand(String low, String high, String position);

  /// No description provided for @ansHumidity.
  ///
  /// In en, this message translates to:
  /// **'Humidity is {rh} %.'**
  String ansHumidity(String rh);

  /// No description provided for @ansNoAir.
  ///
  /// In en, this message translates to:
  /// **'No temperature can be trusted right now: the sensors have a problem.'**
  String get ansNoAir;

  /// No description provided for @ansLastReading.
  ///
  /// In en, this message translates to:
  /// **'Last reading {ago}.'**
  String ansLastReading(String ago);

  /// No description provided for @ansStale.
  ///
  /// In en, this message translates to:
  /// **'Careful: the farm has not reported since {ago}. This may be out of date.'**
  String ansStale(String ago);

  /// No description provided for @ansStaleNever.
  ///
  /// In en, this message translates to:
  /// **'Careful: the farm is not reporting. This may be out of date.'**
  String get ansStaleNever;

  /// No description provided for @ansFanRuns.
  ///
  /// In en, this message translates to:
  /// **'The fan runs at {pct} %.'**
  String ansFanRuns(String pct);

  /// No description provided for @ansFanStill.
  ///
  /// In en, this message translates to:
  /// **'The fan is stopped.'**
  String get ansFanStill;

  /// No description provided for @ansFanRpm.
  ///
  /// In en, this message translates to:
  /// **'It turns at {rpm} rpm.'**
  String ansFanRpm(String rpm);

  /// No description provided for @ansFanMode.
  ///
  /// In en, this message translates to:
  /// **'Mode: {mode}.'**
  String ansFanMode(String mode);

  /// No description provided for @ansFanReadOnly.
  ///
  /// In en, this message translates to:
  /// **'I cannot change the fan: use the Control tab for that.'**
  String get ansFanReadOnly;

  /// No description provided for @ansNoAlerts.
  ///
  /// In en, this message translates to:
  /// **'No alert is open.'**
  String get ansNoAlerts;

  /// No description provided for @ansAlertCount.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{One alert is open:} other{{count} alerts are open:}}'**
  String ansAlertCount(int count);

  /// No description provided for @ansAlertLine.
  ///
  /// In en, this message translates to:
  /// **'{name} ({priority}), since {ago}'**
  String ansAlertLine(String name, String priority, String ago);

  /// No description provided for @ansTomorrow.
  ///
  /// In en, this message translates to:
  /// **'Tomorrow: minimum {min} °C, maximum {max} °C.'**
  String ansTomorrow(String min, String max);

  /// No description provided for @todoTooHot.
  ///
  /// In en, this message translates to:
  /// **'Too hot'**
  String get todoTooHot;

  /// No description provided for @todoTooCold.
  ///
  /// In en, this message translates to:
  /// **'Too cold'**
  String get todoTooCold;

  /// No description provided for @todoNoData.
  ///
  /// In en, this message translates to:
  /// **'No live data'**
  String get todoNoData;

  /// No description provided for @todoAllClear.
  ///
  /// In en, this message translates to:
  /// **'All is well'**
  String get todoAllClear;

  /// No description provided for @readAloud.
  ///
  /// In en, this message translates to:
  /// **'Read aloud'**
  String get readAloud;

  /// No description provided for @stopReading.
  ///
  /// In en, this message translates to:
  /// **'Stop reading'**
  String get stopReading;

  /// No description provided for @readAloudUnavailable.
  ///
  /// In en, this message translates to:
  /// **'This phone has no voice for this language.'**
  String get readAloudUnavailable;

  /// No description provided for @spokenDegrees.
  ///
  /// In en, this message translates to:
  /// **'degrees'**
  String get spokenDegrees;

  /// No description provided for @spokenPercent.
  ///
  /// In en, this message translates to:
  /// **'percent'**
  String get spokenPercent;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['ar', 'en'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'ar':
      return AppLocalizationsAr();
    case 'en':
      return AppLocalizationsEn();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
