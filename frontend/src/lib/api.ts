import type { RiskLevel, Source, ChatReply, ChatMessage, MessageHistory } from "../types/api";
import { supabase } from "../auth/lib/supabase";

export type { RiskLevel, Source, ChatReply, ChatMessage, MessageHistory } from "../types/api";

const API_BASE = (import.meta as any).env.VITE_API_BASE_URL ?? "/api";

async function authHeaders(): Promise<Record<string, string>> {
  try {
    const { data } = await supabase.auth.getSession();
    if (data.session?.access_token) {
      return { Authorization: `Bearer ${data.session.access_token}` };
    }
  } catch {
    // Ignore storage errors; the backend can still authenticate via cookie.
  }
  return {};
}

/**
 * Copy the current Supabase tokens into the backend's HttpOnly cookies so
 * that cookie auth and Bearer auth always reference the same session.
 */
async function syncSessionToBackend(session: {
  access_token: string;
  refresh_token?: string | null;
}): Promise<void> {
  try {
    await fetch(`${API_BASE}/auth/session`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        access_token: session.access_token,
        refresh_token: session.refresh_token ?? null,
      }),
    });
  } catch {
    // Non-fatal: the request below will retry with the Bearer token anyway.
  }
}

async function request<T>(
  path: string,
  init?: RequestInit,
  hasRetried = false
): Promise<T> {
  const headers = new Headers(init?.headers);
  if (!headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  for (const [key, value] of Object.entries(await authHeaders())) {
    headers.set(key, value);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers,
  });

  if (response.status === 401 && path !== "/auth/refresh" && !hasRetried) {
    // 1) Prefer refreshing the Supabase session itself. This keeps a single
    //    source of truth for the refresh token and avoids rotating it twice
    //    (backend + frontend), which previously invalidated the local session
    //    and bounced the user back to the login page.
    const { data: current } = await supabase.auth.getSession();
    if (current.session) {
      const { data: refreshed, error } = await supabase.auth.refreshSession();
      if (!error && refreshed.session) {
        await syncSessionToBackend(refreshed.session);
        return request<T>(path, init, true);
      }
    }

    // 2) Fallback for clients that only have the backend cookie.
    try {
      const cookieRefresh = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        credentials: "include",
      });
      if (cookieRefresh.ok) return request<T>(path, init, true);
    } catch {
      // Fall through to the error below.
    }

    // 3) Deliberately do NOT call supabase.auth.signOut() here. A backend
    //    401/503 must never destroy a still-valid local session; otherwise a
    //    transient server problem kicks the user back to the login screen.
  }

  if (!response.ok) {
    const body = await response.json().catch(() => ({} as { detail?: string }));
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

  conversations: () =>
    request<{
      conversations: {
        id: string;
        title: string;
        conversationId?: string;
        messages: ChatMessage[];
        updatedAt?: string;
      }[];
    }>("/conversations"),

  deleteConversation: (conversationId: string) =>
    request<{ deleted: boolean }>(`/conversations/${encodeURIComponent(conversationId)}`, {
      method: "DELETE",
    }),

  sources: () => request<Source[]>("/sources"),

  async upload(file: File, onProgress: (percentage: number) => void): Promise<{ document_id: string }> {
    const extraHeaders = await authHeaders();
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE}/documents/upload`);
      xhr.withCredentials = true;
      if (extraHeaders.Authorization) {
        xhr.setRequestHeader("Authorization", extraHeaders.Authorization);
      }
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
      };
      xhr.onerror = () => reject(new Error("Network error while uploading"));
      xhr.onload = () => {
        try {
          const body = JSON.parse(xhr.responseText) as { document_id?: string; detail?: string };
          if (xhr.status >= 200 && xhr.status < 300 && body.document_id) {
            resolve({ document_id: body.document_id });
          } else {
            reject(new Error(body.detail || "Upload failed"));
          }
        } catch {
          reject(new Error("Upload failed"));
        }
      };
      const data = new FormData();
      data.append("file", file);
      xhr.send(data);
    });
  },

  ingest: (document_ids: string[]) =>
    request<{ chunks_upserted: number }>("/documents/ingest", {
      method: "POST",
      body: JSON.stringify({ document_ids }),
    }),

  submitFeedback: (message_id: string, feedback: "up" | "down") =>
    request<{ success: boolean }>("/feedback", {
      method: "POST",
      body: JSON.stringify({ message_id, feedback }),
    }),

  async transcribe(audioBlob: Blob, filename = "recording.webm"): Promise<{ text: string }> {
    const data = new FormData();
    data.append("file", audioBlob, filename);

    const doPost = async () => {
      const headers = new Headers(await authHeaders());
      return fetch(`${API_BASE}/transcribe`, {
        method: "POST",
        credentials: "include",
        headers,
        body: data,
      });
    };

    let response = await doPost();
    if (response.status === 401) {
      const { data: current } = await supabase.auth.getSession();
      if (current.session) {
        const { data: refreshed, error } = await supabase.auth.refreshSession();
        if (!error && refreshed.session) {
          await syncSessionToBackend(refreshed.session);
          response = await doPost();
        }
      }
    }

    if (!response.ok) {
      const body = await response.json().catch(() => ({} as { detail?: string }));
      throw new Error(body.detail || `Transcription failed (${response.status})`);
    }
    return response.json() as Promise<{ text: string }>;
  },

  async ttsAudio(text: string, lang?: string, signal?: AbortSignal): Promise<Blob | null> {
    const doPost = async () => {
      const headers = new Headers(await authHeaders());
      headers.set("Content-Type", "application/json");
      return fetch(`${API_BASE}/tts`, {
        method: "POST",
        credentials: "include",
        headers,
        signal,
        body: JSON.stringify({ text, lang }),
      });
    };

    let response = await doPost();
    if (response.status === 401) {
      const { data: current } = await supabase.auth.getSession();
      if (current.session) {
        const { data: refreshed, error } = await supabase.auth.refreshSession();
        if (!error && refreshed.session) {
          await syncSessionToBackend(refreshed.session);
          response = await doPost();
        }
      }
    }

    if (response.status === 204) return null;
    if (!response.ok) throw new Error(`Backend TTS failed (${response.status})`);
    const blob = await response.blob();
    return blob.size ? blob : null;
  },
};
