import {
  Check,
  Clipboard,
  ExternalLink,
  MoreHorizontal,
  Pencil,
  RotateCcw,
  Share2,
  Square,
  ThumbsDown,
  ThumbsUp,
  Volume2,
} from "lucide-react";

import { EmergencyCard } from "../EmergencyCard";
import type { useChat } from "../../hooks/useChat";
import type { useSpeech } from "../../hooks/useSpeech";
import type { ChatMessage } from "../../types/api";
import { isArabic } from "../../utils/chatHelpers";

import { useState, useEffect } from "react";

/* ================================================================
   MARKDOWN-LITE RENDERING
   ----------------------------------------------------------------
   Renders the lightweight markdown subset used by Nuvira answers:
   emoji-prefixed section headers, **bold**, "- " / "* " bullets,
   "1. " numbered lists, and blank-line spacing. This never uses
   dangerouslySetInnerHTML — every fragment is built from React
   elements, so there is no HTML-injection surface even though the
   text originates from the assistant.
   ================================================================ */

const stripPlainTextReferences = (text: string): string => {
  if (!text) return "";
  return text
    .split(/\n+\s*(?:📚\s*)?(?:المراجع الطبية الداعمة|المراجع|Supporting References|References)\s*:?\s*\n/i)[0]
    .trim();
};

const renderFormattedMessage = (text: string) => {
  const cleanText = stripPlainTextReferences(text);
  if (!cleanText) return null;

  const lines = cleanText.split("\n");

  const parseBold = (str: string) => {
    /* Answers sometimes arrive with single-asterisk emphasis or a stray
       asterisk. Render **bold** and *italic* properly and drop what is left
       over so the user never sees markdown punctuation. */
    const nodes: React.ReactNode[] = [];
    const pattern = /(\*\*[^*]+\*\*|\*[^*]+\*)/g;
    let cursor = 0;
    let match: RegExpExecArray | null;

    while ((match = pattern.exec(str)) !== null) {
      if (match.index > cursor) {
        nodes.push(str.slice(cursor, match.index).replace(/\*/g, ""));
      }
      const token = match[0];
      if (token.startsWith("**")) {
        nodes.push(
          <strong key={`b${match.index}`} className="font-bold text-teal-900 dark:text-teal-200">
            {token.slice(2, -2)}
          </strong>
        );
      } else {
        nodes.push(
          <em key={`i${match.index}`} className="italic">
            {token.slice(1, -1)}
          </em>
        );
      }
      cursor = match.index + token.length;
    }

    if (cursor < str.length) {
      nodes.push(str.slice(cursor).replace(/\*/g, ""));
    }

    return nodes.length ? nodes : [str.replace(/\*/g, "")];
  };

  return lines.map((line, idx) => {
    const trimmed = line.trim();

    const isHeader = /^[🩺💡🚩📋👨‍⚕️📚]/.test(trimmed);

    if (isHeader) {
      return (
        <div
          key={idx}
          className="font-extrabold text-lg mt-6 mb-3 text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 via-cyan-400 to-violet-500 flex items-center gap-2 border-b border-white/10 pb-2 drop-shadow-md animate-fade-in-up"
        >
          {parseBold(line)}
        </div>
      );
    }

    if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
      return (
        <div
          key={idx}
          className="flex items-start gap-2 my-1.5 rtl:space-x-reverse pl-2 rtl:pr-2"
        >
          <span className="text-teal-500 font-bold mt-0.5">•</span>
          <span className="flex-1">{parseBold(trimmed.substring(2))}</span>
        </div>
      );
    }

    if (/^\d+\.\s/.test(trimmed)) {
      const numMatch = trimmed.match(/^(\d+)\.\s(.*)/);

      if (numMatch) {
        return (
          <div
            key={idx}
            className="flex items-start gap-2 my-1.5 rtl:space-x-reverse pl-2 rtl:pr-2"
          >
            <span className="font-bold text-teal-600 dark:text-teal-400 min-w-[20px]">
              {numMatch[1]}.
            </span>
            <span className="flex-1">{parseBold(numMatch[2])}</span>
          </div>
        );
      }
    }

    if (!trimmed) {
      return <div key={idx} className="h-1.5" />;
    }

    return (
      <p key={idx} className="my-1 leading-relaxed animate-fade-in-up">
        {parseBold(line)}
      </p>
    );
  });
};

/* ================================================================
   Streaming / Typewriter Component
   ================================================================ */

// Global set so switching chats doesn't replay animations for seen messages
const animatedMessages = new Set<string>();

