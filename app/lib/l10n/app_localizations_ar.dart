// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Arabic (`ar`).
class AppLocalizationsAr extends AppLocalizations {
  AppLocalizationsAr([String locale = 'ar']) : super(locale);

  @override
  String get appTitle => 'الحارس الذكي للدواجن';

  @override
  String get appTitleDemo => 'مزرعة تجريبية';

  @override
  String get loginTagline => 'المناخ والتنبيهات والكاميرا لقطيعك';

  @override
  String get email => 'البريد الإلكتروني';

  @override
  String get password => 'كلمة المرور';

  @override
  String get showPassword => 'إظهار كلمة المرور';

  @override
  String get hidePassword => 'إخفاء كلمة المرور';

  @override
  String get signIn => 'تسجيل الدخول';

  @override
  String get signInFailed =>
      'تعذّر تسجيل الدخول. تحقّق من البريد الإلكتروني وكلمة المرور.';

  @override
  String get or => 'أو';

  @override
  String get tryDemo => 'جرّب المزرعة التجريبية';

  @override
  String get demoHint =>
      'يوم محاكى فيه عطل في المروحة وتنبيه من الكاميرا. لا حاجة إلى حساب، ولا بيانات حقيقية.';

  @override
  String get language => 'اللغة';

  @override
  String get tabLive => 'مباشر';

  @override
  String get tabCamera => 'الكاميرا';

  @override
  String get tabAlerts => 'التنبيهات';

  @override
  String get tabHistory => 'السجل';

  @override
  String get tabControl => 'التحكم';

  @override
  String get farmStatus => 'حالة المزرعة';

  @override
  String get more => 'المزيد';

  @override
  String get themeSystem => 'المظهر: مثل الهاتف';

  @override
  String get themeLight => 'المظهر: فاتح';

  @override
  String get themeDark => 'المظهر: داكن';

  @override
  String get demoStart => 'وضع العرض التجريبي';

  @override
  String get demoLeave => 'الخروج من العرض التجريبي';

  @override
  String get backToSignIn => 'العودة إلى تسجيل الدخول';

  @override
  String get signOut => 'تسجيل الخروج';

  @override
  String get demoBanner =>
      'عرض تجريبي: يوم محاكى، كل ثانية فيه تساوي دقيقتين. لا بيانات حقيقية.';

  @override
  String get leave => 'خروج';

  @override
  String get refreshFailed => 'تعذّر التحديث. تحقّق من الاتصال.';

  @override
  String get sent => 'تم الإرسال';

  @override
  String get notSent => 'لم يُرسَل. تحقّق من الاتصال وحاول مرة أخرى.';

  @override
  String get loading => 'جارٍ التحميل';

  @override
  String get justNow => 'الآن';

