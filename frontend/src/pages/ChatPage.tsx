import { useEffect, useRef, useState } from "react";
import { ArrowDown, PanelLeftClose, PanelLeftOpen, ShieldCheck, Sparkles } from "lucide-react";

import { ChatInputArea } from "../components/chat/ChatInputArea";
import { ChatSidebar } from "../components/chat/ChatSidebar";
import { MessageBubble } from "../components/chat/MessageBubble";
import { useChat } from "../hooks/useChat";
import { useSpeech } from "../hooks/useSpeech";

/* ================================================================
   ChatPage
   ----------------------------------------------------------------
   Orchestrator only. All state and business logic live in
   `useChat` (messages, sessions, sending) and `useSpeech` (Web
   Speech API, TTS, mic handling). All markup lives in ChatSidebar,
   MessageBubble, and ChatInputArea. This file just wires them
   together and lays out the page shell.
   ================================================================ */

interface ChatPageProps {
  initialPrompt?: string;
  onPromptConsumed?: () => void;
  onRequireTerms?: () => void;
}

const pageCopy: Record<string, Record<string, string>> = {
  ar: {
    evidenceBadge: "مبني على الأدلة",
    emptyLead:
      "اسأل عن أي موضوع صحي بأي لغة. كل إجابة تعرض الروابط المتوفرة عندما تتطابق مع أدلة منشورة، وتُنبّهك للطوارئ قبل أي شيء آخر.",
    emptyNote: "معلومات صحية عامة فقط — ليست تشخيصاً ولا علاجاً ولا بديلاً عن الطبيب.",
    loading: "Nuvira يراجع المصادر…",
    scrollLatest: "الانتقال إلى أحدث رسالة",
    toggle: "إظهار المحادثات",
  },
  en: {
    evidenceBadge: "Evidence-grounded",
    emptyLead:
      "Ask a general health question in any language. Answers cite retrieved published sources when available, and potential emergencies are flagged first.",
    emptyNote: "General health information only — not a diagnosis or treatment, and not a substitute for a doctor.",
    loading: "Nuvira is reviewing published sources…",
    scrollLatest: "Scroll to latest message",
    toggle: "Toggle conversations",
  },
};