function StreamingMessageBody({
  messageId,
  fullText,
  isUser,
  isNewlyGenerated,
}: {
  messageId: string;
  fullText: string;
  isUser: boolean;
  isNewlyGenerated?: boolean;
}) {
  const shouldAnimate = !isUser && isNewlyGenerated && !animatedMessages.has(messageId);
  const [displayedText, setDisplayedText] = useState(shouldAnimate ? "" : fullText);
  const [isFinished, setIsFinished] = useState(!shouldAnimate);

  useEffect(() => {
    if (!shouldAnimate) return;

    let currentIndex = 0;
    // Split by words but preserve all spacing
    const words = fullText.match(/(\S+|\s+)/g) || [];

    const timer = setInterval(() => {
      currentIndex += 3; // words per tick (speeding up slightly)
      if (currentIndex >= words.length) {
        setDisplayedText(fullText);
        setIsFinished(true);
        animatedMessages.add(messageId);
        clearInterval(timer);
      } else {
        setDisplayedText(words.slice(0, currentIndex).join(""));
        // Smooth scroll if near bottom
        const scroller = document.getElementById('messages-container');
        if (scroller) {
          const isNearBottom = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 250;
          if (isNearBottom) {
            scroller.scrollTop = scroller.scrollHeight;
          }
        }
      }
    }, 20);

    return () => {
      clearInterval(timer);
      setDisplayedText(fullText);
      animatedMessages.add(messageId);
    };
  }, [fullText, messageId, shouldAnimate]);

  return (
    <div className="relative">
      <div className="space-y-1">{renderFormattedMessage(displayedText)}</div>
      {!isFinished && (
        <div className="mt-4 flex justify-end">
          <button
            onClick={() => {
              setDisplayedText(fullText);
              setIsFinished(true);
              animatedMessages.add(messageId);
            }}
            className="flex items-center gap-2 px-3 py-1.5 bg-white/5 hover:bg-white/10 rounded-full text-xs font-medium text-slate-300 transition-colors border border-white/10 shadow-sm"
          >
            إظهار كامل النص
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polygon points="13 19 22 12 13 5 13 19"></polygon><polygon points="2 19 11 12 2 5 2 19"></polygon></svg>
          </button>
        </div>
      )}
    </div>
  );
}

/* ================================================================
   MessageBubble
   ================================================================ */

interface MessageBubbleProps {
  message: ChatMessage;
  index: number;
  messages: ChatMessage[];
  chat: ReturnType<typeof useChat>;
  speech: ReturnType<typeof useSpeech>;
}

