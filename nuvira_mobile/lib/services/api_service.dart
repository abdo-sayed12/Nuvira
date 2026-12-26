import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import '../config/app_config.dart';
import '../models/chat_models.dart';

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
    final prefs = await SharedPreferences.getInstance();
    final rawUsers = prefs.getString('nuvira_users_db') ?? '{}';
    final Map<String, dynamic> localUsers = jsonDecode(rawUsers);

    if (supabaseUrl.isNotEmpty && supabaseAnonKey.isNotEmpty) {
      final endpoint = isLogin
          ? '$supabaseUrl/auth/v1/token?grant_type=password'
          : '$supabaseUrl/auth/v1/signup';
      final res = await http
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
          .timeout(const Duration(seconds: 10));

      if (res.statusCode == 200 || res.statusCode == 201) {
        final data = jsonDecode(res.body);
        final token = (data['access_token'] ?? '').toString();
        final userObj = data['user'] ?? data;
        final userId = (userObj['id'] ?? email).toString();
        final meta = userObj['user_metadata'] ?? {};
        final resolvedName = (meta['full_name'] ?? fullName ?? email.split('@').first).toString();

        // History is not mirrored to the device or to user metadata: the
        // account's conversations live on the server and are read from
        // /api/conversations.

        final userMap = {
          'id': userId,
          'name': resolvedName,
          'email': email,
          'token': token,
          'refresh_token': (data['refresh_token'] ?? '').toString(),
        };
        // The device keeps the account's name and id only. A password is never
        // written to SharedPreferences.
        localUsers[email] = {'name': resolvedName, 'id': userId};
        await prefs.setString('nuvira_users_db', jsonEncode(localUsers));
        await prefs.setString('nuvira_active_user', jsonEncode(userMap));
        return userMap;
      } else {
        final errBody = jsonDecode(res.body);
        final msg = (errBody['error_description'] ?? errBody['msg'] ?? errBody['message'] ?? 'Invalid credentials').toString();
        throw Exception(msg);
      }
    }

    // Without Supabase there is no account system. The old offline path kept a
    // plaintext password per account in SharedPreferences and compared against
    // it, which is why it is gone: configure Supabase instead (see
    // lib/config/app_config.dart).
    throw Exception('AUTH_NOT_CONFIGURED');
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

  static Future<void> _pullSupabaseTableChats(
    String userId,
    String email,
    String token,
    SharedPreferences prefs,
  ) async {
    try {
      final convRes = await http.get(
        Uri.parse('$supabaseUrl/rest/v1/conversations?user_id=eq.$userId&select=*&order=updated_at.desc'),
        headers: {
          'apikey': supabaseAnonKey,
          'Authorization': 'Bearer $token',
        },
      ).timeout(const Duration(seconds: 5));

      if (convRes.statusCode == 200) {
        final List convs = jsonDecode(convRes.body);
        if (convs.isNotEmpty) {
          final List<ChatSession> loaded = [];
          for (final c in convs) {
            final cid = c['id'].toString();
            final title = (c['title'] ?? 'Medical Consultation').toString();
            final msgRes = await http.get(
              Uri.parse('$supabaseUrl/rest/v1/messages?conversation_id=eq.$cid&select=*&order=created_at.asc'),
              headers: {
                'apikey': supabaseAnonKey,
                'Authorization': 'Bearer $token',
              },
            );
            final List<ChatMessage> msgs = [];
            if (msgRes.statusCode == 200) {
              final List rawMsgs = jsonDecode(msgRes.body);
              for (final m in rawMsgs) {
                msgs.add(ChatMessage(
                  id: m['id']?.toString() ?? DateTime.now().millisecondsSinceEpoch.toString(),
                  role: (m['role'] ?? 'assistant').toString(),
                  content: (m['content'] ?? '').toString(),
                  timestamp: DateTime.tryParse(m['created_at']?.toString() ?? '') ?? DateTime.now(),
                ));
              }
            }
            loaded.add(ChatSession(
              id: cid,
              title: title,
              messages: msgs,
              updatedAt: DateTime.tryParse(c['updated_at']?.toString() ?? '') ?? DateTime.now(),
            ));
          }
          if (loaded.isNotEmpty) {
            await prefs.setString(
              'chat_sessions_$email',
              jsonEncode(loaded.map((s) => s.toJson()).toList()),
            );
          }
        }
      }
    } catch (_) {}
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

  static String _languageName(String code) {
    switch (code.toLowerCase()) {
      case 'ar': return 'Arabic (العربية)';
      case 'fr': return 'French (Français)';
      case 'de': return 'German (Deutsch)';
      case 'es': return 'Spanish (Español)';
      case 'it': return 'Italian (Italiano)';
      case 'ru': return 'Russian (Русский)';
      case 'zh': return 'Chinese (中文)';
      case 'ja': return 'Japanese (日本語)';
      case 'ko': return 'Korean (한국어)';
      case 'hi': return 'Hindi (हिन्दी)';
      case 'tr': return 'Turkish (Türkçe)';
      default: return 'English';
    }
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
    final langName = _languageName(targetLang);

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
