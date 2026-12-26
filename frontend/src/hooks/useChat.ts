import { useEffect, useRef, useState } from "react";

import { useAuth } from "../auth";
import { ApiError, api } from "../lib/api";
import type { ChatMessage } from "../types/api";
import { translations } from "../utils/chatHelpers";

/* ================================================================
   useChat
   ----------------------------------------------------------------
   Owns all chat state: the active message list, the session
   history sidebar (read from the backend), sending/cancelling
   requests, per-message feedback, copy/share, and the in-place
   message editor.

   This hook knows nothing about the Web Speech API — TTS and
   microphone concerns live in `useSpeech.ts`. The `ChatPage`
   orchestrator wires the two together (e.g. resetting speech when
   a new conversation starts via `onSessionChange`).
   ================================================================ */

export interface ChatSession {
  id: string;
  title: string;
  messages: ChatMessage[];
  conversationId?: string;
  /* False until this conversation's turns have been read from the backend. */
  loaded?: boolean;
}

/* History lives in the database, scoped to the signed-in account, and the
   browser only reads it. Nothing about a conversation is written to device
   storage, so a shared browser (family laptop, a phone passed around) keeps
   nothing behind when the next person signs in. */
const LEGACY_SESSIONS_STORAGE_KEY = "nuvira_chat_sessions";

async function fetchSessions(): Promise<ChatSession[]> {
  try {
    const rows = await api.conversations();
    return rows.map((row) => ({
      id: row.id,
      title: row.title || "Conversation",
      messages: [],
      conversationId: row.id,
      loaded: false,
    }));
  } catch {
    return [];
  }
}

const WELCOME_MESSAGE: ChatMessage = {
  id: "welcome",
  role: "assistant",
  body: "Welcome to Nuvira. Ask a health-information question. I will show the evidence I use.",
  isNewlyGenerated: false,
};

const WELCOME_WITH_PROMPT: ChatMessage = {
  id: "welcome",
  role: "assistant",
  body: "Welcome to Nuvira. I can share general health information grounded in the sources shown below each answer.",
  isNewlyGenerated: false,
};

interface UseChatParams {
  initialPrompt?: string;
  /**
   * Invoked whenever the active session is switched — starting a
   * new conversation, loading a saved one, or deleting the active
   * one (which internally starts a new conversation). Used by the
   * orchestrator to stop any in-progress speech synthesis /
   * recognition, without useChat needing to know Web Speech exists.
   */
  onSessionChange?: () => void;
}

