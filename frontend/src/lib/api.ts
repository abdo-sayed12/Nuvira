import type {
  RiskLevel,
  Source,
  ChatReply,
  ChatMessage,
  MessageHistory,
  ConversationSummary,
  ConversationDetail,
} from "../types/api";
import { supabase } from "../auth/lib/supabase";

export type {
  RiskLevel,
  Source,
  ChatReply,
  ChatMessage,
  MessageHistory,
  ConversationSummary,
  ConversationDetail,
} from "../types/api";

const API_BASE = (import.meta as any).env.VITE_API_BASE_URL ?? "/api";

/** An API failure with the machine-readable code the backend sent, when it sent one. */
export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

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
    const body = await response
      .json()
      .catch(() => ({} as { detail?: unknown }));
    const detail = (body as { detail?: unknown }).detail;
    if (detail && typeof detail === "object") {
      const typed = detail as { code?: string; message?: string };
      throw new ApiError(
        typed.message || `Request failed (${response.status})`,
        response.status,
        typed.code
      );
    }
    throw new ApiError(
      typeof detail === "string" ? detail : `Request failed (${response.status})`,
      response.status
    );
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

  sources: () => request<Source[]>("/sources"),

  /* History lives in the database, scoped to the signed-in account. */
  conversations: () => request<ConversationSummary[]>("/conversations"),

  conversation: (id: string) => request<ConversationDetail>(`/conversations/${id}`),

  deleteConversation: (id: string) =>
    request<{ deleted: boolean }>(`/conversations/${id}`, { method: "DELETE" }),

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
};
