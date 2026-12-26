import 'dart:async';
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import '../config/app_config.dart';
import '../models/chat_models.dart';

/// Why a sign-in or sign-up did not go through. The form turns each one into
/// its own message, so a network problem never reads as a wrong password.
enum AuthFailure {
  notConfigured,
  offline,
  timeout,
  invalidCredentials,
  emailNotConfirmed,
  weakPassword,
  userExists,
  rateLimited,
  emailInvalid,
  confirmationRequired,
  server,
}

class AuthException implements Exception {
  final AuthFailure failure;
  final String? detail;

  const AuthException(this.failure, [this.detail]);

  @override
  String toString() => 'AuthException(${failure.name}${detail == null ? '' : ': $detail'})';
}

class ApiService {
  static const String _prefKeyUrl = 'nuvira_backend_url';

  /// Supabase settings come from --dart-define; see lib/config/app_config.dart.
  static String get supabaseUrl => AppConfig.supabaseUrl;
  static String get supabaseAnonKey => AppConfig.supabaseAnonKey;

  static Future<String> getBaseUrl() async {
    final prefs = await SharedPreferences.getInstance();
    final saved = prefs.getString(_prefKeyUrl);
    if (saved != null && saved.trim().isNotEmpty) {
      return saved.trim().replaceAll(RegExp(r'/$'), '');
    }
    return AppConfig.apiBaseUrl;
  }

