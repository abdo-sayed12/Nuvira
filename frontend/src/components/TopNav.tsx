import {
  BookOpenText,
  Check,
  ChevronDown,
  Globe,
  Home,
  LogOut,
  Menu,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { BrandMark } from "./BrandMark";
import { useAuth } from "../auth";

export type Page = "home" | "chat" | "sources" | "safety" | "services";

const languages = [
  { code: "ar", label: "العربية", flag: "🇪🇬" },
  { code: "en", label: "English", flag: "🇺🇸" },
  { code: "fr", label: "Français", flag: "🇫🇷" },
  { code: "de", label: "Deutsch", flag: "🇩🇪" },
  { code: "es", label: "Español", flag: "🇪🇸" },
  { code: "it", label: "Italiano", flag: "🇮🇹" },
  { code: "ru", label: "Русский", flag: "🇷🇺" },
  { code: "zh", label: "中文", flag: "🇨🇳" },
  { code: "ja", label: "日本語", flag: "🇯🇵" },
  { code: "ko", label: "한국어", flag: "🇰🇷" },
  { code: "tr", label: "Türkçe", flag: "🇹🇷" },
];

const navTranslations: Record<string, Record<string, string>> = {
  ar: { home: "الرئيسية", sources: "المصادر", safety: "الأمان", services: "الخدمات", startChat: "ابدأ المحادثة", language: "اللغة", signOut: "تسجيل الخروج", menu: "القائمة" },
  en: { home: "Home", sources: "Sources", safety: "Safety", services: "Services", startChat: "Start chat", language: "Language", signOut: "Sign out", menu: "Menu" },
  fr: { home: "Accueil", sources: "Sources", safety: "Sécurité", services: "Services", startChat: "Démarrer", language: "Langue", signOut: "Déconnexion", menu: "Menu" },
  de: { home: "Start", sources: "Quellen", safety: "Sicherheit", services: "Dienste", startChat: "Chat starten", language: "Sprache", signOut: "Abmelden", menu: "Menü" },
  es: { home: "Inicio", sources: "Fuentes", safety: "Seguridad", services: "Servicios", startChat: "Iniciar chat", language: "Idioma", signOut: "Salir", menu: "Menú" },
  it: { home: "Home", sources: "Fonti", safety: "Sicurezza", services: "Servizi", startChat: "Avvia chat", language: "Lingua", signOut: "Esci", menu: "Menu" },
  ru: { home: "Главная", sources: "Источники", safety: "Безопасность", services: "Услуги", startChat: "Начать чат", language: "Язык", signOut: "Выйти", menu: "Меню" },
  zh: { home: "首页", sources: "来源", safety: "安全", services: "服务", startChat: "开始聊天", language: "语言", signOut: "退出", menu: "菜单" },
  ja: { home: "ホーム", sources: "ソース", safety: "安全", services: "サービス", startChat: "チャット開始", language: "言語", signOut: "サインアウト", menu: "メニュー" },
  ko: { home: "홈", sources: "출처", safety: "안전", services: "서비스", startChat: "채팅 시작", language: "언어", signOut: "로그아웃", menu: "메뉴" },
  tr: { home: "Ana Sayfa", sources: "Kaynaklar", safety: "Güvenlik", services: "Hizmetler", startChat: "Sohbet", language: "Dil", signOut: "Çıkış", menu: "Menü" },
};

const tabIcons = {
  home: Home,
  sources: BookOpenText,
  safety: ShieldCheck,
  services: Stethoscope,
} as const;

interface TopNavProps {
  page: Page;
  setPage: (page: Page) => void;
  lang: string;
  onLangChange: (code: string) => void;
}

export function TopNav({ page, setPage, lang, onLangChange }: TopNavProps) {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [langMenuOpen, setLangMenuOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  const langRef = useRef<HTMLDivElement>(null);
  const accountRef = useRef<HTMLDivElement>(null);
  const reduceMotion = useReducedMotion();

  const t = navTranslations[lang] || navTranslations.en;
  const currentLanguage = useMemo(
    () => languages.find((item) => item.code === lang) || languages[1],
    [lang]
  );

  const links: { id: Page; label: string; Icon: (typeof tabIcons)[keyof typeof tabIcons] }[] = [
    { id: "home", label: t.home, Icon: tabIcons.home },
    { id: "sources", label: t.sources, Icon: tabIcons.sources },
    { id: "safety", label: t.safety, Icon: tabIcons.safety },
    { id: "services", label: t.services, Icon: tabIcons.services },
  ];

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [open]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      setLangMenuOpen(false);
      setAccountOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    const onClickOutside = (event: MouseEvent) => {
      if (langRef.current && !langRef.current.contains(event.target as Node)) setLangMenuOpen(false);
      if (accountRef.current && !accountRef.current.contains(event.target as Node)) setAccountOpen(false);
    };
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  const go = (destination: Page) => {
    setPage(destination);
    setOpen(false);
    setLangMenuOpen(false);
    setAccountOpen(false);
    window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
  };

  const changeLanguage = (code: string) => {
    onLangChange(code);
    setLangMenuOpen(false);
  };

  const initial = (user?.email || "N").charAt(0).toUpperCase();

  return (
    <header
      className={`premium-nav sticky top-0 z-40 border-b transition-all duration-300 ${
        scrolled
          ? "border-white/10 bg-slate-950/80 shadow-[0_18px_50px_-28px_rgba(34,211,238,0.45)] backdrop-blur-2xl"
          : "border-white/5 bg-slate-950/45 backdrop-blur-xl"
      }`}
    >
      <div className="container-page grid h-16 grid-cols-[auto_1fr_auto] items-center gap-3">
        {/* Brand */}
        <button
          aria-label="Nuvira home"
          onClick={() => go("home")}
          className="justify-self-start rounded-xl outline-offset-4 transition-transform duration-300 hover:scale-[1.02] active:scale-[0.98]"
        >
          <BrandMark />
        </button>

        {/* Desktop tabs */}
        <nav
          aria-label="Primary"
          className="hidden justify-self-center md:block"
        >
          <div className="relative flex items-center gap-1 rounded-full border border-white/10 bg-slate-900/55 p-1.5 shadow-[inset_0_1px_0_rgba(255,255,255,0.04),0_10px_30px_-18px_rgba(0,0,0,0.9)] backdrop-blur-xl">
            {links.map(({ id, label, Icon }) => {
              const active = page === id;
              return (
                <button
                  key={id}
                  onClick={() => go(id)}
                  aria-current={active ? "page" : undefined}
                  className={`relative z-10 flex items-center gap-1.5 rounded-full px-3 py-2 text-[13px] font-semibold transition-colors duration-200 xl:gap-2 xl:px-4 xl:text-sm ${
                    active ? "text-white" : "text-slate-400 hover:text-slate-100"
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="nav-active-pill"
                      className="absolute inset-0 -z-10 rounded-full bg-gradient-to-r from-teal-500/25 via-cyan-500/20 to-emerald-400/25 ring-1 ring-cyan-300/30 shadow-[0_0_22px_-6px_rgba(34,211,238,0.6)]"
                      transition={
                        reduceMotion
                          ? { duration: 0 }
                          : { type: "spring", stiffness: 420, damping: 34 }
                      }
                    />
                  )}
                  <Icon size={15} className={active ? "text-cyan-300" : "text-slate-500"} />
                  {label}
                </button>
              );
            })}
          </div>
        </nav>

        {/* Actions */}
        <div className="flex items-center gap-1.5 justify-self-end sm:gap-2.5">
          {/* Language */}
          <div className="relative hidden md:block" ref={langRef}>
            <button
              type="button"
              onClick={() => {
                setLangMenuOpen((value) => !value);
                setAccountOpen(false);
              }}
              aria-haspopup="listbox"
              aria-expanded={langMenuOpen}
              aria-label={t.language}
              className="group flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-2 text-xs font-bold text-slate-300 transition hover:border-cyan-300/30 hover:bg-white/10 hover:text-white"
            >
              <Globe size={15} className="text-cyan-400 transition-transform duration-300 group-hover:rotate-12" />
              <span className="uppercase tracking-wide">{currentLanguage.code}</span>
              <ChevronDown
                size={13}
                className={`text-slate-500 transition-transform duration-200 ${langMenuOpen ? "rotate-180" : ""}`}
              />
            </button>

            <AnimatePresence>
              {langMenuOpen && (
                <motion.div
                  initial={{ opacity: 0, y: -6, scale: 0.97 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -6, scale: 0.97 }}
                  transition={{ duration: 0.16, ease: [0.16, 1, 0.3, 1] }}
                  role="listbox"
                  aria-label={t.language}
                  className="absolute end-0 top-full z-50 mt-2 w-56 overflow-hidden rounded-2xl border border-white/10 bg-slate-950/95 p-1.5 shadow-2xl shadow-black/60 backdrop-blur-2xl"
                >
                  <p className="px-3 pb-1.5 pt-1 text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">
                    {t.language}
                  </p>
                  <div className="max-h-72 overflow-y-auto custom-scrollbar">
                    {languages.map((language) => {
                      const selected = language.code === lang;
                      return (
                        <button
                          key={language.code}
                          role="option"
                          aria-selected={selected}
                          onClick={() => changeLanguage(language.code)}
                          className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-sm transition ${
                            selected
                              ? "bg-teal-400/10 font-bold text-teal-200"
                              : "text-slate-300 hover:bg-white/5 hover:text-white"
                          }`}
                        >
                          <span className="text-base leading-none">{language.flag}</span>
                          <span className="flex-1 text-start">{language.label}</span>
                          {selected && <Check size={14} className="text-teal-300" />}
                        </button>
                      );
                    })}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Chat CTA */}
          <button
            onClick={() => go("chat")}
            aria-current={page === "chat" ? "page" : undefined}
            aria-label={t.startChat}
            title={t.startChat}
            className={`group relative hidden items-center gap-2 overflow-hidden rounded-full px-3 py-2.5 text-sm font-bold text-white shadow-lg transition-all duration-300 md:inline-flex lg:px-4 ${
              page === "chat"
                ? "bg-gradient-to-r from-teal-500 to-emerald-500 shadow-emerald-500/30 ring-2 ring-cyan-300/40"
                : "bg-gradient-to-r from-teal-600 to-emerald-600 shadow-teal-900/30 hover:-translate-y-0.5 hover:shadow-teal-500/30"
            }`}
          >
            <span className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/25 to-transparent transition-transform duration-700 group-hover:translate-x-full" />
            <Sparkles size={15} className="relative text-cyan-100" />
            <span className="relative hidden lg:inline">{t.startChat}</span>
          </button>

          {/* Account */}
          {user && (
            <div className="relative hidden md:block" ref={accountRef}>
              <button
                type="button"
                onClick={() => {
                  setAccountOpen((value) => !value);
                  setLangMenuOpen(false);
                }}
                aria-haspopup="menu"
                aria-expanded={accountOpen}
                aria-label={user.email || "Account"}
                className="flex h-9 w-9 items-center justify-center rounded-full border border-cyan-300/25 bg-gradient-to-br from-teal-500/25 to-cyan-500/15 text-sm font-black text-cyan-100 transition hover:border-cyan-300/50 hover:shadow-[0_0_18px_-4px_rgba(34,211,238,0.55)]"
              >
                {initial}
              </button>

              <AnimatePresence>
                {accountOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: -6, scale: 0.97 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: -6, scale: 0.97 }}
                    transition={{ duration: 0.16 }}
                    role="menu"
                    className="absolute end-0 top-full z-50 mt-2 w-60 overflow-hidden rounded-2xl border border-white/10 bg-slate-950/95 p-1.5 shadow-2xl shadow-black/60 backdrop-blur-2xl"
                  >
                    <div className="border-b border-white/5 px-3 py-2.5">
                      <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">Signed in</p>
                      <p className="mt-1 truncate text-xs font-semibold text-slate-200" dir="ltr">
                        {user.email}
                      </p>
                    </div>
                    <button
                      role="menuitem"
                      onClick={() => {
                        setAccountOpen(false);
                        void logout();
                      }}
                      className="mt-1 flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm font-semibold text-slate-300 transition hover:bg-red-500/10 hover:text-red-300"
                    >
                      <LogOut size={15} />
                      {t.signOut}
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )}

          {/* Mobile trigger */}
          <button
            type="button"
            className="rounded-xl border border-white/10 bg-white/5 p-2 text-slate-200 transition hover:bg-white/10 md:hidden"
            aria-label={t.menu}
            aria-expanded={open}
            aria-controls="mobile-nav"
            onClick={() => setOpen((value) => !value)}
          >
            <AnimatePresence mode="wait" initial={false}>
              <motion.span
                key={open ? "close" : "menu"}
                initial={{ rotate: -90, opacity: 0 }}
                animate={{ rotate: 0, opacity: 1 }}
                exit={{ rotate: 90, opacity: 0 }}
                transition={{ duration: 0.15 }}
                className="block"
              >
                {open ? <X size={20} /> : <Menu size={20} />}
              </motion.span>
            </AnimatePresence>
          </button>
        </div>
      </div>

      {/* Mobile sheet */}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-x-0 bottom-0 top-16 z-30 md:hidden"
          >
            <div
              className="absolute inset-0 bg-slate-950/60 backdrop-blur-sm"
              onClick={() => setOpen(false)}
              aria-hidden="true"
            />
            <motion.nav
              id="mobile-nav"
              aria-label="Mobile"
              initial={{ y: -14, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              exit={{ y: -14, opacity: 0 }}
              transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
              className="relative max-h-[calc(100dvh-4rem)] overflow-y-auto border-b border-white/10 bg-slate-950/95 px-5 pb-8 pt-4 shadow-2xl custom-scrollbar"
            >
              <div className="mx-auto flex max-w-md flex-col gap-1">
                {links.map(({ id, label, Icon }, index) => {
                  const active = page === id;
                  return (
                    <motion.button
                      key={id}
                      initial={reduceMotion ? false : { opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.04 * index, duration: 0.2 }}
                      onClick={() => go(id)}
                      aria-current={active ? "page" : undefined}
                      className={`relative flex items-center gap-3 overflow-hidden rounded-2xl px-4 py-3.5 text-start text-sm font-bold transition ${
                        active
                          ? "bg-gradient-to-r from-teal-500/20 to-cyan-500/10 text-white ring-1 ring-cyan-300/25"
                          : "text-slate-300 hover:bg-white/5"
                      }`}
                    >
                      <span
                        className={`flex h-9 w-9 items-center justify-center rounded-xl ${
                          active ? "bg-cyan-400/15 text-cyan-300" : "bg-white/5 text-slate-400"
                        }`}
                      >
                        <Icon size={17} />
                      </span>
                      {label}
                      {active && <span className="ms-auto h-1.5 w-1.5 rounded-full bg-cyan-300 shadow-[0_0_10px_2px_rgba(34,211,238,0.7)]" />}
                    </motion.button>
                  );
                })}

                <motion.button
                  initial={reduceMotion ? false : { opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.18, duration: 0.2 }}
                  onClick={() => go("chat")}
                  className="mt-2 flex items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-teal-600 to-emerald-600 px-4 py-3.5 text-sm font-black text-white shadow-lg shadow-teal-900/30"
                >
                  <Sparkles size={16} />
                  {t.startChat}
                </motion.button>

                <div className="mt-5 border-t border-white/5 pt-4">
                  <p className="mb-2 px-1 text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">
                    {t.language}
                  </p>
                  <div className="grid grid-cols-2 gap-1.5">
                    {languages.map((language) => {
                      const selected = language.code === lang;
                      return (
                        <button
                          key={language.code}
                          onClick={() => changeLanguage(language.code)}
                          className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                            selected
                              ? "border-cyan-300/30 bg-cyan-400/10 text-cyan-100"
                              : "border-white/5 bg-white/[0.03] text-slate-300 hover:bg-white/[0.07]"
                          }`}
                        >
                          <span>{language.flag}</span>
                          <span className="flex-1 text-start">{language.label}</span>
                          {selected && <Check size={12} className="text-cyan-300" />}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {user && (
                  <div className="mt-4 flex items-center gap-3 rounded-2xl border border-white/5 bg-white/[0.03] p-3">
                    <span className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-teal-500/30 to-cyan-500/20 text-sm font-black text-cyan-100">
                      {initial}
                    </span>
                    <span className="min-w-0 flex-1 truncate text-xs font-semibold text-slate-300" dir="ltr">
                      {user.email}
                    </span>
                    <button
                      onClick={() => void logout()}
                      className="flex items-center gap-1.5 rounded-xl bg-red-500/10 px-3 py-2 text-xs font-bold text-red-300 transition hover:bg-red-500/20"
                    >
                      <LogOut size={13} />
                      {t.signOut}
                    </button>
                  </div>
                )}
              </div>
            </motion.nav>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
