import 'dart:async';

import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import 'firebase_options.dart';
import 'screens/home_screen.dart';
import 'screens/login_screen.dart';
import 'services/demo_farm.dart';
import 'services/farm_repository.dart';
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
    FirebaseFirestore.instance.useFirestoreEmulator('127.0.0.1', firestorePort);
    await FirebaseAuth.instance.useAuthEmulator('127.0.0.1', 9099);
  }
}

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await startFirebase();
  runApp(const SpgApp());
}

/// Start straight in the demo (screenshots, kiosk for the jury): --dart-define=SPG_DEMO=true
const startInDemo = bool.fromEnvironment('SPG_DEMO');

class SpgApp extends StatefulWidget {
  const SpgApp({super.key, this.themeMode = ThemeMode.system});

  final ThemeMode themeMode;

  @override
  State<SpgApp> createState() => _SpgAppState();
}

class _SpgAppState extends State<SpgApp> {
  late ThemeMode _theme = widget.themeMode;

  /// The demo replaces the farm entirely: its own data, nothing read or written on Firebase.
  DemoFarm? _demo = startInDemo ? DemoFarm() : null;

  void _setTheme(ThemeMode m) => setState(() => _theme = m);

  void _toggleDemo() => setState(() => _demo = _demo == null ? DemoFarm() : null);

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Smart Poultry Guardian',
      debugShowCheckedModeBanner: false,
      theme: SpgTheme.light,
      darkTheme: SpgTheme.dark,
      themeMode: _theme,
      home: _demo != null
          ? HomeScreen(
              key: const ValueKey('demo'),
              repo: _demo!,
              clock: _demo!.clock,
              onSignOut: _toggleDemo,
              onDemo: _toggleDemo,
              themeMode: _theme,
              onThemeMode: _setTheme,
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
                  );
                }
                unawaited(_registerForPush(user.uid));
                return HomeScreen(
                  key: ValueKey(user.uid),
                  repo: FarmRepository(FirebaseFirestore.instance,
                      farmId: farmId, zone: zone, uid: user.uid),
                  onSignOut: FirebaseAuth.instance.signOut,
                  onDemo: _toggleDemo,
                  themeMode: _theme,
                  onThemeMode: _setTheme,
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
Future<void> _registerForPush(String uid) async {
  if (kIsWeb || useEmulator || _pushRegisteredFor == uid) return;
  _pushRegisteredFor = uid;
  final tokens = PushTokens(FirebaseFirestore.instance, uid);
  final messaging = FirebaseMessaging.instance;
  try {
    await messaging.requestPermission();
    // ignore: deprecated_member_use
    final token = await messaging.getToken();
    if (token != null) await tokens.save(token);
    // ignore: deprecated_member_use
    messaging.onTokenRefresh.listen(tokens.save);
  } on Exception catch (e) {
    _pushRegisteredFor = null;
    debugPrint('push registration failed: $e');
  }
}