export function useChat({ initialPrompt, onSessionChange }: UseChatParams) {
  const [lang, setLang] = useState(document.documentElement.lang || "en");

  const [feedbacks, setFeedbacks] = useState<Record<string, "up" | "down">>(
    {}
  );

  const { user } = useAuth();
  const userId = user?.id ?? null;
  const [sessions, setSessions] = useState<ChatSession[]>([]);

  const [currentSessionId, setCurrentSessionId] = useState<string>(() =>
    crypto.randomUUID()
  );

  const [messages, setMessages] = useState<ChatMessage[]>(
    initialPrompt ? [{ ...WELCOME_WITH_PROMPT }] : [{ ...WELCOME_MESSAGE }]
  );

  const [draft, setDraft] = useState(initialPrompt ?? "");
  const [conversationId, setConversationId] = useState<string>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [copied, setCopied] = useState<string>();

  // Editing & Context Menu
  const [contextMenuId, setContextMenuId] = useState<string | null>(null);
  const [editingMessageId, setEditingMessageId] = useState<string | null>(
    null
  );
  const [editDraft, setEditDraft] = useState("");

  const abortControllerRef = useRef<AbortController | null>(null);

  /* ==============================================================
     CLOSE CONTEXT MENU
     ============================================================== */

  useEffect(() => {
    const handleClickOutside = () => setContextMenuId(null);

    document.addEventListener("click", handleClickOutside);
    return () => document.removeEventListener("click", handleClickOutside);
  }, []);

  /* ==============================================================
     ACCOUNT SWITCH
     --------------------------------------------------------------
     Signing in as a different person (or signing out) must not leave
     the previous account's questions on screen or in the sidebar.
     ============================================================== */

  useEffect(() => {
    setSessions([]);
    setMessages([{ ...WELCOME_MESSAGE }]);
    setCurrentSessionId(crypto.randomUUID());
    setConversationId(undefined);
    setError(undefined);
    setFeedbacks({});

    try {
      // Remove history the old build left on this device.
      localStorage.removeItem(LEGACY_SESSIONS_STORAGE_KEY);
    } catch {
      /* storage unavailable */
    }

    if (!userId) return;

    let cancelled = false;
    void (async () => {
      const rows = await fetchSessions();
      if (!cancelled) setSessions(rows);
    })();

    return () => {
      cancelled = true;
    };
  }, [userId]);

  /* ==============================================================
     SAVE CHAT SESSIONS
     ============================================================== */

  useEffect(() => {
    if (messages.length > 1) {
      const firstUserMsg =
        messages.find((m) => m.role === "user")?.body || "New Conversation";

      const title =
        firstUserMsg.length > 28
          ? firstUserMsg.substring(0, 28) + "..."
          : firstUserMsg;

      const sessionKey = conversationId || currentSessionId;

      setSessions((prev) => {
        const index = prev.findIndex(
          (s) => s.id === sessionKey || s.id === currentSessionId
        );

        let updated;

        if (index >= 0) {
          updated = [...prev];
          updated[index] = {
            id: sessionKey,
            title,
            messages,
            conversationId,
            loaded: true,
          };
        } else {
          updated = [
            { id: sessionKey, title, messages, conversationId, loaded: true },
            ...prev,
          ];
        }

        return updated;
      });
    }
  }, [messages, currentSessionId, conversationId]);

  /* ==============================================================
     LANGUAGE OBSERVER
     ============================================================== */

  useEffect(() => {
    const observer = new MutationObserver(() =>
      setLang(document.documentElement.lang || "en")
    );

    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["lang"],
    });

    return () => observer.disconnect();
  }, []);

  const t = translations[lang] || translations.en;

  /* ==============================================================
     SEND MESSAGE
     ============================================================== */

  async function send(value = draft, historyOverride?: typeof messages, fileBase64?: string) {
    const question = value.trim();

    if (!question && !fileBase64) return;
    if (loading) return;

    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    abortControllerRef.current = new AbortController();

    const queryText = question || "Attached document";

    setDraft("");
    setError(undefined);
    setLoading(true);

    const currentHistory = historyOverride || messages;

    const newUserMsg = {
      id: crypto.randomUUID(),
      role: "user" as const,
      body: queryText,
      timestamp: new Date().toISOString()
    };

    const nextMessages = [...currentHistory, newUserMsg];
    setMessages(nextMessages);

    // Extract history payload
    const historyPayload = currentHistory
      .filter(m => m.id !== "welcome")
      .map(m => ({
        role: m.role,
        content: m.body,
        timestamp: m.timestamp || new Date().toISOString()
      }));

    try {
      const reply = await api.chat(
        queryText, 
        conversationId, 
        historyPayload, 
        abortControllerRef.current.signal,
        fileBase64
      );

      if (reply.conversation_id) setConversationId(reply.conversation_id);

      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          body: reply.answer,
          reply,
          timestamp: new Date().toISOString(),
          isNewlyGenerated: true
        },
      ]);
    } catch (caught: any) {
      if (caught.name === "AbortError") {
        return; // Ignore aborted requests silently
      }
      if (caught instanceof ApiError && caught.code === "email_not_confirmed") {
        // An unconfirmed address is not a chat error: send the person to the
        // state that explains it and can resend the link.
        try {
          if (user?.email) {
            sessionStorage.setItem("nuvira_pending_verify_email", user.email);
          }
        } catch {
          /* storage unavailable */
        }
        window.history.pushState({}, "", "/verify-email");
        window.dispatchEvent(new PopStateEvent("popstate"));
        return;
      }
      setError(
        caught instanceof Error
          ? caught.message
          : "Error connecting to server."
      );
    } finally {
      if (abortControllerRef.current && !abortControllerRef.current.signal.aborted) {
        setLoading(false);
      }
    }
  }

  /* ==============================================================
     STOP GENERATING
     ============================================================== */

  function stopGenerating() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setLoading(false);
  }

  /* ==============================================================
     NEW CONVERSATION
     ============================================================== */

  function newConversation() {
    if (messages.length <= 1) return; // Prevent creating empty sessions if already empty
    
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setLoading(false);

    onSessionChange?.();

    setCurrentSessionId(crypto.randomUUID());

    setMessages([
      {
        id: crypto.randomUUID(),
        role: "assistant",
        body: "New conversation started. What would you like to learn about?",
        timestamp: new Date().toISOString(),
        isNewlyGenerated: false
      },
    ]);

    setConversationId(undefined);
    setError(undefined);
    setSidebarOpen(false);
  }

  /* ==============================================================
     LOAD SESSION
     ============================================================== */

  async function loadSession(session: ChatSession) {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setLoading(false);

    onSessionChange?.();

    let target = session;

    if (!session.loaded && session.conversationId) {
      try {
        const detail = await api.conversation(session.conversationId);
        target = {
          ...session,
          loaded: true,
          messages: detail.messages.map((message) => ({
            id: message.id,
            role: message.role === "user" ? "user" : "assistant",
            body: message.content,
            timestamp: message.created_at ?? undefined,
          })),
        };
        setSessions((prev) =>
          prev.map((item) => (item.id === session.id ? target : item))
        );
      } catch {
        setError("Could not open that conversation.");
        setSidebarOpen(false);
        return;
      }
    }

    setCurrentSessionId(target.id);
    setMessages(
      target.messages.length
        ? target.messages.map((m) => ({ ...m, isNewlyGenerated: false }))
        : [{ ...WELCOME_MESSAGE }]
    );
    setConversationId(target.conversationId);
    setError(undefined);
    setSidebarOpen(false);
  }

  /* ==============================================================
     DELETE SESSION
     ============================================================== */

  function deleteSession(e: React.MouseEvent, id: string) {
    e.stopPropagation();

    setSessions((prev) => prev.filter((s) => s.id !== id));

    if (conversationId !== id) {
      void api.deleteConversation(id).catch(() => {
        /* the row may already be gone */
      });
    }

    if (id === currentSessionId) {
      newConversation();
    }
  }

  /* ==============================================================
     FORM SUBMIT
     ============================================================== */

  function submit(event: React.FormEvent) {
    event.preventDefault();
    void send();
  }

  /* ==============================================================
     COPY
     ============================================================== */

  async function copy(id: string, text: string) {
    await navigator.clipboard?.writeText(text);

    setCopied(id);
    window.setTimeout(() => setCopied(undefined), 1800);
  }

  /* ==============================================================
     SHARE
     ============================================================== */

  async function handleShare(text: string) {
    if (navigator.share) {
      try {
        await navigator.share({ title: "Nuvira Chat", text });
      } catch (err) {
        console.error("Error sharing", err);
      }
    } else {
      await copy("share", text);
      alert("تم نسخ النص للحافظة");
    }
  }

  /* ==============================================================
     FEEDBACK
     ============================================================== */

  async function handleFeedback(id: string, type: "up" | "down") {
    setFeedbacks((prev) => ({ ...prev, [id]: type }));

    try {
      if ((api as any).submitFeedback) {
        await (api as any).submitFeedback(id, type);
      }
    } catch (err) {}
  }

  return {
    // language / translations
    lang,
    t,

    // messages & sending
    messages,
    setMessages,
    draft,
    setDraft,
    conversationId,
    loading,
    setLoading,
    error,
    setError,
    send,
    submit,
    stopGenerating,
    abortControllerRef,

    // sessions
    sessions,
    currentSessionId,
    sidebarOpen,
    setSidebarOpen,
    newConversation,
    loadSession,
    deleteSession,

    // per-message UI state
    copied,
    copy,
    handleShare,
    feedbacks,
    handleFeedback,
    contextMenuId,
    setContextMenuId,
    editingMessageId,
    setEditingMessageId,
    editDraft,
    setEditDraft,
  };
}
