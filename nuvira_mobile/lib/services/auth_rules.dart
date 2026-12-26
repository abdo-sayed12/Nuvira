import '../services/api_service.dart';

/// The rules the Supabase project enforces (password_min_length 8, one
/// lowercase, one uppercase, one digit, one symbol). Checking them here means a
/// user finds out before the request, in their own language.
class AuthRules {
  static const int minLength = 8;

  static bool hasLower(String value) => RegExp(r'[a-z]').hasMatch(value);
  static bool hasUpper(String value) => RegExp(r'[A-Z]').hasMatch(value);
  static bool hasDigit(String value) => RegExp(r'[0-9]').hasMatch(value);
  static bool hasSymbol(String value) =>
      RegExp(r'''[!@#$%^&*()_+\-=\[\]{};':"\\|<>?,./`~]''').hasMatch(value);

  static bool isStrong(String value) =>
      value.length >= minLength &&
      hasLower(value) &&
      hasUpper(value) &&
      hasDigit(value) &&
      hasSymbol(value);

  static bool isEmail(String value) => RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(value);
}

/// The localisation key for each way sign-in can fail.
String authMessageKey(AuthFailure failure) {
  switch (failure) {
    case AuthFailure.notConfigured:
      return 'auth_err_not_configured';
    case AuthFailure.offline:
      return 'auth_err_offline';
    case AuthFailure.timeout:
      return 'auth_err_timeout';
    case AuthFailure.invalidCredentials:
      return 'auth_err_invalid';
    case AuthFailure.emailNotConfirmed:
      return 'auth_err_not_confirmed';
    case AuthFailure.weakPassword:
      return 'auth_err_weak_password';
    case AuthFailure.userExists:
      return 'auth_err_exists';
    case AuthFailure.rateLimited:
      return 'auth_err_rate_limited';
    case AuthFailure.emailInvalid:
      return 'auth_err_email';
    case AuthFailure.confirmationRequired:
      return 'auth_check_email_desc';
    case AuthFailure.server:
      return 'auth_err_server';
  }
}
