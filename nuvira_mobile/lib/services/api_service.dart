import 'dart:convert';
import 'dart:typed_data';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import '../models/chat_models.dart';

class ApiService {
  static const String _prefKeyUrl = 'nuvira_backend_url';
  static const String liveBackendUrl = 'https://nuvira-api-codex-team2.vercel.app';
  static const String liveWebUrl = 'https://nuvira-ai.vercel.app';
  static const String supabaseUrl = 'https://zqyppizlirmlyorfdijl.supabase.co';
  static const String supabaseAnonKey =
      'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InpxeXBwaXpsaXJtbHlvcmZkaWpsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODg3OTI1MTEsImV4cCI6MjEwNDM2ODUxMX0.mAW6o2ehiHpNcAdZmafZucALsPEre0tMiMMi9QvHz6s';

  static Future<String> getBaseUrl() async {
    final prefs = await SharedPreferences.getInstance();
    final saved = prefs.getString(_prefKeyUrl)?.trim();
    if (saved != null &&
        saved.isNotEmpty &&
        !saved.contains('127.0.0.1') &&
        !saved.contains('10.0.2.2') &&
        !saved.contains('localhost')) {
      return saved.replaceAll(RegExp(r'/$'), '');
    }
    return liveBackendUrl;
  }

  static Future<void> setBaseUrl(String url) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefKeyUrl, url.trim().replaceAll(RegExp(r'/$'), ''));
  }

  static Future<String?> getAccessToken() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString('nuvira_active_user');
    if (raw == null) return null;
    try {
      final decoded = jsonDecode(raw);
      final token = (decoded['token'] ?? '').toString().trim();
      return token.isEmpty ? null : token;
    } catch (_) {
      return null;
    }
  }

  static Future<String?> refreshSessionToken() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString('nuvira_active_user');
    if (raw == null) return null;
    try {
      final Map<String, dynamic> user = Map<String, dynamic>.from(jsonDecode(raw));
      final refreshToken = (user['refresh_token'] ?? '').toString().trim();
      if (refreshToken.isEmpty) return null;

      final res = await http
          .post(
            Uri.parse('$supabaseUrl/auth/v1/token?grant_type=refresh_token'),
            headers: {
              'apikey': supabaseAnonKey,
              'Content-Type': 'application/json',
            },
            body: jsonEncode({'refresh_token': refreshToken}),
          )
          .timeout(const Duration(seconds: 10));

      if (res.statusCode == 200) {
        final data = jsonDecode(res.body);
        final newAccess = (data['access_token'] ?? '').toString();
        final newRefresh = (data['refresh_token'] ?? refreshToken).toString();
        if (newAccess.isNotEmpty) {
          user['token'] = newAccess;
          user['refresh_token'] = newRefresh;
          await prefs.setString('nuvira_active_user', jsonEncode(user));
          return newAccess;
        }
      }
    } catch (_) {}
    return null;
  }

  static Future<Map<String, String>> authenticateUser({
    required bool isLogin,
    required String email,
    required String password,
    String? fullName,
  }) async {
    final prefs = await SharedPreferences.getInstance();
    // Clean up legacy plaintext password store if it exists from older builds.
    await prefs.remove('nuvira_users_db');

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
        .timeout(const Duration(seconds: 15));

    if (res.statusCode == 200 || res.statusCode == 201) {
      final data = jsonDecode(res.body);
      final token = (data['access_token'] ?? '').toString();
      final refreshToken = (data['refresh_token'] ?? '').toString();
      final userObj = data['user'] ?? data;
      final userId = (userObj['id'] ?? '').toString();
      final meta = userObj['user_metadata'] ?? {};
      final resolvedName =
          (meta['full_name'] ?? fullName ?? email.split('@').first).toString();

      if (!isLogin && token.isEmpty) {
        throw Exception('CHECK_EMAIL_VERIFICATION');
      }

      final userMap = {
        'id': userId,
        'name': resolvedName,
        'email': email.toLowerCase(),
        'token': token,
        'refresh_token': refreshToken,
      };
      await prefs.setString('nuvira_active_user', jsonEncode(userMap));

      if (token.isNotEmpty) {
        await fetchConversations(email: email.toLowerCase(), tokenOverride: token);
      }
      return userMap;
    }

    final errBody = jsonDecode(utf8.decode(res.bodyBytes));
    final msg = (errBody['error_description'] ??
            errBody['msg'] ??
            errBody['message'] ??
            'Authentication failed')
        .toString();
    throw Exception(msg);
  }

  static Future<List<ChatSession>> fetchConversations({
    required String email,
    String? tokenOverride,
  }) async {
    final prefs = await SharedPreferences.getInstance();
    String? token = tokenOverride ?? await getAccessToken();
    if (token == null || token.isEmpty) return [];

    final baseUrl = await getBaseUrl();
    http.Response res;
    try {
      res = await http.get(
        Uri.parse('$baseUrl/api/conversations'),
        headers: {
          'Authorization': 'Bearer $token',
          'Content-Type': 'application/json',
        },
      ).timeout(const Duration(seconds: 12));

      if (res.statusCode == 401) {
        final refreshed = await refreshSessionToken();
        if (refreshed != null) {
          token = refreshed;
          res = await http.get(
            Uri.parse('$baseUrl/api/conversations'),
            headers: {
              'Authorization': 'Bearer $token',
              'Content-Type': 'application/json',
            },
          ).timeout(const Duration(seconds: 12));
        }
      }

      if (res.statusCode == 200) {
        final decoded = jsonDecode(utf8.decode(res.bodyBytes));
        final List rawConvs = (decoded['conversations'] as List?) ?? [];
        final List<ChatSession> loaded = rawConvs.map((c) {
          final String cid = c['id'].toString();
          final List rawMsgs = (c['messages'] as List?) ?? [];
          final List<ChatMessage> msgs = rawMsgs.map((m) {
            final reply = m['reply'] is Map ? Map<String, dynamic>.from(m['reply']) : null;
            final List<String> parsedSources = [];
            if (reply != null && reply['sources'] is List) {
              for (final src in (reply['sources'] as List)) {
                if (src is Map) {
                  final entry = formatSourceEntry(
                    rawTitle: src['title']?.toString(),
                    rawUrl: src['url']?.toString(),
                    rawPublisher: src['publisher']?.toString(),
                  );
                  if (entry != null) parsedSources.add(entry);
                }
              }
            }
            return ChatMessage(
              id: m['id']?.toString() ?? DateTime.now().millisecondsSinceEpoch.toString(),
              role: (m['role'] ?? 'assistant').toString(),
              content: (m['body'] ?? m['content'] ?? '').toString(),
              timestamp: DateTime.tryParse(m['timestamp']?.toString() ?? '') ?? DateTime.now(),
              sources: parsedSources,
              riskLevel: reply?['risk_level']?.toString(),
              responseType: reply?['response_type']?.toString(),
            );
          }).toList();

          return ChatSession(
            id: cid,
            conversationId: cid,
            title: (c['title'] ?? 'Medical Consultation').toString(),
            messages: msgs,
            updatedAt: DateTime.tryParse(c['updatedAt']?.toString() ?? '') ?? DateTime.now(),
          );
        }).toList();

        await prefs.setString(
          'chat_sessions_${email.toLowerCase()}',
          jsonEncode(loaded.map((s) => s.toJson()).toList()),
        );
        return loaded;
      }
    } catch (_) {}
    return [];
  }

  static Future<void> deleteConversation(String? conversationId) async {
    if (conversationId == null || conversationId.trim().isEmpty) return;
    final token = await getAccessToken();
    if (token == null) return;
    final baseUrl = await getBaseUrl();
    try {
      await http.delete(
        Uri.parse('$baseUrl/api/conversations/$conversationId'),
        headers: {'Authorization': 'Bearer $token'},
      ).timeout(const Duration(seconds: 8));
    } catch (_) {}
  }

  static List<Map<String, String>> buildUserMemoryHistory(
    List<ChatSession> allSessions,
    ChatSession currentSession,
  ) {
    final List<Map<String, String>> fullHistory = [];
    for (int i = 0; i < currentSession.messages.length - 1; i++) {
      final m = currentSession.messages[i];
      fullHistory.add({'role': m.role, 'content': m.content});
    }
    return fullHistory;
  }

  static String? formatSourceEntry({
    String? rawTitle,
    String? rawUrl,
    String? rawPublisher,
  }) {
    final url = (rawUrl ?? '').trim();
    if (!url.startsWith('https://')) return null;

    String title = (rawTitle ?? '').trim();
    if (title.isEmpty) {
      title = Uri.tryParse(url)?.host.replaceFirst('www.', '') ?? 'Verified Source';
    }
    if (title.length > 56) {
      title = '${title.substring(0, 56)}...';
    }
    final publisher = (rawPublisher ?? '').trim();
    final label = publisher.isNotEmpty ? '$title · $publisher' : title;
    return '$label|||$url';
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
    String? token = await getAccessToken();

    String combinedMessage = message;
    if (extractedFileText != null && extractedFileText.trim().isNotEmpty) {
      final safeExtract = extractedFileText.trim();
      final clipped = safeExtract.length > 3000 ? safeExtract.substring(0, 3000) : safeExtract;
      combinedMessage = '$message\n\n[محتوى الملف المرفق ($fileName):\n$clipped]';
    } else if (fileName != null && fileName.isNotEmpty) {
      combinedMessage = '$message\n\n[تم إرفاق ملف للتحليل: $fileName]';
    }

    final bool hasUuid = conversationId != null &&
        RegExp(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')
            .hasMatch(conversationId);

    final bodyJson = jsonEncode({
      'message': combinedMessage,
      'conversation_id': hasUuid ? conversationId : null,
      'history': historyPayload,
      'file_base64': fileBase64,
    });

    Future<http.Response> postChat(String? bearer) {
      return http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              if (bearer != null && bearer.isNotEmpty) 'Authorization': 'Bearer $bearer',
            },
            body: bodyJson,
          )
          .timeout(const Duration(seconds: 60));
    }

    var response = await postChat(token);
    if (response.statusCode == 401) {
      final refreshed = await refreshSessionToken();
      if (refreshed != null) {
        response = await postChat(refreshed);
      }
    }

    if (response.statusCode == 200) {
      final decoded = jsonDecode(utf8.decode(response.bodyBytes));
      final String answer = (decoded['answer'] ?? '').toString();
      final String? returnedConvId = decoded['conversation_id']?.toString();
      final String riskLevel = (decoded['risk_level'] ?? 'normal').toString();
      final String? responseType = decoded['response_type']?.toString();

      final List<String> extractedSources = [];
      if (decoded['sources'] is List) {
        for (final item in decoded['sources']) {
          if (item is Map) {
            final entry = formatSourceEntry(
              rawTitle: item['title']?.toString(),
              rawUrl: item['url']?.toString(),
              rawPublisher: item['publisher']?.toString(),
            );
            if (entry != null) extractedSources.add(entry);
          }
        }
      }

      return {
        'answer': answer,
        'sources': extractedSources,
        'risk_level': riskLevel,
        'response_type': responseType,
        'conversation_id': returnedConvId,
      };
    }

    String detail = 'HTTP ${response.statusCode}';
    try {
      final err = jsonDecode(utf8.decode(response.bodyBytes));
      if (err['detail'] != null) detail = err['detail'].toString();
    } catch (_) {}
    throw Exception(detail);
  }

  static Future<String> transcribeAudio(Uint8List audioBytes, {String filename = 'recording.m4a'}) async {
    final baseUrl = await getBaseUrl();
    final uri = Uri.parse('$baseUrl/api/transcribe');
    String? token = await getAccessToken();

    Future<http.StreamedResponse> postMultipart(String? bearer) async {
      final req = http.MultipartRequest('POST', uri);
      if (bearer != null && bearer.isNotEmpty) {
        req.headers['Authorization'] = 'Bearer $bearer';
      }
      req.files.add(http.MultipartFile.fromBytes('file', audioBytes, filename: filename));
      return req.send().timeout(const Duration(seconds: 30));
    }

    var streamed = await postMultipart(token);
    if (streamed.statusCode == 401) {
      final refreshed = await refreshSessionToken();
      if (refreshed != null) {
        streamed = await postMultipart(refreshed);
      }
    }

    final bodyBytes = await streamed.stream.toBytes();
    final bodyText = utf8.decode(bodyBytes);
    if (streamed.statusCode == 200) {
      final decoded = jsonDecode(bodyText);
      return (decoded['text'] ?? '').toString().trim();
    }
    throw Exception('Transcription failed (${streamed.statusCode})');
  }

  static Future<Uint8List?> fetchTtsAudio(String text, {String? lang}) async {
    final baseUrl = await getBaseUrl();
    final uri = Uri.parse('$baseUrl/api/tts');
    String? token = await getAccessToken();

    Future<http.Response> postTts(String? bearer) {
      return http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              if (bearer != null && bearer.isNotEmpty) 'Authorization': 'Bearer $bearer',
            },
            body: jsonEncode({'text': text, if (lang != null) 'lang': lang}),
          )
          .timeout(const Duration(seconds: 20));
    }

    var response = await postTts(token);
    if (response.statusCode == 401) {
      final refreshed = await refreshSessionToken();
      if (refreshed != null) {
        response = await postTts(refreshed);
      }
    }

    if (response.statusCode == 204) return null;
    if (response.statusCode == 200 && response.bodyBytes.isNotEmpty) {
      return response.bodyBytes;
    }
    throw Exception('TTS failed (${response.statusCode})');
  }

  static Future<Map<String, String>> detectEmergencyInfo({bool isRtl = false}) async {
    try {
      final baseUrl = await getBaseUrl();
      final res = await http
          .get(Uri.parse('$baseUrl/api/emergency-info'))
          .timeout(const Duration(seconds: 5));
      if (res.statusCode == 200) {
        final data = jsonDecode(utf8.decode(res.bodyBytes));
        final number = (data['number'] ?? '').toString().trim();
        final country = isRtl
            ? (data['country_ar'] ?? data['country_en'] ?? '').toString().trim()
            : (data['country_en'] ?? data['country_ar'] ?? '').toString().trim();
        if (number.isNotEmpty) {
          return {'country': country, 'number': number};
        }
      }
    } catch (_) {}

    for (final provider in [
      ['https://get.geojs.io/v1/ip/country.json', 'country', 'name'],
      ['https://ipwho.is/', 'country_code', 'country'],
    ]) {
      try {
        final res = await http
            .get(Uri.parse(provider[0]))
            .timeout(const Duration(seconds: 4));
        if (res.statusCode == 200) {
          final data = jsonDecode(utf8.decode(res.bodyBytes));
          final code = (data[provider[1]] ?? '').toString().trim().toUpperCase();
          final country = (data[provider[2]] ?? code).toString().trim();
          if (code.length == 2) {
            return {'country': country, 'number': _mapCountryToNumber(code)};
          }
        }
      } catch (_) {}
    }

    return {'country': isRtl ? 'مصر (تلقائي)' : 'Egypt (fallback)', 'number': '123'};
  }

  static String _mapCountryToNumber(String code) {
    switch (code) {
      case 'EG': return '123';
      case 'SA': return '997';
      case 'AE': return '998';
      case 'KW': return '112';
      case 'QA':
      case 'BH':
      case 'GB':
      case 'UK': return '999';
      case 'OM': return '9999';
      case 'JO':
      case 'US':
      case 'CA': return '911';
      case 'LB': return '140';
      case 'MA': return '15';
      case 'TN': return '190';
      case 'DZ': return '14';
      default: return '112';
    }
  }

  static Future<Map<String, dynamic>?> checkAppUpdate(int currentVersionCode) async {
    try {
      final res = await http
          .get(Uri.parse('$liveWebUrl/app-version.json'))
          .timeout(const Duration(seconds: 4));
      if (res.statusCode == 200) {
        final data = jsonDecode(utf8.decode(res.bodyBytes));
        final latestCode = int.tryParse(data['versionCode']?.toString() ?? '0') ?? 0;
        if (latestCode > currentVersionCode) {
          return {
            'versionName': (data['versionName'] ?? '').toString(),
            'downloadUrl': (data['downloadUrl'] ?? '$liveWebUrl/Nuvira.apk').toString(),
          };
        }
      }
    } catch (_) {}
    return null;
  }
}
