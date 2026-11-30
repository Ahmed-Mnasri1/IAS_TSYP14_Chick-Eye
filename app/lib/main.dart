import 'dart:async';

import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import 'firebase_options.dart';
import 'l10n/l10n.dart';
import 'screens/home_screen.dart';
import 'screens/login_screen.dart';
import 'services/demo_farm.dart';
import 'services/farm_repository.dart';
import 'services/language_prefs.dart';
import 'services/push_tokens.dart';
import 'theme/app_theme.dart';

const farmId = 'zaghouan-01';
const zone = 1;

const useEmulator = bool.fromEnvironment('SPG_EMULATOR');
const firestorePort = int.fromEnvironment('SPG_FIRESTORE_PORT', defaultValue: 8085);

/// The emulator accepts any values, but the project must be a demo-* one: the emulator build can
/// then never address the real project.
const _emulatorOptions = FirebaseOptions(
  apiKey: 'demo-key',
  appId: '1:1:web:1',
  messagingSenderId: '1',
  projectId: 'demo-spg',
);

Future<void> startFirebase() async {
  await Firebase.initializeApp(
      options:
          useEmulator ? _emulatorOptions : DefaultFirebaseOptions.currentPlatform);
  if (useEmulator) {
    // A USB-connected handset reaches the PC through adb reverse on its loopback.
    const mapHost = !bool.fromEnvironment('SPG_USB_PHONE');
    FirebaseFirestore.instance.useFirestoreEmulator('127.0.0.1', firestorePort,
        automaticHostMapping: mapHost);
    await FirebaseAuth.instance.useAuthEmulator('127.0.0.1', 9099,
        automaticHostMapping: mapHost);
  }
}

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (!startInDemo) await startFirebase();
  runApp(SpgApp(language: await LanguagePrefs.load()));
}

/// Start straight in the demo (screenshots, kiosk for the jury): --dart-define=SPG_DEMO=true
const startInDemo = bool.fromEnvironment('SPG_DEMO');

class SpgApp extends StatefulWidget {
  const SpgApp({super.key, this.themeMode = ThemeMode.system, this.language, this.demo = startInDemo});

  final ThemeMode themeMode;

  /// Starts in the demo farm (no Firebase needed).
  final bool demo;

  /// en or ar as saved on this phone; null follows the phone's own language.
  final String? language;

  @override
  State<SpgApp> createState() => _SpgAppState();
}

class _SpgAppState extends State<SpgApp> {
  late ThemeMode _theme = widget.themeMode;
  late String _language =
      LanguagePrefs.initial(widget.language, WidgetsBinding.instance.platformDispatcher.locale);

  /// The demo replaces the farm entirely: its own data, nothing read or written on Firebase.
  late DemoFarm? _demo = widget.demo ? DemoFarm() : null;

  void _setTheme(ThemeMode m) => setState(() => _theme = m);

  void _toggleDemo() => setState(() => _demo = _demo == null ? DemoFarm() : null);

  /// Switches the whole app at once (texts, right to left, font) and remembers it. The farm's
  /// pushes follow: the bridge reads the language next to this phone's push token.
  void _setLanguage(String language) {
    if (!supportedLanguages.contains(language) || language == _language) return;
    setState(() => _language = language);
    unawaited(LanguagePrefs.save(language));
    if (user case final user?) {
      unawaited(PushTokens(FirebaseFirestore.instance, user.uid)
          .saveLanguage(language)
          .catchError((Object e) => debugPrint('push language not saved: $e')));
    }
  }

  /// The signed-in user whose pushes follow the language; none without Firebase (demo, tests).
  User? get user {
    if (useEmulator || kIsWeb || Firebase.apps.isEmpty) return null;
    return FirebaseAuth.instance.currentUser;
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      onGenerateTitle: (context) => context.l.appTitle,
      debugShowCheckedModeBanner: false,
      locale: Locale(_language),
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      theme: SpgTheme.forLanguage(_language, Brightness.light),
      darkTheme: SpgTheme.forLanguage(_language, Brightness.dark),
      themeMode: _theme,
      home: _demo != null
          ? HomeScreen(
              key: const ValueKey('demo'),
              repo: _demo!,
              clock: _demo!.clock,
              onSignOut: startInDemo ? null : _toggleDemo,
              onDemo: startInDemo ? null : _toggleDemo,
              themeMode: _theme,
              onThemeMode: _setTheme,
              language: _language,
              onLanguage: _setLanguage,
            )
          : StreamBuilder<User?>(
              stream: FirebaseAuth.instance.authStateChanges(),
              builder: (context, snap) {
                final user = snap.data;
                if (user == null) {
                  return LoginScreen(
                    signIn: (email, password) => FirebaseAuth.instance
                        .signInWithEmailAndPassword(email: email, password: password),
                    onDemo: _toggleDemo,
                    language: _language,
                    onLanguage: _setLanguage,
                  );
                }
                unawaited(_registerForPush(user.uid, _language));
                return HomeScreen(
                  key: ValueKey(user.uid),
                  repo: FarmRepository(FirebaseFirestore.instance,
                      farmId: farmId, zone: zone, uid: user.uid),
                  onSignOut: FirebaseAuth.instance.signOut,
                  onDemo: _toggleDemo,
                  themeMode: _theme,
                  onThemeMode: _setTheme,
                  language: _language,
                  onLanguage: _setLanguage,
                );
              },
            ),
    );
  }
}

String? _pushRegisteredFor;

/// Android only: the emulator has no FCM, and the pilot has no web push.
///
/// Uses the deprecated getToken on purpose: the bridge sends to FCM registration tokens, while
/// its replacement register() yields an installation ID. Change both sides together, once a real
/// push has been tested.
Future<void> _registerForPush(String uid, String language) async {
  if (kIsWeb || useEmulator || _pushRegisteredFor == uid) return;
  _pushRegisteredFor = uid;
  final tokens = PushTokens(FirebaseFirestore.instance, uid);
  final messaging = FirebaseMessaging.instance;
  try {
    await messaging.requestPermission();
    // ignore: deprecated_member_use
    final token = await messaging.getToken();
    if (token != null) await tokens.save(token, language: language);
    // ignore: deprecated_member_use
    messaging.onTokenRefresh.listen((t) => tokens.save(t, language: language));
  } on Exception catch (e) {
    _pushRegisteredFor = null;
    debugPrint('push registration failed: $e');
  }
}
