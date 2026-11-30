import 'package:flutter/material.dart';

import '../l10n/l10n.dart';
import '../theme/app_theme.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.signIn, this.onDemo, this.language = 'en', this.onLanguage});

  final Future<void> Function(String email, String password) signIn;

  /// Opens the demo farm: a simulated day, no account and no real data.
  final VoidCallback? onDemo;

  /// en or ar: a farmer must be able to switch before signing in.
  final String language;
  final ValueChanged<String>? onLanguage;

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
        setState(() => _error = context.l.signInFailed);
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
    final l = context.l;
    final other = widget.language == 'ar' ? 'en' : 'ar';
    return Scaffold(
      appBar: widget.onLanguage == null
          ? null
          : AppBar(
              backgroundColor: Colors.transparent,
              actions: [
                // the other language under its own name
                TextButton.icon(
                  key: const Key('login_language'),
                  onPressed: () => widget.onLanguage!(other),
                  icon: const Icon(Icons.translate),
                  label: Text(other == 'ar' ? 'العربية' : 'English',
                      style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                ),
                const SizedBox(width: Insets.s),
              ],
            ),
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
                  Text(l.appTitle,
                      textAlign: TextAlign.center,
                      style: text.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                  const SizedBox(height: Insets.xs),
                  Text(l.loginTagline,
                      textAlign: TextAlign.center,
                      style: text.bodyLarge?.copyWith(color: colors.onSurfaceVariant)),
                  const SizedBox(height: Insets.xxl),
                  TextField(
                    key: const Key('email'),
                    controller: _email,
                    textDirection: TextDirection.ltr,
                    keyboardType: TextInputType.emailAddress,
                    autofillHints: const [AutofillHints.email],
                    decoration: InputDecoration(labelText: l.email, prefixIcon: const Icon(Icons.mail_outline)),
                  ),
                  const SizedBox(height: Insets.m),
                  TextField(
                    key: const Key('password'),
                    controller: _password,
                    textDirection: TextDirection.ltr,
                    obscureText: !_show,
                    autofillHints: const [AutofillHints.password],
                    textInputAction: TextInputAction.go,
                    onSubmitted: (_) => _busy ? null : _submit(),
                    decoration: InputDecoration(
                      labelText: l.password,
                      prefixIcon: const Icon(Icons.lock_outline),
                      suffixIcon: IconButton(
                        tooltip: _show ? l.hidePassword : l.showPassword,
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
                        : Text(l.signIn),
                  ),
                  if (widget.onDemo != null) ...[
                    const SizedBox(height: Insets.xl),
                    Row(children: [
                      const Expanded(child: Divider()),
                      Padding(
                        padding: const EdgeInsets.symmetric(horizontal: Insets.m),
                        child: Text(l.or, style: text.bodyMedium?.copyWith(color: colors.onSurfaceVariant)),
                      ),
                      const Expanded(child: Divider()),
                    ]),
                    const SizedBox(height: Insets.xl),
                    OutlinedButton.icon(
                      key: const Key('try_demo'),
                      onPressed: widget.onDemo,
                      icon: const Icon(Icons.play_circle_outline),
                      label: Text(l.tryDemo),
                    ),
                    const SizedBox(height: Insets.xs),
                    Text(l.demoHint,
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