export function ChatPage({ initialPrompt, onPromptConsumed, onRequireTerms }: ChatPageProps) {
  /*
   * useChat needs to be able to stop in-progress speech whenever a
   * session switches — but it must not know the Web Speech API
   * exists. A ref bridges the two hooks. This covers every call site
   * inside useChat, not just the ones wired up in this component.
   */
  const resetSpeechRef = useRef<() => void>(() => {});

  const chat = useChat({
    initialPrompt,
    onSessionChange: () => resetSpeechRef.current(),
    onRequireTerms,
  });

  const speech = useSpeech({
    lang: chat.lang,
    draft: chat.draft,
    setDraft: chat.setDraft,
    setError: chat.setError,
    onSubmit: () => void chat.send(),
  });

  resetSpeechRef.current = speech.resetSpeech;

  const {
    messages,
    loading,
    error,
    sidebarOpen,
    setSidebarOpen,
    send,
    t,
    lang,
  } = chat;

  const copy = pageCopy[lang] || pageCopy.en;

  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const [showScrollDown, setShowScrollDown] = useState(false);

  /* Clear the one-shot prompt handed over from the home page so it does
     not linger when the user navigates away and back. */
  useEffect(() => {
    if (initialPrompt) onPromptConsumed?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const scrollToBottom = (behavior: ScrollBehavior = "smooth") => {
    const element = messagesContainerRef.current;
    if (element) element.scrollTo({ top: element.scrollHeight, behavior });
  };

  useEffect(() => {
    const element = messagesContainerRef.current;
    if (!element) return;
    const distanceFromBottom = element.scrollHeight - element.scrollTop - element.clientHeight;
    if (messages.length > 1 && distanceFromBottom < 320) {
      scrollToBottom();
    }
  }, [messages.length, loading]);

  useEffect(() => {
    const element = messagesContainerRef.current;
    if (!element) return;
    const onScroll = () => {
      const distance = element.scrollHeight - element.scrollTop - element.clientHeight;
      setShowScrollDown(distance > 260);
    };
    onScroll();
    element.addEventListener("scroll", onScroll, { passive: true });
    return () => element.removeEventListener("scroll", onScroll);
  }, []);

  const visibleMessages = messages.filter((message) => message.id !== "welcome");
  const isEmpty = visibleMessages.length === 0;

  return (
    <main
      className="relative w-full overflow-hidden"
      style={{ height: "calc(100dvh - 4rem)", maxHeight: "calc(100dvh - 4rem)" }}
    >
      <div className="flex h-full">
        <ChatSidebar chat={chat} />

        <section
          className="relative flex min-w-0 flex-1 flex-col overflow-hidden"
          style={{
            background:
              "linear-gradient(180deg, rgba(6, 14, 26, 0.55) 0%, rgba(5, 11, 21, 0.72) 100%)",
            backdropFilter: "blur(22px)",
            WebkitBackdropFilter: "blur(22px)",
          }}
        >
          {/* faint top glow */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 top-0 h-40 bg-[radial-gradient(60%_100%_at_50%_0%,rgba(20,184,166,0.12),transparent_70%)]"
          />

          {/* Sidebar toggle button (works on both desktop & mobile) */}
          <button
            type="button"
            onClick={() => setSidebarOpen(!sidebarOpen)}
            title={copy.toggle}
            aria-label={copy.toggle}
            className="absolute start-3 top-3 z-30 flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 bg-slate-900/80 text-teal-300 shadow-lg backdrop-blur-md transition hover:border-teal-400/40 hover:bg-slate-800/90 hover:text-white sm:start-4 sm:top-4"
          >
            {sidebarOpen ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}
          </button>

          {/* MESSAGES */}
          <div
            id="messages-container"
            ref={messagesContainerRef}
            className="custom-scrollbar relative flex-1 overflow-y-auto px-4 py-5 sm:px-8 sm:py-7"
            style={{ overscrollBehavior: "contain", scrollBehavior: "smooth" }}
          >
            {isEmpty ? (
              <div className="mx-auto flex h-full w-full max-w-2xl flex-col items-center justify-center py-8 text-center">
                <div className="relative mb-6">
                  <div className="absolute inset-0 -z-10 animate-pulse rounded-full bg-teal-400/20 blur-2xl" />
                  <div className="flex h-16 w-16 items-center justify-center rounded-3xl border border-teal-300/20 bg-gradient-to-br from-teal-500/20 to-cyan-500/10 text-teal-300 shadow-[0_0_40px_-10px_rgba(45,212,191,0.5)]">
                    <Sparkles size={28} />
                  </div>
                </div>
                <h2 className="text-2xl font-black tracking-tight text-white sm:text-3xl">
                  {t.welcomeTitle}
                </h2>
                <p className="mt-3 max-w-md text-sm leading-6 text-slate-400">
                  {copy.emptyLead}
                </p>

                <div className="mt-8 grid w-full gap-2.5 sm:grid-cols-3">
                  {t.prompts.map((prompt: string) => (
                    <button
                      key={prompt}
                      onClick={() => void send(prompt)}
                      className="group rounded-2xl border border-white/10 bg-white/[0.035] p-4 text-start text-xs font-semibold leading-5 text-slate-300 transition hover:-translate-y-0.5 hover:border-teal-300/30 hover:bg-teal-400/[0.07] hover:text-white"
                    >
                      <Sparkles size={14} className="mb-2 text-teal-400 transition group-hover:scale-110" />
                      {prompt}
                    </button>
                  ))}
                </div>

                <p className="mt-6 flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                  <ShieldCheck size={12} className="text-teal-500" />
                  {copy.emptyNote}
                </p>
              </div>
            ) : (
              <div className="mx-auto w-full max-w-4xl space-y-6">
                {visibleMessages.map((message, index) => (
                  <MessageBubble
                    key={message.id}
                    message={message}
                    index={index}
                    messages={visibleMessages}
                    chat={chat}
                    speech={speech}
                  />
                ))}

                {/* LOADING */}
                {loading && (
                  <div className="w-[98%] max-w-3xl animate-zipper overflow-hidden rounded-3xl rounded-bl-sm border border-emerald-500/25 bg-gradient-to-r from-[#0a101c]/90 to-[#0a101c]/55 px-6 py-5 shadow-[0_0_25px_rgba(16,185,129,0.12)] backdrop-blur-xl rtl:rounded-bl-3xl rtl:rounded-br-sm">
                    <div className="flex items-center gap-3">
                      <div className="relative flex h-8 w-8 items-center justify-center">
                        <div className="absolute inset-0 animate-spin rounded-full border-2 border-emerald-400/25 border-t-emerald-400" />
                        <div
                          className="absolute inset-1 animate-spin rounded-full border-2 border-cyan-400/25 border-b-cyan-400"
                          style={{ animationDirection: "reverse", animationDuration: "1.6s" }}
                        />
                      </div>
                      <span className="animate-pulse text-sm font-semibold text-teal-300">
                        {copy.loading}
                      </span>
                    </div>
                    <div className="mt-3 flex h-3 items-center gap-1 ps-11 rtl:pe-11">
                      <div className="h-full w-1 animate-bounce rounded-full bg-emerald-400 [animation-delay:0ms]" />
                      <div className="h-3/4 w-1 animate-bounce rounded-full bg-cyan-400 [animation-delay:100ms]" />
                      <div className="h-full w-1 animate-bounce rounded-full bg-violet-400 [animation-delay:200ms]" />
                      <div className="h-1/2 w-1 animate-bounce rounded-full bg-emerald-400 [animation-delay:300ms]" />
                      <div className="h-5/6 w-1 animate-bounce rounded-full bg-cyan-400 [animation-delay:400ms]" />
                    </div>
                  </div>
                )}

                {/* ERROR */}
                {error && (
                  <div className="animate-cube-in rounded-2xl border border-red-500/25 bg-red-500/10 p-4 text-sm text-red-200">
                    {error}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Scroll to latest */}
          {showScrollDown && (
            <button
              onClick={() => scrollToBottom()}
              className="absolute bottom-36 end-4 z-30 flex h-9 w-9 items-center justify-center rounded-full border border-white/10 bg-slate-800/90 text-slate-200 shadow-lg backdrop-blur transition hover:bg-slate-700 sm:end-8"
              aria-label={copy.scrollLatest}
            >
              <ArrowDown size={16} />
            </button>
          )}

          <ChatInputArea chat={chat} speech={speech} />
        </section>
      </div>
    </main>
  );
}
