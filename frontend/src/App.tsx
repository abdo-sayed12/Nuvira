import { useEffect, useState } from "react";
import { TopNav, type Page } from "./components/TopNav";
import { ChatPage } from "./pages/ChatPage";
import { HomePage } from "./pages/HomePage";
import { SafetyPage } from "./pages/SafetyPage";
import { SourcesPage } from "./pages/SourcesPage";
import { MedicalServices } from "./pages/MedicalServices";
import { TERMS_STORAGE_KEY, TERMS_VERSION, TermsPage } from "./pages/TermsPage";
import { motion, AnimatePresence, useReducedMotion } from "framer-motion";
import { AlertTriangle, Activity, PhoneCall, ShieldAlert, X } from "lucide-react";
import { AuroraBackground } from "./components/AuroraBackground";
import { BrandMark } from "./components/BrandMark";
import { LiquidButton } from "./components/LiquidButton";
import { AuthProvider, useAuth } from "./auth";
import { AuthPage } from "./auth/pages/AuthPage";
import { authPaths, navigate, pathToAuthMode } from "./auth/pages/AuthRoutes";
import type { AuthMode } from "./auth/types/auth.types";

function routeFromPath(pathname: string): { page: Page; authMode: AuthMode | null } {
  const normalized = pathname.replace(/\/+$/, "") || "/";
  if (authPaths.has(normalized)) {
    return { page: "chat", authMode: pathToAuthMode(normalized) };
  }
  if (normalized === "/chat") return { page: "chat", authMode: null };
  if (normalized === "/sources") return { page: "sources", authMode: null };
  if (normalized === "/safety") return { page: "safety", authMode: null };
  if (normalized === "/services") return { page: "services", authMode: null };
  if (normalized === "/terms") return { page: "terms", authMode: null };
  return { page: "home", authMode: null };
}

function pageToPath(page: Page): string {
  return page === "home" ? "/" : `/${page}`;
}

const chromeCopy: Record<string, Record<string, string>> = {
  ar: {
    skip: "تخطَّ إلى المحتوى",
    disclaimerTitle: "إشعار الخدمة والشروط والخصوصية",
    disclaimerBody:
      "يقدّم Nuvira معلومات صحية عامة فقط — وهو ليس خدمة طبية، وليس طبيباً ولا عيادة، ولا يقدم تشخيصاً ولا خطة علاج، ولا يغني عن الطبيب. يتم حفظ محادثاتك في حسابك لتتمكن من إدارتها أو حذفها، كما يُحفظ تاريخ موافقتك محلياً في المتصفح. مصادر المعلومات المذكورة مستقلة ولا تتبع Nuvira لها.",
    dontShow: "أوافق على الشروط وإشعار الخصوصية قبل البدء",
    readTerms: "قراءة الشروط وإشعار الخصوصية كاملة",
    agree: "أوافق وأتابع",
    emergencyTitle: "طوارئ",
    detecting: "جارٍ تحديد موقعك للعثور على رقم الإسعاف المحلي…",
    locationDetected: "الموقع المكتشف",
    localAmbulance: "رقم الإسعاف المحلي",
    callAmbulance: "اتصل بالإسعاف",
    cancel: "إلغاء",
    emergency: "طوارئ",
    loadingSession: "جارٍ تجهيز جلسة آمنة…",
    footerTagline: "معلومات صحية عامة مبنية على مصادر منشورة",
    footerNote: "خدمة معلومات صحية عامة فقط — ليست تشخيصاً ولا علاجاً. في الطوارئ اتصل بالخدمات المحلية فوراً.",
    footerSafety: "الأمان",
    footerSources: "المصادر",
    footerTerms: "الشروط والخصوصية",
  },
  en: {
    skip: "Skip to content",
    disclaimerTitle: "Health Information, Terms & Privacy Notice",
    disclaimerBody:
      "Nuvira provides general health information only — it is not a medical service, not a doctor, not a clinic, not a diagnosis, and not a treatment. Your conversations are stored in your account so you can view or delete them, and your acceptance timestamp is stored in your browser. Linked publishers are independent sources only.",
    dontShow: "I accept the Terms and Privacy Notice before asking",
    readTerms: "Read full Terms & Privacy Notice",
    agree: "Accept & Continue",
    emergencyTitle: "Emergency",
    detecting: "Detecting your location to find the local ambulance number…",
    locationDetected: "Location detected",
    localAmbulance: "Local ambulance",
    callAmbulance: "Call ambulance",
    cancel: "Cancel",
    emergency: "Emergency",
    loadingSession: "Preparing a secure session…",
    footerTagline: "General health information from published sources",
    footerNote: "General health information only — not a diagnosis or treatment. For emergencies, contact local services immediately.",
    footerSafety: "Safety",
    footerSources: "Sources",
    footerTerms: "Terms & Privacy",
  },
};

