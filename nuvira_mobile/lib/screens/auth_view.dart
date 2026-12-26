import 'package:flutter/material.dart';

import '../services/api_service.dart';
import '../services/auth_rules.dart';
import '../theme/app_localization.dart';
import '../theme/app_theme.dart';
import '../widgets/liquid_button.dart';
import '../widgets/motion.dart';
import '../widgets/motion_text.dart';

class AuthView extends StatefulWidget {
  final String lang;
  final void Function(String name, String email) onAuthenticated;

  const AuthView({
    super.key,
    required this.lang,
    required this.onAuthenticated,
  });

  @override
  State<AuthView> createState() => _AuthViewState();
}

class _AuthViewState extends State<AuthView> {
  bool _isLogin = true;
  bool _loading = false;
  bool _resending = false;
  final _nameCtrl = TextEditingController();
  final _emailCtrl = TextEditingController();
  final _passCtrl = TextEditingController();
  final _confirmCtrl = TextEditingController();

  String? _errorKey;
  String? _noticeKey;
  /// Set when the account was created but the address still needs confirming.
  String? _pendingEmail;

  @override
  void dispose() {
    _nameCtrl.dispose();
    _emailCtrl.dispose();
    _passCtrl.dispose();
    _confirmCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final t = (String k) => AppLocalization.tr(widget.lang, k);
    final email = _emailCtrl.text.trim().toLowerCase();
    final pass = _passCtrl.text;
    final name = _nameCtrl.text.trim();

    if (!AuthRules.isEmail(email)) {
      setState(() {
        _errorKey = 'auth_err_email';
        _noticeKey = null;
      });
      return;
    }
    if (pass.isEmpty) {
      setState(() {
        _errorKey = 'auth_err_empty';
        _noticeKey = null;
      });
      return;
    }
    if (!_isLogin) {
      if (!AuthRules.isStrong(pass)) {
        setState(() {
          _errorKey = 'auth_err_weak_password';
          _noticeKey = null;
        });
        return;
      }
      if (pass != _confirmCtrl.text) {
        setState(() {
          _errorKey = 'auth_err_match';
          _noticeKey = null;
        });
        return;
      }
    }

    setState(() {
      _loading = true;
      _errorKey = null;
      _noticeKey = null;
      _pendingEmail = null;
    });

    try {
      final user = await ApiService.authenticateUser(
        isLogin: _isLogin,
        email: email,
        password: pass,
        fullName: name.isEmpty ? null : name,
      );
      if (!mounted) return;
      setState(() => _loading = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          backgroundColor: AppTheme.emerald,
          content: Text(t('auth_success')),
        ),
      );
      widget.onAuthenticated(user['name'] ?? email.split('@').first, user['email'] ?? email);
    } on AuthException catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        if (e.failure == AuthFailure.confirmationRequired) {
          _pendingEmail = email;
          _noticeKey = 'auth_check_email';
          _errorKey = null;
        } else {
          _errorKey = authMessageKey(e.failure);
        }
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _errorKey = 'auth_err_server';
      });
    }
  }

  Future<void> _resend() async {
    final email = _pendingEmail ?? _emailCtrl.text.trim().toLowerCase();
    if (!AuthRules.isEmail(email)) {
      setState(() => _errorKey = 'auth_err_email');
      return;
    }
    setState(() {
      _resending = true;
      _errorKey = null;
    });
    try {
      await ApiService.resendConfirmation(email);
      if (!mounted) return;
      setState(() {
        _resending = false;
        _noticeKey = 'auth_resent';
      });
    } on AuthException catch (e) {
      if (!mounted) return;
      setState(() {
        _resending = false;
        _errorKey = authMessageKey(e.failure);
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _resending = false;
        _errorKey = 'auth_err_server';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = (String k) => AppLocalization.tr(widget.lang, k);
    final titleStyle = const TextStyle(fontSize: 24, fontWeight: FontWeight.w900);

    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: EntranceIn(
          offset: const Offset(0, 26),
          child: Container(
            constraints: const BoxConstraints(maxWidth: 420),
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              gradient: AppTheme.webCardGradient,
              borderRadius: BorderRadius.circular(24),
              border: Border.all(color: AppTheme.turquoise.withOpacity(0.3)),
              boxShadow: <BoxShadow>[
                BoxShadow(
                  color: AppTheme.turquoise.withOpacity(0.08),
                  blurRadius: 40,
                  spreadRadius: 4,
                ),
              ],
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: <Widget>[
                Image.asset(
                  'assets/images/logo.png',
                  width: 58,
                  height: 58,
                  errorBuilder: (_, __, ___) => const Icon(
                    Icons.health_and_safety,
                    size: 58,
                    color: AppTheme.turquoise,
                  ),
                ),
                const SizedBox(height: 12),
                WarpText(
                  text: t('appName'),
                  style: titleStyle,
                  entranceDelay: const Duration(milliseconds: 80),
                ),
                const SizedBox(height: 6),
                EntranceIn(
                  delay: const Duration(milliseconds: 160),
                  offset: const Offset(0, 10),
                  child: Text(
                    t('auth_subtitle'),
                    textAlign: TextAlign.center,
                    style: const TextStyle(color: Colors.white70, fontSize: 12.5),
                  ),
                ),
                const SizedBox(height: 20),
                if (_pendingEmail == null) ..._buildForm(t) else ..._buildConfirmation(t),
              ],
            ),
          ),
        ),
      ),
    );
  }

  List<Widget> _buildForm(String Function(String) t) {
    return <Widget>[
      EntranceIn(
        delay: const Duration(milliseconds: 220),
        offset: const Offset(0, 12),
        child: Container(
          padding: const EdgeInsets.all(4),
          decoration: BoxDecoration(
            color: AppTheme.spaceNavy,
            borderRadius: BorderRadius.circular(14),
          ),
          child: Row(
            children: <Widget>[
              Expanded(child: _tab(t('sign_in'), _isLogin, () => _switchMode(true))),
              Expanded(child: _tab(t('sign_up'), !_isLogin, () => _switchMode(false))),
            ],
          ),
        ),
      ),
      const SizedBox(height: 18),
      if (!_isLogin) ...<Widget>[
        _field(_nameCtrl, t('full_name'), Icons.person_outline),
        const SizedBox(height: 12),
      ],
      _field(_emailCtrl, t('email'), Icons.email_outlined),
      const SizedBox(height: 12),
      _field(_passCtrl, t('password'), Icons.lock_outline, obscure: true),
      if (!_isLogin) ...<Widget>[
        const SizedBox(height: 8),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            const Icon(Icons.info_outline_rounded, size: 14, color: AppTheme.mutedText),
            const SizedBox(width: 6),
            Expanded(
              child: Text(
                t('auth_password_rule'),
                style: const TextStyle(color: AppTheme.mutedText, fontSize: 11.5, height: 1.4),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        _field(_confirmCtrl, t('confirm_pass'), Icons.verified_user_outlined, obscure: true),
      ],
      if (_errorKey != null) ...<Widget>[
        const SizedBox(height: 12),
        _message(t(_errorKey!), isError: true),
      ],
      if (_noticeKey != null) ...<Widget>[
        const SizedBox(height: 12),
        _message(t(_noticeKey!), isError: false),
      ],
      const SizedBox(height: 18),
      SizedBox(
        width: double.infinity,
        child: LiquidButton(
          onPressed: _loading ? null : _submit,
          minHeight: 52,
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 15),
          child: _loading
              ? const SizedBox(
                  width: 20,
                  height: 20,
                  child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                )
              : Text(
                  _isLogin ? t('sign_in') : t('sign_up'),
                  style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15),
                ),
        ),
      ),
      if (_errorKey == 'auth_err_not_confirmed' || _noticeKey == 'auth_resent') ...<Widget>[
        const SizedBox(height: 6),
        TextButton(
          onPressed: _resending ? null : _resend,
          child: Text(
            _resending ? '...' : t('auth_resend'),
            style: const TextStyle(color: AppTheme.turquoise, fontSize: 12.5),
          ),
        ),
      ],
    ];
  }

  List<Widget> _buildConfirmation(String Function(String) t) {
    return <Widget>[
      EntranceIn(
        offset: const Offset(0, 14),
        child: Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: AppTheme.emerald.withOpacity(0.14),
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: AppTheme.turquoise.withOpacity(0.35)),
          ),
          child: Column(
            children: <Widget>[
              Row(
                children: <Widget>[
                  const Icon(Icons.mark_email_read_outlined, color: AppTheme.turquoise, size: 20),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      t('auth_check_email'),
                      style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 14),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                t('auth_check_email_desc'),
                style: const TextStyle(color: Colors.white70, fontSize: 12.5, height: 1.5),
              ),
              const SizedBox(height: 4),
              Text(
                _pendingEmail ?? '',
                style: const TextStyle(color: AppTheme.turquoise, fontSize: 12.5, fontWeight: FontWeight.w700),
              ),
            ],
          ),
        ),
      ),
      if (_errorKey != null) ...<Widget>[
        const SizedBox(height: 12),
        _message(t(_errorKey!), isError: true),
      ],
      if (_noticeKey == 'auth_resent') ...<Widget>[
        const SizedBox(height: 12),
        _message(t('auth_resent'), isError: false),
      ],
      const SizedBox(height: 18),
      SizedBox(
        width: double.infinity,
        child: LiquidButton(
          variant: LiquidVariant.secondary,
          onPressed: _resending ? null : _resend,
          child: Text(_resending ? '...' : t('auth_resend')),
        ),
      ),
      const SizedBox(height: 8),
      TextButton(
        onPressed: () => setState(() {
          _pendingEmail = null;
          _noticeKey = null;
          _errorKey = null;
          _isLogin = true;
        }),
        child: Text(
          t('auth_back_to_login'),
          style: const TextStyle(color: Colors.white70, fontSize: 12.5),
        ),
      ),
    ];
  }

  void _switchMode(bool login) {
    setState(() {
      _isLogin = login;
      _errorKey = null;
      _noticeKey = null;
    });
  }

  Widget _tab(String label, bool active, VoidCallback onTap) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 260),
        curve: kPremiumEase,
        padding: const EdgeInsets.symmetric(vertical: 10),
        decoration: BoxDecoration(
          gradient: active ? AppTheme.emeraldButtonGradient : null,
          borderRadius: BorderRadius.circular(11),
        ),
        alignment: Alignment.center,
        child: Text(
          label,
          style: TextStyle(
            fontWeight: FontWeight.bold,
            color: active ? Colors.white : Colors.white60,
          ),
        ),
      ),
    );
  }

  Widget _message(String text, {required bool isError}) {
    return EntranceIn(
      offset: const Offset(0, 8),
      duration: const Duration(milliseconds: 320),
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        decoration: BoxDecoration(
          color: (isError ? AppTheme.dangerRed : AppTheme.emerald).withOpacity(0.12),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: (isError ? AppTheme.dangerRed : AppTheme.turquoise).withOpacity(0.35),
          ),
        ),
        child: Text(
          text,
          textAlign: TextAlign.center,
          style: TextStyle(
            color: isError ? const Color(0xFFFFB4B4) : const Color(0xFF9DF5E4),
            fontSize: 12.5,
            height: 1.45,
          ),
        ),
      ),
    );
  }

  Widget _field(TextEditingController c, String hint, IconData icon, {bool obscure = false}) {
    return TextField(
      controller: c,
      obscureText: obscure,
      onSubmitted: (_) => _submit(),
      decoration: InputDecoration(
        prefixIcon: Icon(icon, color: AppTheme.turquoise, size: 20),
        hintText: hint,
        filled: true,
        fillColor: AppTheme.spaceNavy,
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: Colors.white12),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: Colors.white12),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: AppTheme.turquoise),
        ),
      ),
    );
  }
}
