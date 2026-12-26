import { MessageCirclePlus, Pin, Search, Trash2, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import type { useChat } from "../../hooks/useChat";

/* ================================================================
   ChatSidebar
   ----------------------------------------------------------------
   Pure presentation: "New conversation", search, and the saved
   sessions grouped into pinned and recent. All state and
   persistence live in `useChat`; the pin preference is a small
   local UI concern kept here.
   ================================================================ */

interface ChatSidebarProps {
  chat: ReturnType<typeof useChat>;
}

const sideCopy: Record<string, Record<string, string>> = {
  ar: {
    conversations: "المحادثات",
    search: "ابحث في المحادثات…",
    pinned: "مثبّتة",
    recent: "الأحدث",
    empty: "لا توجد محادثات بعد. ابدأ بسؤال.",
    noResults: "لا توجد نتائج مطابقة.",
    newChat: "محادثة جديدة",
    close: "إغلاق",
    pin: "تثبيت المحادثة",
    unpin: "إلغاء التثبيت",
    delete: "حذف المحادثة",
    secured: "الجلسة آمنة · محفوظة على هذا الجهاز",
  },
  en: {
    conversations: "Conversations",
    search: "Search conversations…",
    pinned: "Pinned",
    recent: "Recent",
    empty: "No conversations yet. Ask your first question.",
    noResults: "No matching conversations.",
    newChat: "New conversation",
    close: "Close",
    pin: "Pin conversation",
    unpin: "Unpin conversation",
    delete: "Delete conversation",
    secured: "Session secured · stored on this device",
  },
};

export function ChatSidebar({ chat }: ChatSidebarProps) {
  const {
    sessions,
    currentSessionId,
    sidebarOpen,
    setSidebarOpen,
    newConversation,
    loadSession,
    deleteSession,
    t,
    lang,
  } = chat;

  const [pinnedIds, setPinnedIds] = useState<string[]>(() => {
    try {
      return JSON.parse(localStorage.getItem("nuvira_pinned_conversations") || "[]");
    } catch {
      return [];
    }
  });
  const [query, setQuery] = useState("");

  useEffect(() => {
    localStorage.setItem("nuvira_pinned_conversations", JSON.stringify(pinnedIds));
  }, [pinnedIds]);

  const copy = sideCopy[lang] || sideCopy.en;

  const togglePin = (event: React.MouseEvent, id: string) => {
    event.stopPropagation();
    setPinnedIds((previous) =>
      previous.includes(id) ? previous.filter((item) => item !== id) : [...previous, id]
    );
  };

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return sessions;
    return sessions.filter((session) => session.title.toLowerCase().includes(needle));
  }, [sessions, query]);

  const pinned = filtered.filter((session) => pinnedIds.includes(session.id));
  const recent = filtered.filter((session) => !pinnedIds.includes(session.id));

  const renderSession = (item: (typeof sessions)[number]) => {
    const isPinned = pinnedIds.includes(item.id);
    const isActive = currentSessionId === item.id;

    return (
      <motion.div
        key={item.id}
        layout="position"
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, height: 0 }}
        transition={{ duration: 0.18 }}
        className="group relative flex items-center"
      >
        <button
          onClick={() => loadSession(item)}
          aria-current={isActive ? "true" : undefined}
          className={`relative w-full overflow-hidden rounded-2xl border px-4 py-3 pe-20 text-start text-[13px] font-semibold transition-all duration-200 ${
            isActive
              ? "border-teal-300/30 bg-gradient-to-r from-teal-500/20 to-cyan-500/5 text-white shadow-[inset_2px_0_0_rgba(45,212,191,0.9)] rtl:shadow-[inset_-2px_0_0_rgba(45,212,191,0.9)]"
              : "border-transparent text-slate-300 hover:border-white/10 hover:bg-white/[0.05] hover:text-white"
          } ${isPinned && !isActive ? "border-emerald-400/15 bg-emerald-400/[0.04]" : ""}`}
        >
          <span className="block truncate">{item.title}</span>
          {isActive && (
            <span className="mt-1 block text-[10px] font-bold uppercase tracking-wider text-teal-300/80">
              {t.thisSession}
            </span>
          )}
        </button>

        <div className="absolute end-2 flex items-center gap-0.5 opacity-70 transition-opacity group-hover:opacity-100">
          <button
            onClick={(event) => togglePin(event, item.id)}
            className={`rounded-lg p-1.5 transition-colors ${
              isPinned
                ? "text-emerald-400 hover:bg-emerald-400/10 hover:text-emerald-300"
                : "text-slate-500 hover:bg-white/5 hover:text-cyan-300"
            }`}
            title={isPinned ? copy.unpin : copy.pin}
            aria-label={isPinned ? copy.unpin : copy.pin}
          >
            <Pin size={13} className={isPinned ? "fill-emerald-400" : ""} />
          </button>
          <button
            onClick={(event) => deleteSession(event, item.id)}
            className="rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-red-400/10 hover:text-red-400"
            title={copy.delete}
            aria-label={copy.delete}
          >
            <Trash2 size={13} />
          </button>
        </div>
      </motion.div>
    );
  };

  return (
    <>
      {/* Mobile scrim */}
      <AnimatePresence>
        {sidebarOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18 }}
            onClick={() => setSidebarOpen(false)}
            className="fixed inset-0 z-20 bg-slate-950/60 backdrop-blur-sm lg:hidden"
            aria-hidden="true"
          />
        )}
      </AnimatePresence>

      <aside
        className={`${
          sidebarOpen ? "absolute inset-y-0 start-0 z-30 flex animate-zipper shadow-2xl shadow-black/50" : "hidden"
        } h-full w-[86vw] max-w-[320px] shrink-0 flex-col border-e border-white/[0.06] p-4 lg:static lg:z-auto lg:flex lg:w-[300px] lg:max-w-none lg:shadow-none`}
        style={{
          background: "linear-gradient(180deg, rgba(8, 15, 28, 0.75) 0%, rgba(6, 12, 22, 0.9) 100%)",
          backdropFilter: "blur(22px)",
          WebkitBackdropFilter: "blur(22px)",
          overflow: "hidden",
        }}
        aria-label={copy.conversations}
      >
        <div className="mb-3 flex items-center justify-between px-1">
          <p className="text-[11px] font-black uppercase tracking-[0.16em] text-slate-500">
            {copy.conversations}
            {sessions.length > 0 && (
              <span className="ms-2 rounded-full bg-white/5 px-2 py-0.5 text-[10px] font-bold text-slate-400">
                {sessions.length}
              </span>
            )}
          </p>
          <button
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-1 text-slate-500 transition hover:bg-white/5 hover:text-white lg:hidden"
            aria-label={copy.close}
          >
            <X size={16} />
          </button>
        </div>

        <button
          onClick={newConversation}
          className="button-primary flex w-full shrink-0 items-center justify-center gap-2 rounded-2xl py-3.5 shadow-md"
        >
          <MessageCirclePlus size={17} />
          {t.newChat}
        </button>

        <label className="relative mt-3 block shrink-0">
          <Search size={14} className="pointer-events-none absolute start-3.5 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={copy.search}
            className="w-full rounded-xl border border-white/[0.07] bg-white/[0.035] py-2.5 pe-3 ps-9 text-xs font-medium text-slate-200 outline-none transition placeholder:text-slate-500 focus:border-cyan-300/30 focus:bg-white/[0.06]"
            aria-label={copy.search}
          />
        </label>

        <div
          className="mt-4 flex-1 overflow-y-auto custom-scrollbar"
          style={{ overscrollBehavior: "contain" }}
        >
          {filtered.length === 0 ? (
            <div className="flex flex-col items-center justify-center px-4 py-12 text-center">
              <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-white/[0.04] text-slate-500">
                <Search size={18} />
              </span>
              <p className="text-xs leading-5 text-slate-500">
                {sessions.length === 0 ? copy.empty : copy.noResults}
              </p>
            </div>
          ) : (
            <div className="space-y-4 pb-6">
              {pinned.length > 0 && (
                <div>
                  <p className="mb-2 flex items-center gap-1.5 px-2 text-[10px] font-black uppercase tracking-[0.16em] text-emerald-400/80">
                    <Pin size={10} className="fill-emerald-400/70" />
                    {copy.pinned}
                  </p>
                  <div className="space-y-1.5">{pinned.map(renderSession)}</div>
                </div>
              )}

              {recent.length > 0 && (
                <div>
                  <p className="mb-2 px-2 text-[10px] font-black uppercase tracking-[0.16em] text-slate-500">
                    {copy.recent}
                  </p>
                  <div className="space-y-1.5">{recent.map(renderSession)}</div>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="mt-2 flex items-center justify-center gap-1.5 border-t border-white/[0.05] pt-3 text-[10px] font-semibold text-slate-600">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400/70 shadow-[0_0_6px_rgba(52,211,153,0.8)]" />
          {copy.secured}
        </div>
      </aside>
    </>
  );
}