export function MessageBubble({
  message,
  index,
  messages,
  chat,
  speech,
}: MessageBubbleProps) {
  const {
    editingMessageId,
    setEditingMessageId,
    editDraft,
    setEditDraft,
    contextMenuId,
    setContextMenuId,
    copied,
    copy,
    handleShare,
    feedbacks,
    handleFeedback,
    send,
  } = chat;

  const { speakingId, toggleSpeech } = speech;
  const messageIsArabic = isArabic(message.body);

  return (
    <div
      className={`group animate-zipper flex flex-col ${message.role === "user"
          ? "ml-auto rtl:mr-auto rtl:ml-0 items-end max-w-2xl"
          : "w-full max-w-none items-start"
        }`}
    >
      <div
        dir={messageIsArabic ? "rtl" : "ltr"}
        style={{ overflowWrap: "anywhere" }}
        className={
          message.role === "user"
            ? `relative rounded-3xl rounded-br-sm rtl:rounded-br-3xl rtl:rounded-bl-sm bg-gradient-to-br from-teal-600 to-emerald-600 px-6 py-4 text-sm leading-relaxed text-white font-medium shadow-md shadow-teal-900/10 space-y-2 ${messageIsArabic ? "text-right" : "text-left"}`
            : `w-[98%] rounded-3xl rounded-bl-sm rtl:rounded-bl-3xl rtl:rounded-br-sm border border-emerald-500/20 bg-gradient-to-br from-[#0a101c]/80 via-[#0a101c]/60 to-[#0a101c]/80 backdrop-blur-2xl shadow-[0_0_30px_rgba(16,185,129,0.08)] px-7 py-6 text-sm leading-relaxed text-slate-100 relative overflow-hidden before:absolute before:inset-0 before:-z-10 before:bg-gradient-to-r before:from-emerald-500/5 before:via-cyan-500/5 before:to-violet-500/5 before:animate-pulse ${messageIsArabic ? "text-right" : "text-left"}`
        }
      >
        {message.reply && message.reply.risk_level === "urgent" && (
          <div className="mb-4">
            <EmergencyCard arabic={messageIsArabic} />
          </div>
        )}

        {/* EDIT */}

        {editingMessageId === message.id ? (
          <div className="w-full min-w-[250px] flex flex-col gap-3 font-sans">
            <textarea
              value={editDraft}
              onChange={(e) => setEditDraft(e.target.value)}
              className="w-full bg-white/20 dark:bg-black/20 text-white rounded-xl p-3 outline-none text-sm resize-none placeholder-white/50 border border-white/20"
              rows={3}
              autoFocus
            />

            <div className="flex justify-end gap-2">
              <button
                onClick={() => setEditingMessageId(null)}
                className="px-4 py-1.5 bg-black/10 hover:bg-black/20 rounded-lg text-xs font-bold transition"
              >
                إلغاء
              </button>

              <button
                onClick={() => {
                  setEditingMessageId(null);

                  const historyCut = messages.slice(0, index);
                  void send(editDraft, historyCut);
                }}
                className="px-4 py-1.5 bg-teal-800 hover:bg-teal-900 shadow-sm rounded-lg text-xs font-bold transition"
              >
                إرسال التعديل
              </button>
            </div>
          </div>
        ) : (
          <div className="font-sans space-y-1.5">
            {message.role === "assistant" ? (
              <StreamingMessageBody
                messageId={message.id}
                fullText={message.body}
                isUser={false}
                isNewlyGenerated={message.isNewlyGenerated}
              />
            ) : (
              <div className="whitespace-pre-wrap">{message.body}</div>
            )}
          </div>
        )}

        {/* SOURCES */}

        {message.role === "assistant" && index > 0 && message.reply && message.reply.risk_level !== "urgent" && message.reply.response_type !== "greeting" && message.reply.response_type !== "off_topic" && (() => {
          const validSources = (message.reply.sources || []).filter(
            (s) => typeof s.url === "string" && s.url.startsWith("https://")
          );
          if (validSources.length === 0) {
            return (
              <div className="mt-5 pt-4 border-t border-slate-100/15 dark:border-slate-800 text-xs text-slate-400">
                {messageIsArabic
                  ? "لم نجد مصدرًا موثوقًا لهذا السؤال"
                  : "No verified source was found for this question"}
              </div>
            );
          }

          return (
            <div className="mt-5 pt-4 border-t border-slate-100/15 dark:border-slate-800 space-y-2.5">
              <span className="block text-[11px] font-extrabold text-teal-400 uppercase tracking-wider">
                {messageIsArabic ? "المصادر" : "Sources"}
              </span>

              <div className="flex flex-col gap-2">
                {validSources.map((s, idx) => {
                  let domain = s.url;
                  try {
                    domain = new URL(s.url).hostname;
                  } catch {
                    domain = s.url;
                  }
                  return (
                    <a
                      key={`${s.url}-${idx}`}
                      href={s.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="group/src flex items-start gap-2.5 rounded-2xl bg-slate-900/70 border border-teal-500/20 px-3.5 py-2.5 text-xs text-slate-200 hover:bg-teal-950/60 hover:border-teal-400/50 transition"
                      title={s.url}
                    >
                      <span className="mt-0.5 w-5 h-5 shrink-0 rounded-full bg-teal-500/20 text-teal-300 flex items-center justify-center text-[10px] font-bold">
                        {idx + 1}
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="font-semibold text-teal-200 group-hover/src:text-white line-clamp-1">
                          {s.title}
                        </div>
                        <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] text-slate-400" dir="ltr">
                          <span className="font-medium text-slate-300">{s.publisher}</span>
                          <span>·</span>
                          <span className="truncate text-teal-400/90">{s.url}</span>
                          <span className="text-slate-500">({domain})</span>
                        </div>
                      </div>
                      <ExternalLink size={14} className="mt-1 shrink-0 text-teal-400 opacity-75 group-hover/src:opacity-100" />
                    </a>
                  );
                })}
              </div>
            </div>
          );
        })()}
      </div>

      {message.role === "user" && !editingMessageId && (
        <div className="mt-1 flex self-end rtl:self-start px-2">
          <div className="relative">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setContextMenuId(
                  contextMenuId === message.id ? null : message.id
                );
              }}
              className="p-1.5 text-slate-400 hover:text-teal-600 bg-white/50 dark:bg-slate-800/50 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-full transition-all opacity-70 hover:opacity-100 shadow-sm cursor-pointer"
              title="خيارات الرسالة"
            >
              <MoreHorizontal size={18} />
            </button>

            {contextMenuId === message.id && (
              <div
                onClick={(e) => e.stopPropagation()}
                className="absolute top-full mt-2 bg-white/90 dark:bg-slate-800/90 backdrop-blur-xl shadow-2xl rounded-xl border border-slate-200/50 dark:border-slate-600/50 flex flex-col overflow-hidden z-[100] text-slate-800 dark:text-slate-200 text-sm min-w-[160px] animate-cube-in rtl:right-0 ltr:right-0 right-0"
              >
                <button
                  onClick={() => {
                    void copy(message.id, message.body);
                    setTimeout(() => setContextMenuId(null), 1000);
                  }}
                  className="px-4 py-3 hover:bg-slate-100 dark:hover:bg-slate-700 flex items-center justify-between gap-3 font-semibold transition"
                >
                  نسخ السؤال
                  {copied === message.id ? (
                    <Check size={15} className="text-emerald-600" />
                  ) : (
                    <Clipboard size={15} className="text-teal-600 dark:text-teal-400" />
                  )}
                </button>

                <div className="h-px bg-slate-200/60 dark:bg-slate-700/60" />

                <button
                  onClick={() => {
                    setContextMenuId(null);
                    setEditingMessageId(message.id);
                    setEditDraft(message.body);
                  }}
                  className="px-4 py-3 hover:bg-slate-100 dark:hover:bg-slate-700 flex items-center justify-between gap-3 font-semibold transition"
                >
                  تعديل السؤال
                  <Pencil size={15} className="text-teal-600 dark:text-teal-400" />
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ASSISTANT TOOLBAR */}

      {message.role === "assistant" && index > 0 && (
        <div className="mt-2.5 flex items-center gap-1.5 rtl:flex-row-reverse bg-white dark:bg-slate-900 border border-slate-200/60 dark:border-slate-800/80 rounded-2xl px-2 py-1 shadow-2xs opacity-60 hover:opacity-100 transition-opacity">
          {/* COPY */}

          <button
            onClick={() => void copy(message.id, message.body)}
            className="rounded-xl p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-teal-600 dark:hover:text-teal-400 transition"
            title={messageIsArabic ? "نسخ" : "Copy"}
          >
            {copied === message.id ? (
              <Check size={15} className="text-emerald-600" />
            ) : (
              <Clipboard size={15} />
            )}
          </button>

          {/* SPEECH */}

          <button
            onClick={() => void toggleSpeech(message.id, message.body)}
            className={`rounded-xl p-1.5 transition ${speakingId === message.id
                ? "text-red-500 bg-red-50 dark:bg-red-900/20"
                : "text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-teal-600 dark:hover:text-teal-400"
              }`}
            title={speakingId === message.id ? (messageIsArabic ? "إيقاف القراءة" : "Stop reading") : (messageIsArabic ? "قراءة بصوت عالٍ" : "Read aloud")}
          >
            {speakingId === message.id ? (
              <Square size={15} fill="currentColor" />
            ) : (
              <Volume2 size={15} />
            )}
          </button>

          {/* RETRY */}

          <button
            onClick={() => {
              const previous = messages[index - 1];

              if (previous?.role === "user") {
                void send(previous.body, messages.slice(0, index - 1));
              }
            }}
            className="rounded-xl p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-teal-600 dark:hover:text-teal-400 transition"
            title={messageIsArabic ? "إعادة المحاولة" : "Retry"}
          >
            <RotateCcw size={15} />
          </button>

          <div className="w-[1px] h-4 bg-slate-200 dark:bg-slate-800 mx-0.5" />

          {/* LIKE */}

          <button
            onClick={() => void handleFeedback(message.id, "up")}
            className={`rounded-xl p-1.5 transition ${feedbacks[message.id] === "up"
                ? "text-teal-600 bg-teal-50 dark:bg-teal-900/30"
                : "text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-teal-600 dark:hover:text-teal-400"
              }`}
            title={messageIsArabic ? "مفيد" : "Helpful"}
          >
            <ThumbsUp
              size={15}
              className={feedbacks[message.id] === "up" ? "fill-teal-600 dark:fill-teal-500" : ""}
            />
          </button>

          {/* DISLIKE */}

          <button
            onClick={() => void handleFeedback(message.id, "down")}
            className={`rounded-xl p-1.5 transition ${feedbacks[message.id] === "down"
                ? "text-red-600 bg-red-50 dark:bg-red-900/30"
                : "text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-red-600 dark:hover:text-red-400"
              }`}
            title={messageIsArabic ? "غير مفيد" : "Not helpful"}
          >
            <ThumbsDown
              size={15}
              className={feedbacks[message.id] === "down" ? "fill-red-600 dark:fill-red-500" : ""}
            />
          </button>
        </div>
      )}
    </div>
  );
}
