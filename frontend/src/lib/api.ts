/* The only HTTP calls the web client makes.
 *
 * Each one has a matching route in the backend. The previous version also
 * exposed sources(), upload() and ingest(), which pointed at /sources,
 * /documents/upload and /documents/ingest: none of those endpoints exist, and
 * nothing in the app called them.
 */

import { supabase } from "../auth/lib/supabase";
import type { ChatReply } from "../types/api";

export interface MessageHistory {
  role: "user" | "assistant";
  content: string;
  timestamp?: string;
}

const API_BASE = (import.meta as any).env.VITE_API_BASE_URL ?? "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let authHeaders: Record<string, string> = {};
  const { data } = await supabase.auth.getSession();
  if (data.session?.access_token) {
    authHeaders["Authorization"] = `Bearer ${data.session.access_token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...authHeaders, ...(init?.headers ?? {}) },
  });

  if (response.status === 401 && path !== "/auth/refresh") {
    const refreshed = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      credentials: "include",
    });
    if (refreshed.ok) return request<T>(path, init);
    await supabase.auth.signOut();
    return request<T>(path, {
      ...init,
      headers: { ...init?.headers, Authorization: "" },
    });
  }

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  chat: (
    message: string,
    conversation_id?: string,
    history?: MessageHistory[],
    signal?: AbortSignal,
    file_base64?: string
  ) =>
    request<ChatReply>("/chat", {
      method: "POST",
      body: JSON.stringify({ message, conversation_id, history, file_base64 }),
      signal,
    }),

  submitFeedback: (message_id: string, feedback: "up" | "down") =>
    request<{ success: boolean }>("/feedback", {
      method: "POST",
      body: JSON.stringify({ message_id, feedback }),
    }),
};