  @override
  String minutesAgo(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count دقيقة',
      few: '$count دقائق',
      two: 'دقيقتين',
      one: 'دقيقة',
    );
    return 'منذ $_temp0';
  }

  @override
  String hoursAgo(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count ساعة',
      few: '$count ساعات',
      two: 'ساعتين',
      one: 'ساعة',
    );
    return 'منذ $_temp0';
  }

  @override
  String daysAgo(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count يومًا',
      few: '$count أيام',
      two: 'يومين',
      one: 'يوم',
    );
    return 'منذ $_temp0';
  }

  @override
  String get underASecond => 'أقل من ثانية';

  @override
  String durSeconds(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count ثانية',
      few: '$count ثوانٍ',
      two: 'ثانيتين',
      one: 'ثانية',
    );
    return '$_temp0';
  }

  @override
  String durMinutes(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count دقيقة',
      few: '$count دقائق',
      two: 'دقيقتين',
      one: 'دقيقة',
    );
    return '$_temp0';
  }

  @override
  String durHours(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count ساعة',
      few: '$count ساعات',
      two: 'ساعتين',
      one: 'ساعة',
    );
    return '$_temp0';
  }

  @override
  String durJoin(String first, String second) {
    return '$first و$second';
  }

  @override
  String get phoneOffline => 'لا يوجد اتصال على هذا الهاتف. الأوامر معطّلة.';

  @override
  String phoneOfflineSince(String since) {
    return 'لا يوجد اتصال على هذا الهاتف. آخر بيانات من $since. الأوامر معطّلة.';
  }

  @override
  String get farmNoData => 'لم تصل أي بيانات من المزرعة بعد. الأوامر معطّلة.';

  @override
  String farmOfflineSince(String since) {
    return 'المزرعة غير متصلة منذ $since. تواصل المروحة العمل وحدها. الأوامر معطّلة.';
  }

  @override
  String get waitingFarmTitle => 'في انتظار المزرعة';

  @override
  String get waitingFarmMessage =>
      'تظهر القراءات هنا فور وصول أول تحديث من المزرعة.';

  @override
  String updatedAt(String time) {
    return 'آخر تحديث $time';
  }

  @override
  String get airTemperature => 'حرارة الهواء';

  @override
  String get feltTemperature => 'الحرارة المحسوسة';

  @override
  String get air => 'الهواء';

  @override
  String get humidity => 'الرطوبة';

  @override
  String get chickAge => 'عمر الكتاكيت';

  @override
  String dayN(String day) {
    return 'اليوم $day';
  }

  @override
  String get target => 'الهدف';

  @override
  String bandRange(String low, String high) {
    return 'المجال من $low إلى $high °م';
  }

  @override
  String alarmStrip(int count, String list) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count إنذارًا',
      few: '$count إنذارات',
      two: 'إنذاران',
      one: 'إنذار',
    );
    return '$_temp0: $list';
  }

  @override
  String get celsius => '°م';

  @override
  String get fan => 'المروحة';

  @override
  String rpm(String value) {
    return '$value دورة في الدقيقة';
  }

  @override
  String get running => 'تعمل';

  @override
  String get stopped => 'متوقفة';

  @override
  String whyFan(String pct) {
    return 'لماذا المروحة على $pct %';
  }

  @override
  String get modeNoteFallback =>
      'صندوق المزرعة لا يرسل شيئًا، لذلك يشغّل المتحكم في المزرعة منظّم حرارة بسيطًا وحده.';

  @override
  String get modeNoteManual =>
      'ضبط المربّي المروحة يدويًا. تبقى كذلك حتى يعيدها أحد إلى الوضع التلقائي.';

  @override
  String get agentNotDecided => 'لم يتخذ نظام التحكم في المناخ قرارًا بعد.';

  @override
  String askedApplied(String asked, String applied) {
    return 'المطلوب $asked %، والمطبَّق $applied %.';
  }

  @override
  String climateCold(String felt, String low, String high) {
    return 'الحرارة المحسوسة $felt °م، وهي أقل من المجال المناسب ($low إلى $high °م): تبقى المروحة منخفضة لتبقى الكتاكيت دافئة.';
  }

  @override
  String climateOk(String felt, String low, String high) {
    return 'الحرارة المحسوسة $felt °م، وهي داخل المجال المناسب ($low إلى $high °م): تجدّد المروحة الهواء دون تبريد زائد.';
  }

  @override
  String climateHot(String felt, String low, String high) {
    return 'الحرارة المحسوسة $felt °م، وهي أعلى من المجال المناسب ($low إلى $high °م): تدور المروحة أسرع لتبريد الكتاكيت.';
  }

  @override
  String get flockFromCamera => 'القطيع، حسب الكاميرا';

  @override
  String birdsSeen(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count طائرًا مرئيًا',
      few: '$count طيور مرئية',
      two: 'طائران مرئيان',
      one: 'طائر واحد مرئي',
      zero: 'لا طيور مرئية',
    );
    return '$_temp0';
  }

  @override
  String activityPct(String pct) {
    return 'النشاط $pct %';
  }

  @override
  String get huddlingCold => 'متجمّعة: قد تشعر بالبرد';

  @override
  String get wallsHot => 'قرب الجدران: قد تشعر بالحر';

  @override
  String get visionNoRecent => 'لا يوجد تحليل حديث من الكاميرا';

  @override
  String get visionPoorImage => 'الصورة غير واضحة بما يكفي للحكم';

  @override
  String get visionMissingBirds => 'الكاميرا لا ترى كل الطيور';

  @override
  String get visionNoData => 'لا توجد بيانات من الكاميرا بعد';

  @override
  String get mainsOk => 'الكهرباء متوفرة';

  @override
  String get mainsLost => 'انقطعت الكهرباء';

  @override
  String batteryV(String volts) {
    return 'البطارية $volts فولت';
  }

  @override
  String get sensorsOk => 'المستشعرات سليمة';

  @override
  String get sensorsDegraded => 'خلل في أحد المستشعرات';

  @override
  String get sensorsFailed => 'المستشعرات معطّلة';

  @override
  String get sensorsUnknown => 'حالة المستشعرات غير معروفة';

  @override
  String get bandFarBelow => 'أقل بكثير من المجال';

  @override
  String get bandBelow => 'أقل من المجال';

  @override
  String get bandInside => 'داخل المجال';

  @override
  String get bandAbove => 'أعلى من المجال';

  @override
  String get bandFarAbove => 'أعلى بكثير من المجال';

  @override
  String get noReading => 'لا توجد قراءة';

  @override
  String get modeAuto => 'تلقائي';

  @override
  String get modeManual => 'يدوي';

  @override
  String get modeFallback => 'احتياطي';

  @override
  String get modeUnknown => '؟';

  @override
  String get safetyColdLockoutTitle => 'حماية من البرد';

  @override
  String get safetyColdLockout =>
      'الهواء بارد جدًا على الكتاكيت، لذلك تبقى المروحة على أدنى تهوية.';

  @override
  String get safetyHeatEmergencyTitle => 'طوارئ الحرارة';

  @override
  String get safetyHeatEmergency =>
      'الهواء حار بشكل خطير، لذلك تعمل المروحة بأقصى سرعة.';

  @override
  String get safetyMinVentTitle => 'الحد الأدنى للتهوية';

  @override
  String get safetyMinVent =>
      'تحتاج الكتاكيت دائمًا إلى هواء نقي، لذلك لا يمكن خفض المروحة أكثر في هذا العمر.';

  @override
  String get safetyMaxFanTitle => 'حدّ تيار الهواء';

  @override
  String get safetyMaxFan =>
      'يجب ألا تتعرض الكتاكيت الصغيرة لتيار هواء قوي، لذلك لا يمكن رفع المروحة أكثر في هذا العمر.';

  @override
  String get safetySlewTitle => 'تغيير تدريجي';

  @override
  String get safetySlew => 'تتغير سرعة المروحة خطوة بخطوة، وما زالت في الطريق.';

  @override
  String get safetyNoSensorTitle => 'لا يوجد مستشعر صالح';

  @override
  String get safetyNoSensor =>
      'لا يمكن الوثوق بأي مستشعر حرارة، لذلك تحافظ المروحة على آخر سرعة.';

  @override
  String get safetyOtherTitle => 'قاعدة أمان';

  @override
  String get safetyOther => 'غيّرت قاعدة أمان سرعة المروحة.';

  @override
  String get flockBehaviour => 'سلوك القطيع';

  @override
  String get cameraHealthAlerts => 'تنبيهات صحية من الكاميرا';

  @override
  String activeCount(int count) {
    return 'النشطة: $count';
  }

  @override
  String get noUnusualChicken =>
      'لم يظهر أي كتكوت بشكل غير عادي. عندما يحدث ذلك، يظهر هنا مقطع قصير وصورة يُبرز فيها الكتكوت، لتؤكد التنبيه أو ترفضه. التطبيق لا يسمّي أي مرض أبدًا.';

  @override
  String get imagesPrivate =>
      'الصور لأعضاء هذه المزرعة فقط: تحتاج إلى تسجيل دخولك، أو إلى مفتاح كاميرا المزرعة على شبكة المزرعة. لا تُنشر أبدًا.';

  @override
  String get cameraLive => 'مباشر';

  @override
  String get latestPhoto => 'آخر صورة';

  @override
  String get hideBoxes => 'إخفاء الإطارات';

  @override
  String get showBoxes => 'إظهار الإطارات';

  @override
  String get cameraOffline => 'الكاميرا غير متصلة';

  @override
  String get notOnFarmNetwork => 'لست على شبكة المزرعة';

  @override
  String get cameraOfflineMessage =>
      'لا توجد صورة منذ بضع ثوانٍ. التحكم في المروحة لا يعتمد على الكاميرا.';

  @override
  String get notOnFarmNetworkMessage =>
      'الفيديو المباشر يعمل على شبكة الواي فاي في المزرعة. نعرض آخر صورة بدلًا منه.';

  @override
  String get demoPen => 'الحظيرة التجريبية';

  @override
  String get liveFromFarm => 'مباشر من المزرعة';

  @override
  String get boxesFromVision => 'الإطارات من آخر تحليل للكاميرا';

  @override
  String get noCameraPhoto => 'لا توجد صورة من الكاميرا بعد';

  @override
  String get noCameraPhotoMessage =>
      'بعد توصيل الكاميرا، ترسل المزرعة صورة صغيرة كل 5 دقائق، وصورة مع كل تنبيه من الكاميرا.';

  @override
  String get photoOfAlert => 'صورة تنبيه من الكاميرا';

  @override
  String get latestPhotoEvery5 => 'آخر صورة، كل 5 دقائق';

  @override
  String birdsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count طائرًا',
      few: '$count طيور',
      two: 'طائران',
      one: 'طائر واحد',
      zero: 'لا طيور',
    );
    return '$_temp0';
  }

  @override
  String noNewPhoto(int minutes) {
    return 'لا صورة جديدة منذ $minutes دقيقة: قد تكون الكاميرا أو صندوق المزرعة غير متصلين.';
  }

  @override
  String get liveNeedsFarmNetwork =>
      'الفيديو المباشر يحتاج إلى شبكة المزرعة: الخطة السحابية المجانية لا تبث الفيديو.';

  @override
  String get visionStale =>
      'تحليل الكاميرا متوقف: لا تحليل منذ أكثر من 60 ثانية. أرقام السلوك متوقفة مؤقتًا، والمروحة تتبع الحرارة فقط.';

  @override
  String visionStaleAge(int seconds) {
    return 'تحليل الكاميرا متوقف: لا تحليل منذ أكثر من 60 ثانية ($seconds ثانية). أرقام السلوك متوقفة مؤقتًا، والمروحة تتبع الحرارة فقط.';
  }

  @override
  String qualityIgnored(String reason) {
    return '$reason. نتجاهل أرقام السلوك حتى تتحسن الصورة.';
  }

  @override
  String get l3ActiveTip =>
      'يمكن لسلوك القطيع أن يغيّر المروحة بدرجة واحدة فقط، ولا يقرر وحده أبدًا.';

  @override
  String get l3ShadowTip =>
      'وضع المراقبة: يُسجَّل سلوك القطيع ويُقارَن، ولا يحرّك المروحة أبدًا.';

  @override
  String get l3Active => 'أثر السلوك: مفعّل';

  @override
  String get l3Shadow => 'أثر السلوك: مراقبة';

  @override
  String get liveBadge => 'مباشر';

  @override
  String get liveBadgeDemo => 'مباشر · تجريبي';

  @override
  String get liveBadgeBackup => 'مباشر · الخادم الاحتياطي';

  @override
  String get liveFromBackup =>
      'بث مباشر من الخادم الاحتياطي: صندوق المزرعة متوقف';

  @override
  String get tryAgain => 'حاول مرة أخرى';

  @override
  String get behBirds => 'الطيور المرئية';

  @override
  String get behBirdsCaption => 'حسب الكاميرا';

  @override
  String get behActivity => 'النشاط';

  @override
  String get behActivityCaption => 'مقدار حركتها';

  @override
  String get behHuddling => 'التجمّع';

  @override
  String get behHuddlingCaption => 'مرتفع: قد تشعر بالبرد';

  @override
  String get behWalls => 'قرب الجدران';

  @override
  String get behWallsCaption => 'مرتفع: قد تشعر بالحر';

  @override
  String get behPanting => 'اللهاث';

  @override
  String get notMeasured => 'غير مقاس';

  @override
  String get pantingNotYet => 'النموذج لا يكتشفه بعد';

  @override
  String get shareOfBirds => 'نسبة الطيور';

  @override
  String get trendRising => 'في ارتفاع';

  @override
  String get trendFalling => 'في انخفاض';

  @override
  String get trendSteady => 'مستقر';

  @override
  String birdN(String id) {
    return 'الطائر رقم $id';
  }

  @override
  String percentSure(String pct) {
    return 'ثقة $pct %';
  }

  @override
  String get statusConfirmed => 'مؤكَّد';

  @override
  String get statusFalseAlarm => 'إنذار كاذب';

  @override
  String get qualityGood => 'جودة الصورة جيدة';

  @override
  String get qualityDark => 'الإضاءة ضعيفة جدًا لرؤية الطيور';

  @override
  String get qualityLighting => 'تغيّرت الإضاءة فجأة';

  @override
  String get qualityBlur => 'الصورة ضبابية';

  @override
  String get qualityBad => 'جودة الصورة سيئة';

  @override
  String get cameraImageOfPen => 'صورة الحظيرة من الكاميرا';

  @override
  String get pause => 'إيقاف مؤقت';

  @override
  String get play => 'تشغيل';

  @override
  String get playClip => 'تشغيل المقطع';

  @override
  String clipPosition(String at, String total) {
    return '$at/$total ث';
  }

  @override
  String get filterActive => 'تحتاج إليك';

  @override
  String get filterAll => 'الكل';

  @override
  String get filterClimate => 'المناخ';

  @override
  String get filterCamera => 'الكاميرا';

  @override
  String get allClear => 'كل شيء على ما يرام';

  @override
  String get noAlertsYet =>
      'لا توجد تنبيهات حتى الآن. سيصلك إشعار إذا احتاج شيء إليك.';

  @override
  String get nothingInList =>
      'لا شيء في هذه القائمة. التنبيهات الأخرى في «الكل».';

  @override
  String get priorityCritical => 'حرج';

  @override
  String get priorityHigh => 'مرتفع';

  @override
  String get priorityMedium => 'متوسط';

  @override
  String get priorityLow => 'منخفض';

  @override
  String get statusActive => 'نشط';

  @override
  String get statusAcked => 'تم الاطلاع';

  @override
  String get statusClearedNotAcked => 'انتهى، دون اطلاع';

  @override
  String get statusCleared => 'انتهى';

  @override
  String get acknowledge => 'تم الاطلاع';

  @override
  String get confirm => 'تأكيد';

  @override
  String get falseAlarm => 'إنذار كاذب';

  @override
  String get clipAndTimeline => 'المقطع وتسلسل الأحداث ›';

  @override
  String get timelineLink => 'تسلسل الأحداث ›';

  @override
  String get visionObservation => 'ملاحظة من الكاميرا';

  @override
  String birdTrack(String id) {
    return 'تتبّع الطائر رقم $id';
  }

  @override
  String get detectionLocation => 'مكان الاكتشاف';

  @override
  String get positionOnly => 'الموقع فقط — لم تُرفق صورة من الكاميرا.';

  @override
  String boxPx(String box) {
    return 'الإطار: $box بكسل';
  }

  @override
  String get noClip => 'لا يوجد مقطع قصير مرفق بهذا التنبيه.';

  @override
  String get previewClip => 'معاينة المقطع القصير';

  @override
  String get demoClipDetails => 'تفاصيل المقطع التجريبي';

  @override
  String get snapshotUnavailable => 'الصورة غير متوفرة';

  @override
  String get bird => 'طائر';

  @override
  String get healthAlertClip => 'مقطع التنبيه الصحي';

  @override
  String get simulatorClip =>
      'هذا مرجع لمقطع من المحاكاة فقط. لا يوجد ملف فيديو محفوظ لهذا التنبيه.';

  @override
  String get clipLoadFailed => 'تعذّر تحميل المقطع.';

  @override
  String get close => 'إغلاق';

  @override
  String get evFanStopped => 'المروحة متوقفة';

  @override
  String get advFanStopped =>
      'المروحة مطلوب منها أن تدور لكنها لا تدور. تحقّق من تغذيتها الكهربائية ومن عدم وجود ما يعيقها.';

  @override
  String get evFanStuckOn => 'المروحة لا تتوقف';

  @override
  String get advFanStuckOn =>
      'المروحة تستمر في الدوران حين يجب أن تتوقف. تحقّق من توصيلات المروحة.';

  @override
  String get evPowerLoss => 'انقطع التيار';

  @override
  String get advPowerLoss =>
      'انقطعت تغذية 12 فولت. تعمل المزرعة على البطارية: تحقّق من الكهرباء.';

  @override
  String get evBatteryLow => 'البطارية منخفضة';

  @override
  String get advBatteryLow => 'البطارية تنخفض. أعد شحنها قريبًا.';

  @override
  String get evBatteryCritical => 'البطارية على وشك النفاد';

  @override
  String get advBatteryCritical =>
      'البطارية على وشك النفاد. أعد شحنها الآن وإلا سيتوقف النظام.';

  @override
  String get evSensorFailure => 'لا يوجد مستشعر حرارة';

  @override
  String get advSensorFailure =>
      'لا يمكن الوثوق بأي قراءة للحرارة. تحافظ المروحة على آخر سرعة: تحقّق من المستشعرات.';

  @override
  String get evSensorDegraded => 'أحد المستشعرات غير متطابق';

  @override
  String get advSensorDegraded =>
      'المستشعران غير متطابقين. يستخدم النظام الأكثر موثوقية: تحقّق منهما قريبًا.';

  @override
  String get evHeatEmergency => 'حرارة خطيرة';

  @override
  String get advHeatEmergency =>
      'الهواء حار بشكل خطير على الكتاكيت. المروحة بأقصى سرعة: اذهب إلى الحظيرة الآن.';

  @override
  String get evColdEmergency => 'برودة خطيرة';

  @override
  String get advColdEmergency =>
      'الهواء بارد بشكل خطير على الكتاكيت. المروحة في حدها الأدنى: تحقّق من التدفئة الآن.';

  @override
  String get evHeatStress => 'الجو حار على الكتاكيت';

  @override
  String get advHeatStress =>
      'الحظيرة أدفأ مما تحتاجه الكتاكيت. تدور المروحة أسرع.';

  @override
  String get evColdStress => 'الجو بارد على الكتاكيت';

  @override
  String get advColdStress =>
      'الحظيرة أبرد مما تحتاجه الكتاكيت. هذا النظام لا يتحكم في التدفئة: تحقّق من المدفأة.';

  @override
  String get evHighHumidity => 'الرطوبة مرتفعة';

  @override
  String get advHighHumidity => 'الهواء رطب جدًا. تحقّق من الفرشة والمشارب.';

  @override
  String get evLowHumidity => 'الرطوبة منخفضة';

  @override
  String get advLowHumidity => 'الهواء جاف جدًا على الكتاكيت.';

  @override
  String get evEdgeSilent => 'صندوق المزرعة لا يرسل';

  @override
  String get advEdgeSilent =>
      'صندوق المزرعة لا يرسل شيئًا. يحافظ المتحكم على تشغيل المروحة وحده.';

  @override
  String get evSmsUnavailable => 'تعذّر إرسال الرسائل النصية';

  @override
  String get advSmsUnavailable =>
      'لا يمكن إرسال رسائل التنبيه النصية. تحقّق من هاتف البوابة ورصيده.';

  @override
  String get evFallbackMode => 'منظّم الحرارة الاحتياطي يتحكم';

  @override
  String get advFallbackMode =>
      'يشغّل المتحكم منظّم حرارة بسيطًا وحده حتى يعود صندوق المزرعة.';

  @override
  String get evManualOverride => 'تحكم يدوي في المروحة';

  @override
  String get advManualOverride =>
      'المروحة مضبوطة يدويًا. أعدها إلى الوضع التلقائي عند الانتهاء.';

  @override
  String get evHealthAlert => 'كتكوت يبدو غير طبيعي';

  @override
  String get advHealthAlert =>
      'لاحظت الكاميرا كتكوتًا يتصرف بشكل مختلف عن الآخرين. انظر إليه: أنت وحدك من يستطيع الحكم.';

  @override
  String get evBehaviourNotClimate => 'سلوك لا يفسّره المناخ';

  @override
  String get advBehaviourNotClimate =>
      'تتصرف الكتاكيت بطريقة لا تفسّرها الحرارة. ألقِ نظرة على الحظيرة.';

  @override
  String get evCameraBlocked => 'الكاميرا محجوبة';

  @override
  String get advCameraBlocked =>
      'لا رؤية حاليًا: أزل ما يغطي العدسة أو نظّفها. وحتى تعود الرؤية، افحص الطيور بنفسك.';

  @override
  String get evInternetLost => 'انقطع الإنترنت عن صندوق المزرعة';

  @override
  String get advInternetLost =>
      'فقد صندوق المزرعة اتصاله بالإنترنت: تصل التنبيهات برسائل نصية. تحقّق من الموجّه أو نقطة الاتصال.';

  @override
  String get evChickInactive => 'كتكوت لا يتحرك';

  @override
  String get evChickIsolated => 'كتكوت منعزل';

  @override
  String get evFlockHuddling => 'الكتاكيت متجمّعة';

  @override
  String get evChickLame => 'كتكوت يعرج';

  @override
  String get evChickFallen => 'كتكوت ساقط على الأرض';

  @override
  String get evOther => 'تنبيه';

  @override
  String get advOther => 'راجع التفاصيل في المزرعة.';

  @override
  String get alertTitle => 'تنبيه';

  @override
  String began(String ago) {
    return 'بدأ $ago';
  }

  @override
  String get ackSnack => 'تم الاطلاع. تتوقف رسائل التذكير النصية.';

  @override
  String get confirmSnack => 'تم التأكيد. شكرًا: هذا يحسّن الاكتشاف.';

  @override
  String get rejectSnack => 'سُجّل كإنذار كاذب. شكرًا.';

  @override
  String get buttonsDisabledOffline =>
      'الأزرار معطّلة ما دامت المزرعة أو هذا الهاتف غير متصل.';

  @override
  String get whatHappened => 'ماذا حدث';

  @override
  String get mediaNotAvailable =>
      'صورة هذا التنبيه ومقطعه غير متوفرين بعد. يصلان مع المزامنة القادمة من المزرعة.';

  @override
  String get theBird => 'الطائر';

  @override
  String birdHighlighted(String id) {
    return 'الطائر رقم $id، محاط باللون الأحمر';
  }

  @override
  String clipBefore(String seconds) {
    return 'مقطع لآخر $seconds ثانية قبل التنبيه';
  }

  @override
  String get stepOnset => 'بدأت المشكلة';

  @override
  String get stepOnsetDetail => 'أول علامة في القراءات';

  @override
  String get stepDetected => 'تم الاكتشاف';

  @override
  String get bySafetyController => 'بواسطة متحكم الأمان في المزرعة';

  @override
  String get byCamera => 'بواسطة الكاميرا';

  @override
  String get byAgent => 'بواسطة نظام التحكم في المناخ';

  @override
  String get byFarmer => 'أبلغ عنه أحد المربّين';

  @override
  String get onTheFarm => 'في المزرعة';

  @override
  String get stepAlerted => 'أُرسل التنبيه';

  @override
  String get stepAlertedDetail => 'إشعار إلى فريق المزرعة';

  @override
  String get stepDelivered => 'وصل إلى الهاتف';

  @override
  String get deliveredDetail => 'على هاتف المربّي';

  @override
  String deliveredAfter(String duration) {
    return 'على هاتف المربّي بعد $duration';
  }

  @override
  String get stepAcked => 'تم الاطلاع';

  @override
  String get byTheFarmer => 'بواسطة المربّي';

  @override
  String byWho(String who) {
    return 'بواسطة $who';
  }

  @override
  String get byYou => 'بواسطتك';

  @override
  String get stepConfirmed => 'تم التأكيد';

  @override
  String get stepFalseAlarm => 'سُجّل كإنذار كاذب';

  @override
  String get feedbackImproves => 'ملاحظاتك تحسّن الاكتشاف';

  @override
  String get stepCleared => 'انتهى';

  @override
  String get stepClearedDetail => 'زالت الحالة';

  @override
  String get stepRecovered => 'عاد إلى الطبيعي';

  @override
  String get recoveredPlain => 'تعافى';

  @override
  String recoveredAfter(String duration) {
    return 'تعافى بعد $duration';
  }

  @override
  String actionFanStage(String stage, String pct) {
    return 'المروحة على الدرجة $stage ($pct %)';
  }

  @override
  String get actionSms => 'أُرسلت رسالة نصية';

  @override
  String get actionMinVent => 'المروحة على أدنى تهوية';

  @override
  String get actionFanBack => 'المروحة تدور من جديد';

  @override
  String get actionOther => 'إجراء تلقائي في المزرعة';

  @override
  String get onlyFarmer => 'المربّي وحده يستطيع التحكم في المروحة.';

  @override
  String get commandsDisabled =>
      'الأوامر معطّلة ما دامت المزرعة أو هذا الهاتف غير متصل.';

  @override
  String get fanSpeed => 'سرعة المروحة';

  @override
  String get presetMin => 'أدنى';

  @override
  String get presetMax => 'أقصى';

  @override
  String get setManual => 'ضبط السرعة يدويًا';

  @override
  String setFanQ(String pct) {
    return 'ضبط المروحة على $pct %؟';
  }

  @override
  String get manualStays =>
      'تبقى في الوضع اليدوي حتى تعود إلى الوضع التلقائي. حدود الأمان تبقى مطبَّقة.';

  @override
  String setTo(String pct) {
    return 'ضبط على $pct %';
  }

  @override
  String get backToAuto => 'العودة إلى التلقائي';

  @override
  String get backToAutoQ => 'العودة إلى الوضع التلقائي؟';

  @override
  String get systemControlsAgain => 'سيتحكم النظام في المروحة من جديد.';

  @override
  String get requested => 'المطلوب';

  @override
  String get applied => 'المطبَّق';

  @override
  String get cancel => 'إلغاء';

  @override
  String get cmdPending => 'جارٍ الإرسال إلى المزرعة…';

  @override
  String get cmdSent => 'أُرسل، في انتظار المتحكم…';

  @override
  String get cmdApplied => 'طُبّق';

  @override
  String cmdClamped(String pct) {
    return 'طُبّق، لكن الأمان حدّ المروحة عند $pct %';
  }

  @override
  String get cmdUnconfirmed => 'أُرسل، لكن المتحكم لم يؤكده';

  @override
  String get cmdExpired => 'انتهت صلاحيته قبل الوصول إلى المزرعة. لم يُطبَّق.';

  @override
  String cmdRejected(String reason) {
    return 'رفضت المزرعة الأمر.';
  }

  @override
  String get noReasonGiven => 'دون سبب';

  @override
  String get range6h => '6 ساعات';

  @override
  String get range24h => '24 ساعة';

  @override
  String get range7d => '7 أيام';

  @override
  String get refresh => 'تحديث';

  @override
  String get historyFailed => 'تعذّر تحميل السجل';

  @override
  String get historyFailedMessage =>
      'تحقّق من الاتصال، ثم اسحب الشاشة إلى الأسفل لإعادة المحاولة.';

  @override
  String get noHistory => 'لا يوجد سجل بعد';

  @override
  String get noHistoryMessage => 'تحفظ المزرعة قراءة كل 5 دقائق. عُد بعد قليل.';

  @override
  String get chartTemperature => 'الحرارة';

  @override
  String get chartActivity => 'القطيع: النشاط';

  @override
  String get chartHuddling => 'القطيع: التجمّع';

  @override
  String get chartHelp =>
      'قرّب بإصبعين أو بالأزرار، واسحب للتنقل عبر الوقت، والمس المنحنى لقراءته.';

  @override
  String inBandSummary(String pct, String span) {
    return 'كانت حرارة الهواء داخل المجال المناسب $pct % من الوقت خلال آخر $span.';
  }

  @override
  String get targetBand => 'المجال المناسب';

  @override
  String get zoomIn => 'تكبير';

  @override
  String get resetZoom => 'إلغاء التكبير';

  @override
  String chartStats(String min, String avg, String max, String unit) {
    return 'أدنى $min · متوسط $avg · أقصى $max $unit';
  }

  @override
  String get demoPenSimulated => 'الحظيرة التجريبية (محاكاة)';

  @override
  String get pilotFarm => 'المزرعة التجريبية في زغوان';

  @override
  String zoneN(String zone) {
    return 'المنطقة $zone';
  }

  @override
  String get noTelemetry => 'لا توجد بيانات';

  @override
  String get systemHealthy => 'النظام سليم';

  @override
  String get needsAttention => 'يحتاج إلى انتباه';

  @override
  String lastUpdate(String ago) {
    return 'آخر تحديث $ago';
  }

  @override
  String get devices => 'الأجهزة والاتصالات';

  @override
  String get edgeGateway => 'صندوق المزرعة';

  @override
  String get waitingFirstTelemetry => 'في انتظار أول البيانات';

  @override
  String lastSeen(String ago) {
    return 'آخر اتصال $ago';
  }

  @override
  String get linkConnecting => 'جارٍ الاتصال';

  @override
  String get linkOnline => 'متصل';

  @override
  String get linkPhoneOffline => 'الهاتف غير متصل';

  @override
  String get linkFarmOffline => 'المزرعة غير متصلة';

  @override
  String get climateSensors => 'مستشعرات المناخ';

  @override
  String get noSensorReading => 'لم تصل أي قراءة من المستشعرات';

  @override
  String tempHumidity(String status) {
    return 'الحرارة والرطوبة · $status';
  }

  @override
  String get ventilationFan => 'مروحة التهوية';

  @override
  String get waitingController => 'في انتظار بيانات المتحكم';

  @override
  String appliedOutput(String pct) {
    return 'السرعة المطبَّقة $pct%';
  }

  @override
  String get mainsPower => 'كهرباء الشبكة';

  @override
  String get powerAvailable => 'الكهرباء متوفرة عند المتحكم';

  @override
  String get powerLossReported => 'أبلغ المتحكم عن انقطاع الكهرباء';

  @override
  String get available => 'متوفرة';

  @override
  String get unavailable => 'غير متوفرة';

  @override
  String get batteryPack => 'البطارية (12 فولت)';

  @override
  String get batteryNotMeasured => 'لا يقيسها هذا المتحكم';

  @override
  String batteryDetail(String volts) {
    return '$volts فولت. أعد الشحن تحت 11.1 فولت؛ تُرسل رسالة نصية عند 10.5 فولت.';
  }

  @override
  String get batteryNotFitted => 'غير مركّبة';

  @override
  String get batteryCritical => 'حرجة';

  @override
  String get batteryLowLabel => 'منخفضة';

  @override
  String get batteryGood => 'جيدة';

  @override
  String get visionCamera => 'كاميرا المراقبة';

  @override
  String get camAnalysing => 'تحلّل';

  @override
  String get camStale => 'متوقفة';

  @override
  String get camBadImage => 'صورة سيئة';

  @override
  String get camBirdsMissing => 'طيور غير مرئية';

  @override
  String get camNotConnected => 'غير متصلة';

  @override
  String get camNoData => 'لا بيانات';

  @override
  String camDetailOk(String birds, String age) {
    return 'الطيور المرئية: $birds، عمر التحليل $age ثانية';
  }

  @override
  String get camNoVision60 => 'لا رسالة من الكاميرا منذ أكثر من 60 ثانية';

  @override
  String get camImageIgnored => 'الصورة مظلمة أو متغيرة: نتجاهل المؤشرات';

  @override
  String get camNoDataBox => 'لم تصل بيانات الكاميرا إلى صندوق المزرعة بعد';

  @override
  String get camWaitingFirst => 'في انتظار أول رسالة من الكاميرا';

  @override
  String get farmFootnote =>
      'الحالات مأخوذة من آخر بيانات صندوق المزرعة، وحالة الكاميرا من رسائل الرؤية التي استلمها. هذه التجربة تعمل على بطارية: لا توجد كهرباء شبكة لمراقبتها.';

  @override
  String get sensorHealthy => 'سليمة';

  @override
  String get sensorDegraded => 'فيها خلل';

  @override
  String get sensorNoReadings => 'لا قراءات';

  @override
  String get sensorUnknown => 'غير معروفة';

  @override
  String get weatherTomorrow => 'طقس الغد';

  @override
  String weatherMinMax(String min, String max) {
    return 'الصغرى $min °م · الكبرى $max °م';
  }

  @override
  String get weatherPushTitle => 'تحذير من طقس الغد';

  @override
  String weatherHeat(String max) {
    return 'غدًا تصل الحرارة إلى $max °م: خطر الحر. تحقّق من المروحة واملأ المشارب في الصباح الباكر.';
  }

  @override
  String weatherCold(String min) {
    return 'غدًا تنخفض الحرارة إلى $min °م: ليلة باردة. تحقّق من المدفأة وأغلق منافذ الهواء هذا المساء.';
  }

  @override
  String get weatherNoWarning => 'لا تحذير من الحر أو البرد للغد.';

  @override
  String get weatherNoData => 'توقعات الغد غير متوفرة بعد.';

  @override
  String weatherUpdated(String ago) {
    return 'حُدّثت التوقعات $ago';
  }

  @override
  String get weatherStale =>
      'توقعات قديمة: لا إنترنت في المزرعة منذ ذلك الحين.';

  @override
  String get weatherAdviceOnly => 'للعلم فقط: لا يستعملها التحكم في المروحة.';

  @override
  String get whyButton => 'لماذا؟';

  @override
  String whyTitle(String pct) {
    return 'لماذا $pct %؟';
  }

  @override
  String whyAboveBand(String pct, String t, String hi, String age) {
    return '$pct % لأن $t °م أعلى من الحد الأعلى للمجال $hi °م (العمر $age يوم)';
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
    return '$pct % لأن $t °م أعلى من $thr °م، نقطة رفع السرعة (المجال $lo–$hi °م، العمر $age يوم)';
  }

  @override
  String whyBelow(String pct, String t, String thr, String age) {
    return '$pct % لأن $t °م أقل من $thr °م، نقطة خفض السرعة (العمر $age يوم)';
  }

  @override
  String whyCold(String pct, String t, String lo, String age) {
    return '$pct % (الحد الأدنى للتهوية) لأن $t °م أقل من الحد الأدنى للمجال $lo °م (العمر $age يوم)';
  }

  @override
  String whyHumid(String pct, String rh, String rhMax, String age) {
    return '$pct % لأن الرطوبة $rh % أعلى من $rhMax % (العمر $age يوم)';
  }

  @override
  String whyRise(String pct, String t, String age) {
    return '$pct % لأن ارتفاع الحرارة متوقع: $t °م الآن (العمر $age يوم)';
  }

  @override
  String whyFall(String pct, String t, String age) {
    return '$pct % لأن انخفاض الحرارة متوقع: $t °م الآن (العمر $age يوم)';
  }

  @override
  String whyDwell(String pct, String min, String t) {
    return '$pct % دون تغيير: تغيّرت المروحة منذ أقل من $min دقيقة ($t °م)';
  }

  @override
  String whyInBand(String pct, String t, String lo, String hi, String age) {
    return '$pct % لأن $t °م داخل المجال $lo–$hi °م (العمر $age يوم)';
  }

  @override
  String whyHold(String pct, String t, String lo, String hi, String age) {
    return '$pct % دون تغيير: $t °م، المجال $lo–$hi °م (العمر $age يوم)';
  }

  @override
  String whyBehaviour(String pct, String t, String age) {
    return '$pct % لأن سلوك الكتاكيت في الكاميرا يؤكد ذلك ($t °م، العمر $age يوم)';
  }

  @override
  String get whyNoSensor =>
      'لا توجد قراءة حرارة صالحة: تحافظ المروحة على ضبطها.';

  @override
  String get whyManual => 'الوضع اليدوي: هذا مجرد اقتراح.';

  @override
  String whyFeltNoteText(String air, String rh) {
    return 'الحرارة المحسوسة (الهواء $air °م، الرطوبة $rh %)، وهي ما يستعمله التحكم في المروحة.';
  }

  @override
  String get whyNone => 'لم يُسجَّل أي قرار بعد.';

  @override
  String get fanDecisions => 'تغييرات المروحة';

  @override
  String get tabAssistant => 'المساعد';

  @override
  String get assistantIntro =>
      'اسأل عن مزرعتك. أجيب فقط من بيانات المزرعة نفسها، ولا أغيّر المروحة أبدًا.';

  @override
  String get assistantReadOnly => 'للقراءة فقط';

  @override
  String get askTemperature => 'الحرارة الآن';

  @override
  String get askFan => 'حالة المروحة';

  @override
  String get askAlerts => 'التنبيهات المفتوحة';

  @override
  String get askWhatToDo => 'ماذا أفعل الآن؟';

  @override
  String get askTomorrow => 'طقس الغد';

  @override
  String get assistantEmpty => 'اضغط على سؤال في الأعلى.';

  @override
  String get assistantLoading => 'جارٍ تحميل النصائح…';

  @override
  String get ansNoReading => 'لم تصلني بعد أي قراءة من المزرعة.';

  @override
  String ansAir(String temp) {
    return 'حرارة الهواء في الحظيرة $temp درجة.';
  }

  @override
  String ansBand(String low, String high, String position) {
    return 'تحتاج الكتاكيت اليوم من $low إلى $high درجة: $position.';
  }

  @override
  String ansHumidity(String rh) {
    return 'الرطوبة $rh بالمئة.';
  }

  @override
  String get ansNoAir =>
      'لا يمكن الوثوق بأي قراءة للحرارة الآن: في المستشعرات مشكلة.';

  @override
  String ansLastReading(String ago) {
    return 'آخر قراءة $ago.';
  }

  @override
  String ansStale(String ago) {
    return 'انتبه: المزرعة لم ترسل شيئًا منذ $ago. قد تكون هذه المعلومات قديمة.';
  }

  @override
  String get ansStaleNever =>
      'انتبه: المزرعة لا ترسل. قد تكون هذه المعلومات قديمة.';

  @override
  String ansFanRuns(String pct) {
    return 'المروحة تدور بنسبة $pct بالمئة.';
  }

  @override
  String get ansFanStill => 'المروحة متوقفة.';

  @override
  String ansFanRpm(String rpm) {
    return 'تدور بسرعة $rpm دورة في الدقيقة.';
  }

  @override
  String ansFanMode(String mode) {
    return 'الوضع: $mode.';
  }

  @override
  String get ansFanReadOnly =>
      'لا أستطيع تغيير المروحة: استعمل تبويب التحكم لذلك.';

  @override
  String get ansNoAlerts => 'لا يوجد أي تنبيه مفتوح.';

  @override
  String ansAlertCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'عدد التنبيهات المفتوحة: $count',
      one: 'يوجد تنبيه واحد مفتوح:',
    );
    return '$_temp0';
  }

  @override
  String ansAlertLine(String name, String priority, String ago) {
    return '$name ($priority)، منذ $ago';
  }

  @override
  String ansTomorrow(String min, String max) {
    return 'غدًا: الحد الأدنى $min درجة، والحد الأقصى $max درجة.';
  }

  @override
  String get todoTooHot => 'حار جدًا';

  @override
  String get todoTooCold => 'بارد جدًا';

  @override
  String get todoNoData => 'لا توجد بيانات حيّة';

  @override
  String get todoAllClear => 'كل شيء على ما يرام';

  @override
  String get readAloud => 'اقرأ بصوت عالٍ';

  @override
  String get stopReading => 'أوقف القراءة';

  @override
  String get readAloudUnavailable => 'لا يوجد في هذا الهاتف صوت لهذه اللغة.';

  @override
  String get spokenDegrees => 'درجة';

  @override
  String get spokenPercent => 'بالمئة';
}