const emergencyNumbers: Record<string, string> = {
  EG: "123", SA: "997", AE: "998", KW: "112", QA: "999", US: "911", GB: "999", EU: "112",
};

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}

function AppContent() {
  const { user, isLoading: loading } = useAuth();
  const mfaRequired = false;
  const [route, setRoute] = useState<{ page: Page; authMode: AuthMode | null }>(() =>
    routeFromPath(window.location.pathname)
  );
  const page = route.page;
  const authMode = route.authMode;
  const setPage = (nextPage: Page) => navigate(pageToPath(nextPage));
  const [initialPrompt, setInitialPrompt] = useState<string>();
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    const syncRoute = () => setRoute(routeFromPath(window.location.pathname));
    window.addEventListener("popstate", syncRoute);
    return () => window.removeEventListener("popstate", syncRoute);
  }, []);

  const [lang, setLang] = useState<string>(() => localStorage.getItem("nuvira_lang") || "en");

  useEffect(() => {
    document.documentElement.classList.add("dark");
    document.documentElement.style.colorScheme = "dark";
  }, []);

  useEffect(() => {
    localStorage.setItem("nuvira_lang", lang);
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  }, [lang]);

  useEffect(() => {
    const titles: Record<Page, string> = {
      home: "Nuvira AI — Evidence-Grounded Health Information | معلومات صحية موثقة",
      chat: "Nuvira AI — Health Information Chat",
      sources: "Nuvira AI — Published Health Sources",
      safety: "Nuvira AI — Safety & Boundaries",
      services: "Nuvira AI — Services Status",
      terms: "Nuvira AI — Terms & Privacy Notice",
    };
    document.title = titles[page] || titles.home;
  }, [page]);

  const copy = chromeCopy[lang] || chromeCopy.en;
  const isRtl = lang === "ar";

  /* ---------------------------------------------------------------- */
  /* Terms & First-Visit / Pre-Question Notice                        */
  /* ---------------------------------------------------------------- */
  const [showDisclaimer, setShowDisclaimer] = useState(false);
  const [dontShowAgain, setDontShowAgain] = useState(true);

  useEffect(() => {
    const acceptedAt = localStorage.getItem(TERMS_STORAGE_KEY);
    if (!acceptedAt) {
      const timer = setTimeout(() => setShowDisclaimer(true), 350);
      return () => clearTimeout(timer);
    }
  }, []);

  const handleAcceptDisclaimer = () => {
    if (!dontShowAgain) return;
    const acceptedAt = new Date().toISOString();
    localStorage.setItem(TERMS_STORAGE_KEY, acceptedAt);
    localStorage.setItem("nuvira_terms_version", TERMS_VERSION);
    localStorage.setItem("nuvira_hide_disclaimer", "true");
    setShowDisclaimer(false);
  };

  /* ---------------------------------------------------------------- */
  /* Emergency                                                         */
  /* ---------------------------------------------------------------- */
  const [showEmergency, setShowEmergency] = useState(false);
  const [emergencyInfo, setEmergencyInfo] = useState({ number: "", country: "", loading: true });

  const handleEmergencyClick = async () => {
    setShowEmergency(true);
    setEmergencyInfo({ number: "", country: "", loading: true });

    const apiBase = ((import.meta as any).env?.VITE_API_BASE_URL ?? "/api").replace(/\/$/, "");
    try {
      const apiRes = await fetch(`${apiBase}/emergency-info`, { credentials: "include" });
      if (apiRes.ok) {
        const info = await apiRes.json();
        if (info?.country_code && info?.number) {
          const localizedCountry = isRtl
            ? (info.country_ar || info.country_en || info.country_code)
            : (info.country_en || info.country_ar || info.country_code);
          setEmergencyInfo({ number: info.number, country: localizedCountry, loading: false });
          return;
        }
      }
    } catch {
      // Fall through to client IP providers below.
    }

    const providers: { url: string; codeKey: string; nameKey: string }[] = [
      { url: "https://get.geojs.io/v1/ip/country.json", codeKey: "country", nameKey: "name" },
      { url: "https://ipwho.is/", codeKey: "country_code", nameKey: "country" },
      { url: "https://ipapi.co/json/", codeKey: "country_code", nameKey: "country_name" },
    ];

    for (const provider of providers) {
      try {
        const res = await fetch(provider.url);
        if (!res.ok) continue;
        const data = await res.json();
        const code = String(data?.[provider.codeKey] || "").trim().toUpperCase();
        if (code.length === 2) {
          const num = emergencyNumbers[code] || "112";
          const countryLabel = String(data?.[provider.nameKey] || code).trim();
          setEmergencyInfo({ number: num, country: countryLabel, loading: false });
          return;
        }
      } catch {
        continue;
      }
    }

    setEmergencyInfo({ number: "123", country: isRtl ? "مصر (تلقائي)" : "Egypt (fallback)", loading: false });
  };

  /* Close emergency modal on Escape; terms notice requires explicit acceptance before first question. */
  useEffect(() => {
    if (!showDisclaimer && !showEmergency) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setShowEmergency(false);
    };
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previous;
      document.removeEventListener("keydown", onKey);
    };
  }, [showDisclaimer, showEmergency]);

  const startChat = (prompt?: string) => {
    setInitialPrompt(prompt);
    setPage("chat");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const pageTransition = reduceMotion
    ? { initial: { opacity: 0 }, animate: { opacity: 1 }, exit: { opacity: 0 } }
    : {
        initial: { opacity: 0, y: 10, filter: "blur(4px)" },
        animate: { opacity: 1, y: 0, filter: "blur(0px)" },
        exit: { opacity: 0, y: -8, filter: "blur(4px)" },
      };

  return (
    <div className="aurora-app flex min-h-screen flex-col justify-between relative selection:bg-teal-500 selection:text-white" dir={isRtl ? "rtl" : "ltr"}>
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[3000] focus:rounded-xl focus:bg-teal-500 focus:px-4 focus:py-2 focus:text-sm focus:font-bold focus:text-slate-950"
      >
        {copy.skip}
      </a>

      <AuroraBackground
        tone={page === "services" ? "services" : page === "sources" ? "sources" : page === "safety" ? "safety" : "home"}
      />

      {/* ---------------- Modals ---------------- */}
      <AnimatePresence>
        {showDisclaimer && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18 }}
            className="fixed inset-0 z-[2000] flex items-center justify-center bg-black/65 px-4 backdrop-blur-md"
          >
            <motion.div
              role="dialog"
              aria-modal="true"
              aria-labelledby="disclaimer-title"
              initial={{ scale: 0.94, y: 18, opacity: 0 }}
              animate={{ scale: 1, y: 0, opacity: 1 }}
              exit={{ scale: 0.94, y: 10, opacity: 0 }}
              transition={{ type: "spring", stiffness: 320, damping: 26 }}
              className="w-full max-w-md rounded-3xl border border-white/10 bg-slate-900/95 p-6 text-center shadow-2xl shadow-black/50 sm:p-8"
            >
              <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-teal-400/10 text-teal-300 shadow-inner ring-1 ring-teal-400/20">
                <ShieldAlert size={32} />
              </div>
              <h2 id="disclaimer-title" className="text-2xl font-black text-white">
                {copy.disclaimerTitle}
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-400">{copy.disclaimerBody}</p>

              <button
                type="button"
                onClick={() => {
                  setShowDisclaimer(false);
                  setPage("terms");
                }}
                className="mt-3 inline-block text-xs font-semibold text-teal-300 underline hover:text-teal-200"
              >
                {copy.readTerms}
              </button>

              <div className="mt-5 flex items-center justify-center gap-2 text-sm text-slate-300">
                <input
                  type="checkbox"
                  id="dontShow"
                  checked={dontShowAgain}
                  onChange={(event) => setDontShowAgain(event.target.checked)}
                  className="h-4 w-4 cursor-pointer rounded accent-teal-500"
                />
                <label htmlFor="dontShow" className="cursor-pointer select-none font-medium">
                  {copy.dontShow}
                </label>
              </div>

              <LiquidButton
                variant="primary"
                size="lg"
                disabled={!dontShowAgain}
                onClick={handleAcceptDisclaimer}
                className="mt-6 w-full rounded-2xl px-4 py-3.5 font-bold disabled:opacity-50"
              >
                {copy.agree}
              </LiquidButton>
            </motion.div>
          </motion.div>
        )}

        {showEmergency && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18 }}
            className="fixed inset-0 z-[2000] flex items-center justify-center bg-black/65 px-4 backdrop-blur-md"
            onClick={(event) => {
              if (event.target === event.currentTarget) setShowEmergency(false);
            }}
          >
            <motion.div
              role="dialog"
              aria-modal="true"
              aria-labelledby="emergency-title"
              initial={{ scale: 0.94, y: 18, opacity: 0 }}
              animate={{ scale: 1, y: 0, opacity: 1 }}
              exit={{ scale: 0.94, y: 10, opacity: 0 }}
              transition={{ type: "spring", stiffness: 320, damping: 26 }}
              className="relative w-full max-w-md overflow-hidden rounded-3xl border border-red-500/25 bg-slate-900/95 p-6 text-center shadow-2xl shadow-red-950/40 sm:p-8"
            >
              <div className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-red-500 via-orange-400 to-red-500" />
              <button
                onClick={() => setShowEmergency(false)}
                className="absolute end-4 top-4 rounded-full p-1.5 text-slate-500 transition hover:bg-white/5 hover:text-slate-200"
                aria-label={copy.cancel}
              >
                <X size={18} />
              </button>

              <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-red-500/10 text-red-400 ring-1 ring-red-500/20">
                <AlertTriangle size={32} />
              </div>
              <h2 id="emergency-title" className="text-2xl font-black text-red-400">
                {copy.emergencyTitle}
              </h2>

              <div className="my-6 flex min-h-[60px] items-center justify-center">
                {emergencyInfo.loading ? (
                  <p className="animate-pulse text-sm font-medium text-slate-400">{copy.detecting}</p>
                ) : (
                  <div>
                    <p className="mb-2 text-sm text-slate-400">
                      {copy.locationDetected}: <b className="text-slate-200">{emergencyInfo.country}</b>
                    </p>
                    <p className="text-sm text-slate-400">
                      {copy.localAmbulance}
                      <b className="mt-1 block text-3xl font-black tracking-wider text-red-400">{emergencyInfo.number}</b>
                    </p>
                  </div>
                )}
              </div>

              <div className="flex justify-center gap-3">
                {!emergencyInfo.loading && (
                  <motion.a
                    whileHover={reduceMotion ? undefined : { scale: 1.03 }}
                    whileTap={reduceMotion ? undefined : { scale: 0.97 }}
                    href={`tel:${emergencyInfo.number}`}
                    className="flex flex-1 items-center justify-center gap-2 rounded-2xl bg-red-500 px-4 py-3 font-bold text-white shadow-lg shadow-red-900/30 transition-colors hover:bg-red-600"
                  >
                    <PhoneCall size={18} />
                    {copy.callAmbulance}
                  </motion.a>
                )}
                <LiquidButton
                  variant="ghost"
                  onClick={() => setShowEmergency(false)}
                  className="flex-1 rounded-2xl px-4 py-3 font-bold"
                >
                  {copy.cancel}
                </LiquidButton>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="relative z-10 flex min-h-screen flex-col">
        <TopNav page={page} setPage={setPage} lang={lang} onLangChange={setLang} />

        <div className="flex flex-1 flex-col" id="main-content" style={reduceMotion ? undefined : { perspective: "1600px" }}>
          <AnimatePresence mode="wait" initial={false}>
            <motion.main
              key={page}
              initial={pageTransition.initial}
              animate={pageTransition.animate}
              exit={pageTransition.exit}
              transition={{ duration: reduceMotion ? 0.12 : 0.24, ease: [0.16, 1, 0.3, 1] }}
              className="flex flex-1 flex-col will-change-transform"
            >
              {page === "home" && <HomePage startChat={startChat} />}

              {page === "chat" &&
                (loading ? (
                  <div className="flex flex-1 flex-col items-center justify-center gap-4 py-24">
                    <span className="relative flex h-12 w-12 items-center justify-center">
                      <span className="absolute inset-0 animate-spin rounded-full border-2 border-teal-400/20 border-t-teal-400" />
                      <Activity size={20} className="text-teal-300" />
                    </span>
                    <p className="text-sm font-semibold text-slate-400">{copy.loadingSession}</p>
                  </div>
                ) : authMode === "reset" || authMode === "verify" ? (
                  <AuthPage mode={authMode} embedded lang={lang} />
                ) : user && !mfaRequired ? (
                  <ChatPage
                    initialPrompt={initialPrompt}
                    onPromptConsumed={() => setInitialPrompt(undefined)}
                    onRequireTerms={() => setShowDisclaimer(true)}
                  />
                ) : (
                  <AuthPage mode={authMode ?? "login"} embedded lang={lang} />
                ))}

              {page === "sources" && <SourcesPage />}
              {page === "safety" && <SafetyPage />}
              {page === "services" && <MedicalServices />}
              {page === "terms" && <TermsPage />}
            </motion.main>
          </AnimatePresence>
        </div>

        {page !== "chat" && (
          <footer className="premium-footer mt-auto border-t border-white/10 bg-slate-950/60 backdrop-blur-sm">
            <div className="container-page flex flex-col gap-5 py-8 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-4">
                <BrandMark compact />
                <div>
                  <p className="text-sm font-bold text-slate-200">Nuvira</p>
                  <p className="text-xs text-slate-500">{copy.footerTagline}</p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs font-semibold">
                <button onClick={() => setPage("safety")} className="text-slate-400 transition hover:text-teal-300">
                  {copy.footerSafety}
                </button>
                <button onClick={() => setPage("sources")} className="text-slate-400 transition hover:text-teal-300">
                  {copy.footerSources}
                </button>
                <button onClick={() => setPage("terms")} className="text-slate-400 transition hover:text-teal-300">
                  {copy.footerTerms}
                </button>
                <span className="hidden h-3 w-px bg-white/10 sm:block" />
                <p className="max-w-sm text-slate-500">{copy.footerNote}</p>
              </div>
            </div>
            <div className="border-t border-white/5">
              <div className="container-page flex flex-col items-center justify-between gap-1 pb-24 pt-4 text-[11px] text-slate-600 sm:flex-row sm:pb-20">
                <p>© {new Date().getFullYear()} Nuvira · Evidence-Grounded Health Intelligence</p>
                <p className="font-medium text-teal-500/80" dir="auto">
                  من تطوير عبدالرحمن السيد · Developed by Abdelrahman El-Sayed
                </p>
              </div>
            </div>
          </footer>
        )}

        {/* Floating emergency button */}
        {page !== "chat" && (
        <motion.div
          initial={reduceMotion ? false : { opacity: 0, y: 20, scale: 0.9 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ delay: 0.7, type: "spring", stiffness: 260, damping: 22 }}
          className="fixed bottom-5 end-5 z-[1000] md:bottom-7 md:end-7"
        >
          <LiquidButton
            variant="emergency"
            onClick={handleEmergencyClick}
            className="min-h-0 px-5 py-3 text-sm font-bold"
            aria-label={copy.emergency}
          >
            <span className="relative flex h-2.5 w-2.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-white opacity-75" />
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-white" />
            </span>
            <span>{copy.emergency}</span>
          </LiquidButton>
        </motion.div>
        )}
      </div>
    </div>
  );
}
