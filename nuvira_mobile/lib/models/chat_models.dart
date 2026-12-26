/// One verified source, as the API returns it: a real page with a publisher.
class SourceRef {
  final String title;
  final String publisher;
  final String url;

  const SourceRef({this.title = '', this.publisher = '', this.url = ''});

  Map<String, dynamic> toJson() => {
        'title': title,
        'publisher': publisher,
        'url': url,
      };

  factory SourceRef.fromJson(dynamic value) {
    if (value is String) {
      // Sessions stored by older builds kept a plain label.
      return SourceRef(title: value);
    }
    if (value is Map) {
      return SourceRef(
        title: (value['title'] ?? '').toString(),
        publisher: (value['publisher'] ?? '').toString(),
        url: (value['url'] ?? '').toString(),
      );
    }
    return const SourceRef();
  }
}

class ChatMessage {
  final String id;
  final String role;
  final String content;
  final DateTime timestamp;
  final List<SourceRef> sources;
  final String? attachmentName;
  String? feedback;
  bool animateTypewriter;

  ChatMessage({
    required this.id,
    required this.role,
    required this.content,
    required this.timestamp,
    this.sources = const [],
    this.attachmentName,
    this.feedback,
    this.animateTypewriter = false,
  });

  Map<String, dynamic> toJson() => {
        'id': id,
        'role': role,
        'content': content,
        'timestamp': timestamp.toIso8601String(),
        'sources': sources.map((source) => source.toJson()).toList(),
        'attachmentName': attachmentName,
        'feedback': feedback,
      };

  factory ChatMessage.fromJson(Map<String, dynamic> json) => ChatMessage(
        id: json['id']?.toString() ?? DateTime.now().millisecondsSinceEpoch.toString(),
        role: json['role']?.toString() ?? 'assistant',
        content: json['content']?.toString() ?? '',
        timestamp: DateTime.tryParse(json['timestamp']?.toString() ?? '') ?? DateTime.now(),
        sources: (json['sources'] as List?)?.map(SourceRef.fromJson).toList() ?? const [],
        attachmentName: json['attachmentName']?.toString(),
        feedback: json['feedback']?.toString(),
        animateTypewriter: false,
      );
}

class ChatSession {
  final String id;
  String title;
  final List<ChatMessage> messages;
  DateTime updatedAt;
  bool isPinned;

  /// The conversation this session belongs to on the backend, once the server
  /// has stored the first exchange. Null until then.
  String? conversationId;

  ChatSession({
    required this.id,
    required this.title,
    required this.messages,
    required this.updatedAt,
    this.isPinned = false,
    this.conversationId,
  });

  Map<String, dynamic> toJson() => {
        'id': id,
        'title': title,
        'messages': messages.map((m) => m.toJson()).toList(),
        'updatedAt': updatedAt.toIso8601String(),
        'isPinned': isPinned,
        'conversationId': conversationId,
      };

  factory ChatSession.fromJson(Map<String, dynamic> json) => ChatSession(
        id: json['id']?.toString() ?? '',
        title: json['title']?.toString() ?? 'New Conversation',
        messages: (json['messages'] as List?)
                ?.map((m) => ChatMessage.fromJson(Map<String, dynamic>.from(m)))
                .toList() ??
            [],
        updatedAt: DateTime.tryParse(json['updatedAt']?.toString() ?? '') ?? DateTime.now(),
        isPinned: json['isPinned'] == true,
        conversationId: json['conversationId']?.toString(),
      );
}
