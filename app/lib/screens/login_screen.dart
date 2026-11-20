import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.signIn, this.onDemo});

  final Future<void> Function(String email, String password) signIn;

  /// Opens the demo farm: a simulated day, no account and no real data.
  final VoidCallback? onDemo;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  bool _show = false;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.signIn(_email.text.trim(), _password.text);
    } on Exception {
      if (mounted) {
        setState(() => _error = 'Sign-in failed. Check the email and password.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final tone = context.status.tone(Severity.critical);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(Insets.xl),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 380),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  CircleAvatar(
                    radius: 40,
                    backgroundColor: colors.primaryContainer,
                    child: Icon(Icons.egg_alt_outlined, size: 44, color: colors.onPrimaryContainer),
                  ),
                  const SizedBox(height: Insets.l),
                  Text('Smart Poultry Guardian',
                      textAlign: TextAlign.center,
                      style: text.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                  const SizedBox(height: Insets.xs),
                  Text('Climate, alerts and camera for your flock',
                      textAlign: TextAlign.center,
                      style: text.bodyLarge?.copyWith(color: colors.onSurfaceVariant)),
                  const SizedBox(height: Insets.xxl),
                  TextField(
                    key: const Key('email'),
                    controller: _email,
                    keyboardType: TextInputType.emailAddress,
                    autofillHints: const [AutofillHints.email],
                    decoration: const InputDecoration(
                        labelText: 'Email', prefixIcon: Icon(Icons.mail_outline)),
                  ),
                  const SizedBox(height: Insets.m),
                  TextField(
                    key: const Key('password'),
                    controller: _password,
                    obscureText: !_show,
                    autofillHints: const [AutofillHints.password],
                    textInputAction: TextInputAction.go,
                    onSubmitted: (_) => _busy ? null : _submit(),
                    decoration: InputDecoration(
                      labelText: 'Password',
                      prefixIcon: const Icon(Icons.lock_outline),
                      suffixIcon: IconButton(
                        tooltip: _show ? 'Hide the password' : 'Show the password',
                        icon: Icon(_show ? Icons.visibility_off_outlined : Icons.visibility_outlined),
                        onPressed: () => setState(() => _show = !_show),
                      ),
                    ),
                  ),
                  const SizedBox(height: Insets.l),
                  if (_error != null) ...[
                    Text(_error!, style: TextStyle(color: tone.color, fontWeight: FontWeight.w600)),
                    const SizedBox(height: Insets.m),
                  ],
                  FilledButton(
                    key: const Key('sign_in'),
                    onPressed: _busy ? null : _submit,
                    child: _busy
                        ? const SizedBox.square(
                            dimension: 24, child: CircularProgressIndicator(strokeWidth: 3))
                        : const Text('Sign in'),
                  ),
                  if (widget.onDemo != null) ...[
                    const SizedBox(height: Insets.xl),
                    Row(children: [
                      const Expanded(child: Divider()),
                      Padding(
                        padding: const EdgeInsets.symmetric(horizontal: Insets.m),
                        child: Text('or', style: text.bodyMedium?.copyWith(color: colors.onSurfaceVariant)),
                      ),
                      const Expanded(child: Divider()),
                    ]),
                    const SizedBox(height: Insets.xl),
                    OutlinedButton.icon(
                      key: const Key('try_demo'),
                      onPressed: widget.onDemo,
                      icon: const Icon(Icons.play_circle_outline),
                      label: const Text('Try the demo farm'),
                    ),
                    const SizedBox(height: Insets.xs),
                    Text('A simulated day with a fan failure and a camera alert. No account, no real data.',
                        textAlign: TextAlign.center,
                        style: text.bodySmall?.copyWith(color: colors.onSurfaceVariant)),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
