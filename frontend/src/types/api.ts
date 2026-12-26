export type RiskLevel = "normal" | "caution" | "urgent";

export interface Source {
  title: string;
  publisher: string;
  url: string;
  retrieved_at: string;
}

export interface ChatReply {
  conversation_id?: string | null;
  answer: string;
  risk_level?: RiskLevel;
  response_type?: "medical" | "greeting" | "off_topic" | "urgent";
  sources: Source[];
  retrieval?: {
    chunks_used: number;
    generation_mode: "groq" | "grounded_fallback" | "safety";
  };
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  body: string;
  reply?: ChatReply;
  fileName?: string;
  timestamp?: string;
  isNewlyGenerated?: boolean;
}

export interface MessageHistory {
  role: "user" | "assistant";
  content: string;
  timestamp?: string;
}
