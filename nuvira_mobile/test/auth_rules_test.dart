import 'package:flutter_test/flutter_test.dart';
import 'package:nuvira_mobile/services/api_service.dart';
import 'package:nuvira_mobile/services/auth_rules.dart';

void main() {
  group('the password rule matches the Supabase project', () {
    test('accepts a password with all four character classes', () {
      expect(AuthRules.isStrong('Nuvira-App2026!'), isTrue);
    });

    test('rejects a short password', () {
      expect(AuthRules.isStrong('Ab1!xyz'), isFalse);
    });

    test('rejects a password with no uppercase letter', () {
      expect(AuthRules.isStrong('nuvira-app2026!'), isFalse);
    });

    test('rejects a password with no lowercase letter', () {
      expect(AuthRules.isStrong('NUVIRA-APP2026!'), isFalse);
    });

    test('rejects a password with no digit', () {
      expect(AuthRules.isStrong('Nuvira-App!!!!'), isFalse);
    });

    test('rejects a password with no symbol', () {
      expect(AuthRules.isStrong('NuviraApp2026'), isFalse);
    });
  });

  group('email check', () {
    test('accepts an ordinary address', () {
      expect(AuthRules.isEmail('abdo1.sayed6@gmail.com'), isTrue);
    });

    test('rejects a value with no domain', () {
      expect(AuthRules.isEmail('abdo@'), isFalse);
    });

    test('rejects a value with no at sign', () {
      expect(AuthRules.isEmail('abdo.sayed6'), isFalse);
    });
  });

  group('Supabase answers map to their own failure', () {
    test('wrong password', () {
      expect(
        ApiService.classifyAuthError(400, <String, dynamic>{
          'code': 400,
          'error_code': 'invalid_credentials',
          'msg': 'Invalid login credentials',
        }),
        AuthFailure.invalidCredentials,
      );
    });

    test('unconfirmed email', () {
      expect(
        ApiService.classifyAuthError(400, <String, dynamic>{
          'code': 400,
          'error_code': 'email_not_confirmed',
          'msg': 'Email not confirmed',
        }),
        AuthFailure.emailNotConfirmed,
      );
    });

    test('weak password, the answer the project actually gave', () {
      expect(
        ApiService.classifyAuthError(422, <String, dynamic>{
          'code': 422,
          'error_code': 'weak_password',
          'msg': 'Password should contain at least one character of each: '
              'abcdefghijklmnopqrstuvwxyz, ABCDEFGHIJKLMNOPQRSTUVWXYZ, '
              '0123456789, !@#\$%^&*()_+-=[]{};',
        }),
        AuthFailure.weakPassword,
      );
    });

    test('address already registered', () {
      expect(
        ApiService.classifyAuthError(422, <String, dynamic>{
          'error_code': 'user_already_exists',
          'msg': 'User already registered',
        }),
        AuthFailure.userExists,
      );
    });

    test('too many attempts', () {
      expect(
        ApiService.classifyAuthError(429, <String, dynamic>{
          'error_code': 'over_email_send_rate_limit',
          'msg': 'email rate limit exceeded',
        }),
        AuthFailure.rateLimited,
      );
    });

    test('anything else is a server problem, never a wrong password', () {
      expect(
        ApiService.classifyAuthError(500, <String, dynamic>{'msg': 'boom'}),
        AuthFailure.server,
      );
      expect(ApiService.classifyAuthError(400, <String, dynamic>{}), AuthFailure.server);
    });
  });

  test('every failure has its own message key', () {
    final keys = AuthFailure.values.map(authMessageKey).toSet();
    expect(keys.length, AuthFailure.values.length);
    expect(keys.every((key) => key.startsWith('auth_')), isTrue);
  });

  test('an AuthException keeps the reason', () {
    const failure = AuthException(AuthFailure.offline);
    expect(failure.failure, AuthFailure.offline);
    expect(failure.toString(), contains('offline'));
  });
}