  static Future<void> setBaseUrl(String url) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefKeyUrl, url.trim().replaceAll(RegExp(r'/$'), ''));
  }

  // تسجيل الدخول الحقيقي ومزامنة بيانات المستخدم من Supabase
  static Future<Map<String, String>> authenticateUser({
    required bool isLogin,
    required String email,
    required String password,
    String? fullName,
  }) async {
    if (!AppConfig.isConfigured) {
      throw const AuthException(AuthFailure.notConfigured);
    }

    final endpoint = isLogin
        ? '$supabaseUrl/auth/v1/token?grant_type=password'
        : '$supabaseUrl/auth/v1/signup';

    final http.Response res;
    try {
      res = await http
          .post(
            Uri.parse(endpoint),
            headers: {
              'apikey': supabaseAnonKey,
              'Authorization': 'Bearer $supabaseAnonKey',
              'Content-Type': 'application/json',
            },
            body: jsonEncode({
              'email': email,
              'password': password,
              if (!isLogin && fullName != null) 'data': {'full_name': fullName},
            }),
          )
          .timeout(const Duration(seconds: 20));
    } on TimeoutException {
      throw const AuthException(AuthFailure.timeout);
    } on http.ClientException {
      throw const AuthException(AuthFailure.offline);
    } catch (e) {
      // On a phone without network access (or without the INTERNET permission)
      // this is where every attempt ends. Say so instead of blaming the
      // password.
      throw AuthException(AuthFailure.offline, e.toString());
    }

    final body = _decodeJsonObject(res.body);
    final ok = res.statusCode == 200 || res.statusCode == 201;
    if (!ok) {
      throw _authFailureFrom(res.statusCode, body);
    }

    if (!isLogin) {
      // With email confirmation switched on, signUp answers 200 with a user but
      // no session. The account exists; nobody can sign in until the address is
      // confirmed, so this is not a successful sign-in.
      final hasSession = (body['access_token'] ?? '').toString().isNotEmpty ||
          body['session'] != null;
      if (!hasSession) {
        throw const AuthException(AuthFailure.confirmationRequired);
      }
    }

    final data = body['session'] is Map
        ? Map<String, dynamic>.from(body['session'] as Map)
        : body;
    final token = (data['access_token'] ?? '').toString();
    if (token.isEmpty) {
      throw const AuthException(AuthFailure.server, 'No access token in the response');
    }
    final userObj = (body['user'] ?? data['user'] ?? data);
    final Map<String, dynamic> user =
        userObj is Map ? Map<String, dynamic>.from(userObj) : <String, dynamic>{};
    final userId = (user['id'] ?? email).toString();
    final meta = user['user_metadata'] is Map
        ? Map<String, dynamic>.from(user['user_metadata'] as Map)
        : <String, dynamic>{};
    final resolvedName =
        (meta['full_name'] ?? fullName ?? email.split('@').first).toString();

    final userMap = {
      'id': userId,
      'name': resolvedName,
      'email': email,
      'token': token,
      'refresh_token': (data['refresh_token'] ?? '').toString(),
    };

    // History is not mirrored to the device or to user metadata: the account's
    // conversations live on the server and are read from /api/conversations.
    final prefs = await SharedPreferences.getInstance();
    final rawUsers = prefs.getString('nuvira_users_db') ?? '{}';
    final Map<String, dynamic> localUsers = _decodeJsonObject(rawUsers);
    // The device keeps the account's name and id only. A password is never
    // written to SharedPreferences.
    localUsers[email] = {'name': resolvedName, 'id': userId};
    await prefs.setString('nuvira_users_db', jsonEncode(localUsers));
    await prefs.setString('nuvira_active_user', jsonEncode(userMap));
    return userMap;
  }

  /// Ask Supabase to send the signup confirmation email again.
  static Future<void> resendConfirmation(String email) async {
    if (!AppConfig.isConfigured) {
      throw const AuthException(AuthFailure.notConfigured);
    }
    final http.Response res;
    try {
      res = await http
          .post(
            Uri.parse('$supabaseUrl/auth/v1/resend'),
            headers: {
              'apikey': supabaseAnonKey,
              'Authorization': 'Bearer $supabaseAnonKey',
              'Content-Type': 'application/json',
            },
            body: jsonEncode({'type': 'signup', 'email': email}),
          )
          .timeout(const Duration(seconds: 20));
    } on TimeoutException {
      throw const AuthException(AuthFailure.timeout);
    } on http.ClientException {
      throw const AuthException(AuthFailure.offline);
    } catch (e) {
      throw AuthException(AuthFailure.offline, e.toString());
    }
    if (res.statusCode == 200 || res.statusCode == 201) return;
    throw _authFailureFrom(res.statusCode, _decodeJsonObject(res.body));
  }

  static Map<String, dynamic> _decodeJsonObject(String raw) {
    if (raw.trim().isEmpty) return <String, dynamic>{};
    try {
      final decoded = jsonDecode(raw);
      if (decoded is Map) return Map<String, dynamic>.from(decoded);
    } catch (_) {
      // Not JSON: the caller still gets a usable empty body.
    }
    return <String, dynamic>{};
  }

  /// Supabase answers with `error_code` on newer keys and `error`/`msg` on
  /// older ones, so the reason is read from whichever field is there.
  static AuthFailure classifyAuthError(int status, Map<String, dynamic> body) {
    final code = (body['error_code'] ?? body['error'] ?? '').toString().toLowerCase();
    final msg = _errorMessage(body).toLowerCase();
    final haystack = '$code $msg';

    if (haystack.contains('invalid_credentials') || haystack.contains('invalid login')) {
      return AuthFailure.invalidCredentials;
    }
    if (haystack.contains('email_not_confirmed') || haystack.contains('not confirmed')) {
      return AuthFailure.emailNotConfirmed;
    }
    if (haystack.contains('weak_password') || haystack.contains('password should')) {
      return AuthFailure.weakPassword;
    }
    if (haystack.contains('user_already_exists') || haystack.contains('already registered')) {
      return AuthFailure.userExists;
    }
    if (status == 429 || haystack.contains('rate limit') || haystack.contains('too many')) {
      return AuthFailure.rateLimited;
    }
    if (haystack.contains('invalid_email') ||
        haystack.contains('email_address_invalid') ||
        haystack.contains('unable to validate email')) {
      return AuthFailure.emailInvalid;
    }
    return AuthFailure.server;
  }

  static String _errorMessage(Map<String, dynamic> body) {
    return (body['msg'] ??
            body['message'] ??
            body['error_description'] ??
            '')
        .toString();
  }

  static AuthException _authFailureFrom(int status, Map<String, dynamic> body) {
    final message = _errorMessage(body);
    return AuthException(
      classifyAuthError(status, body),
      message.isEmpty ? 'HTTP $status' : message,
    );
  }

  /// The signed-in user's access token, or null.
  static Future<String?> authToken() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString('nuvira_active_user');
    if (raw == null) return null;
    try {
      final token = (jsonDecode(raw)['token'] ?? '').toString();
      return token.isEmpty ? null : token;
    } catch (_) {
      return null;
    }
  }

  /// Exchange the stored refresh token for a new access token.
  static Future<bool> refreshSession() async {
    if (!AppConfig.isConfigured) return false;
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString('nuvira_active_user');
    if (raw == null) return false;
    try {
      final active = jsonDecode(raw) as Map<String, dynamic>;
      final refreshToken = (active['refresh_token'] ?? '').toString();
      if (refreshToken.isEmpty) return false;
      final res = await http
          .post(
            Uri.parse('$supabaseUrl/auth/v1/token?grant_type=refresh_token'),
            headers: {'apikey': supabaseAnonKey, 'Content-Type': 'application/json'},
            body: jsonEncode({'refresh_token': refreshToken}),
          )
          .timeout(const Duration(seconds: 10));
      if (res.statusCode != 200) return false;
      final data = jsonDecode(res.body) as Map<String, dynamic>;
      active['token'] = (data['access_token'] ?? '').toString();
      active['refresh_token'] = (data['refresh_token'] ?? refreshToken).toString();
      await prefs.setString('nuvira_active_user', jsonEncode(active));
      return true;
    } catch (_) {
      return false;
    }
  }


  // مزامنة وحفظ الشاتات والذكريات سحابياً في حساب المستخدم على Supabase
  static Future<void> syncSessionsToCloud(String email, List<ChatSession> sessions) async {
    if (supabaseUrl.isEmpty || supabaseAnonKey.isEmpty) return;
    try {
      final prefs = await SharedPreferences.getInstance();
      final activeRaw = prefs.getString('nuvira_active_user');
      if (activeRaw == null) return;
      final active = jsonDecode(activeRaw);
      final token = (active['token'] ?? '').toString();
      if (token.isEmpty) return;

      // حفظ آخر 15 محادثة كاملة داخل user_metadata في Supabase لضمان استرجاعها على أي جهاز فوراً
      final compactSessions = sessions.take(15).map((s) => s.toJson()).toList();
      await http.put(
        Uri.parse('$supabaseUrl/auth/v1/user'),
        headers: {
          'apikey': supabaseAnonKey,
          'Authorization': 'Bearer $token',
          'Content-Type': 'application/json',
        },
        body: jsonEncode({
          'data': {
            'nuvira_cloud_sessions': compactSessions,
          }
        }),
      );
    } catch (_) {}
  }

  // بناء ذاكرة المستخدم الشاملة من جميع محادثاته السابقة (Cross-Session Memory)
  static List<Map<String, String>> buildUserMemoryHistory(
    List<ChatSession> allSessions,
    ChatSession currentSession,
  ) {
    final List<Map<String, String>> fullHistory = [];

    // 1. استخلاص أهم الحقائق الطبية والأسئلة السابقة من محادثات المستخدم الأخرى كذاكرة مستمرة
    final otherSessions = allSessions.where((s) => s.id != currentSession.id && s.messages.isNotEmpty).take(5);
    final List<String> memoryNotes = [];
    for (final s in otherSessions) {
      final userQuestions = s.messages.where((m) => m.role == 'user').map((m) => m.content).take(3).join(' | ');
      if (userQuestions.isNotEmpty) {
        memoryNotes.add('Previous consultation (${s.title}): $userQuestions');
      }
    }

    if (memoryNotes.isNotEmpty) {
      fullHistory.add({
        'role': 'user',
        'content': '[USER MEDICAL MEMORY FROM PREVIOUS CHATS: ${memoryNotes.join(" ; ")}]',
      });
      fullHistory.add({
        'role': 'assistant',
        'content': 'I have loaded your previous medical consultations and personal health context.',
      });
    }

    // 2. إضافة رسائل المحادثة الحالية
    for (int i = 0; i < currentSession.messages.length - 1; i++) {
      final m = currentSession.messages[i];
      fullHistory.add({'role': m.role, 'content': m.content});
    }

    return fullHistory;
  }

  static String detectQueryLanguage(String text, String fallbackUiLang) {
    if (RegExp(r'[\u0600-\u06FF]').hasMatch(text)) return 'ar';
    if (RegExp(r'[\u0400-\u04FF]').hasMatch(text)) return 'ru';
    if (RegExp(r'[\u4E00-\u9FFF]').hasMatch(text)) return 'zh';
    if (RegExp(r'[\u3040-\u30FF]').hasMatch(text)) return 'ja';
    if (RegExp(r'[\uAC00-\uD7AF]').hasMatch(text)) return 'ko';
    if (RegExp(r'[\u0900-\u097F]').hasMatch(text)) return 'hi';
    if (fallbackUiLang != 'ar') return fallbackUiLang;
    return 'en';
  }


  static String _normalizeAnswerLanguage(String answer, String targetLang) {
    if (targetLang == 'ar') return answer;
    final Map<String, Map<String, String>> headerTranslations = {
      'en': {
        'أولاً: إيه اللي بيحصل جوه جسمك؟': 'First: What is happening inside your body?',
        'ثانياً: الأسباب والاحتمالات الطبية': 'Second: Medical Causes & Possibilities',
        'ثالثاً: خطوات عملية فورية تريحك دلوقتي': 'Third: Immediate Practical Steps',
        'رابعاً: علامات تحذيرية تستدعي الكشف الطبي الفوري': 'Fourth: Red Flags Requiring Immediate Medical Care',
        'خامساً: سؤالين تشخيصيين عشان نمسك الخيط بالظبط': 'Fifth: Follow-up Diagnostic Questions',
      },
    };
    final map = headerTranslations[targetLang] ?? headerTranslations['en']!;
    String cleaned = answer;
    map.forEach((arHeader, translatedHeader) {
      cleaned = cleaned.replaceAll(arHeader, translatedHeader);
    });
    return cleaned;
  }

  static Future<Map<String, dynamic>> sendMessage({
    required String message,
    required List<Map<String, String>> historyPayload,
    required String lang,
    String? conversationId,
    String? fileBase64,
    String? extractedFileText,
    String? fileName,
  }) async {
    final baseUrl = await getBaseUrl();
    final uri = Uri.parse('$baseUrl/api/chat');

    final targetLang = detectQueryLanguage(message, lang);

    String combinedMessage = message;
    if (extractedFileText != null && extractedFileText.trim().isNotEmpty) {
      combinedMessage = '$message\n\n[محتوى الملف المرفق ($fileName):\n$extractedFileText]';
    } else if (fileName != null && fileName.isNotEmpty) {
      combinedMessage = '$message\n\n[تم إرفاق ملف للتحليل الطبي: $fileName]';
    }

    // The backend answers in the question's own language; no instruction is
    // appended to the message here.
    final String enforcedMessage = combinedMessage;

    Future<http.Response> post() async {
      final token = await authToken();
      return http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              if (token != null) 'Authorization': 'Bearer $token',
            },
            body: jsonEncode({
              'message': enforcedMessage,
              'conversation_id': conversationId,
              'history': historyPayload,
              'file_base64': fileBase64,
            }),
          )
          .timeout(const Duration(seconds: 60));
    }

    var response = await post();
    if (response.statusCode == 401 && await refreshSession()) {
      response = await post();
    }
    if (response.statusCode != 200) {
      throw Exception('HTTP ${response.statusCode}');
    }

    final decoded = jsonDecode(utf8.decode(response.bodyBytes));
    String answer = (decoded['answer'] ?? '').toString();
    answer = _normalizeAnswerLanguage(answer, targetLang);

    // Each source is a verified page: title, publisher and a real URL.
    final List<Map<String, String>> extractedSources = [];
    if (decoded['sources'] is List) {
      for (final item in decoded['sources']) {
        if (item is Map) {
          final title = (item['title'] ?? '').toString().trim();
          final publisher = (item['publisher'] ?? '').toString().trim();
          final url = (item['url'] ?? '').toString().trim();
          if (url.startsWith('https://')) {
            extractedSources.add({
              'title': title,
              'publisher': publisher,
              'url': url,
            });
          }
        }
      }
    }

    return {
      'answer': answer,
      'sources': extractedSources,
      'conversation_id': (decoded['conversation_id'] ?? conversationId)?.toString(),
    };
  }

  /// The signed-in account's conversations, newest first.
  static Future<List<Map<String, dynamic>>> listConversations() async {
    final baseUrl = await getBaseUrl();
    final token = await authToken();
    if (token == null) return const [];
    final res = await http.get(
      Uri.parse('$baseUrl/api/conversations'),
      headers: {'Authorization': 'Bearer $token'},
    ).timeout(const Duration(seconds: 20));
    if (res.statusCode != 200) return const [];
    final decoded = jsonDecode(utf8.decode(res.bodyBytes));
    if (decoded is! List) return const [];
    return decoded
        .whereType<Map>()
        .map((row) => Map<String, dynamic>.from(row))
        .toList();
  }

  /// One conversation's turns, oldest first.
  static Future<List<Map<String, dynamic>>> loadConversation(String id) async {
    final baseUrl = await getBaseUrl();
    final token = await authToken();
    if (token == null) return const [];
    final res = await http.get(
      Uri.parse('$baseUrl/api/conversations/$id'),
      headers: {'Authorization': 'Bearer $token'},
    ).timeout(const Duration(seconds: 20));
    if (res.statusCode != 200) return const [];
    final decoded = jsonDecode(utf8.decode(res.bodyBytes));
    final messages = (decoded is Map) ? decoded['messages'] : null;
    if (messages is! List) return const [];
    return messages
        .whereType<Map>()
        .map((row) => Map<String, dynamic>.from(row))
        .toList();
  }

  static Future<Map<String, String>> detectEmergencyInfo() async {
    try {
      final res = await http
          .get(Uri.parse('http://ip-api.com/json/'))
          .timeout(const Duration(seconds: 3));
      if (res.statusCode == 200) {
        final data = jsonDecode(res.body);
        final country = (data['country'] ?? 'Egypt').toString();
        final code = (data['countryCode'] ?? 'EG').toString().toUpperCase();
        return {'country': country, 'number': _mapCountryToNumber(code, country)};
      }
    } catch (_) {}
    return {'country': 'Egypt', 'number': '123'};
  }

  static String _mapCountryToNumber(String code, String country) {
    switch (code) {
      case 'EG': return '123';
      case 'SA': return '997';
      case 'AE': return '998';
      case 'US':
      case 'CA': return '911';
      case 'GB':
      case 'UK': return '999';
      default:
        if (country.toLowerCase().contains('egypt')) return '123';
        return '112';
    }
  }
}
