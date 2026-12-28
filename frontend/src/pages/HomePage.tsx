import {
  Activity,
  Apple,
  ArrowRight,
  BedDouble,
  Brain,
  Download,
  Dumbbell,
  HeartPulse,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Stethoscope,
} from "lucide-react";
import {
  motion,
  useMotionValue,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from "framer-motion";
import { useState, useEffect, useRef } from "react";
import { AnimatedWaveText } from "../components/AnimatedWaveText";
import { LiquidButton } from "../components/LiquidButton";

const translations: Record<string, any> = {
  en: {
    eyebrow: "Nuvira AI · Evidence before answers",
    title1: "Your Evidence-Grounded",
    title2: "Health Assistant",
    desc: "Get clear general health information from published health sources. Nuvira surfaces supporting source links when retrieved—never a diagnosis, never a treatment.",
    start: "Start a conversation",
    explore: "Explore topics",
    downloadApp: "Install Live Web App (PWA)",
    downloadAppSub: "Auto-updates with site",
    downloadApk: "Download Android APK",
    downloadApkSub: "Full native app · v1.0.3",
    disclaimer:
      "Nuvira provides general health information only. It is not a diagnosis, not a treatment, not a clinic, and not a substitute for a doctor or emergency services.",
    signal: "Care signal",
    signalTitle: "Helpful, transparent, careful.",
    grounded: "Grounded answers",
    groundedDesc:
      "Retrieved evidence informs every answer. If the evidence is not enough, Nuvira says so.",
    aware: "Emergency-aware by design",
    awareDesc:
      "Potential emergency signals receive a prominent, immediate safety message.",
    familiar: "Start somewhere familiar",
    everyday: "Everyday health topics",
    askOwn: "Ask your own question →",
    t1: "Heart health",
    d1: "Learn about warning signs and cardiovascular wellbeing.",
    t2: "Blood pressure",
    d2: "Evidence-led information on hypertension.",
    t3: "Diabetes",
    d3: "General education from trusted global health sources.",
    t4: "Pain & posture",
    d4: "Back, neck, ergonomics, and movement wellbeing.",
    t5: "Sleep & wellness",
    d5: "Healthy routines that support daily wellbeing.",
    t6: "Digestive health",
    d6: "Educational information on IBS and common topics.",
    exploreTopic: "Explore →",
  },
  ar: {
    eyebrow: "Nuvira AI · الأدلة قبل الإجابات",
    title1: "مساعدك الصحي المبني",
    title2: "على الأدلة الطبية",
    desc: "احصل على معلومات صحية عامة واضحة من مصادر منشورة. يعرض Nuvira الروابط المطابقة عند توفرها — وليس خدمة تشخيص أو علاج.",
    start: "ابدأ محادثة",
    explore: "استكشف المواضيع",
    downloadApp: "تثبيت تطبيق الويب (PWA)",
    downloadAppSub: "يتحدث تلقائياً مع الموقع",
    downloadApk: "تحميل ملف Android APK",
    downloadApkSub: "التطبيق الكامل · v1.0.3",
    disclaimer:
      "Nuvira يقدم معلومات صحية عامة فقط، وليس تشخيصاً ولا علاجاً ولا عيادة ولا بديلاً عن الطبيب أو خدمات الطوارئ.",
    signal: "إشارة العناية",
    signalTitle: "مفيد، شفاف، وحذر.",
    grounded: "إجابات موثقة",
    groundedDesc: "الأدلة توجه كل إجابة. إذا كانت الأدلة غير كافية، سيخبرك النظام بذلك.",
    aware: "الوعي بحالات الطوارئ",
    awareDesc: "إشارات الطوارئ المحتملة تتلقى رسالة تحذيرية واضحة وفورية.",
    familiar: "ابدأ من مكان مألوف",
    everyday: "مواضيع صحية يومية",
    askOwn: "اسأل سؤالك الخاص ←",
    t1: "صحة القلب",
    d1: "تعرف على العلامات التحذيرية وسلامة القلب.",
    t2: "ضغط الدم",
    d2: "معلومات موثقة حول ارتفاع ضغط الدم.",
    t3: "السكري",
    d3: "تعليم عام من مصادر صحية عالمية موثوقة.",
    t4: "الألم والوضعية",
    d4: "صحة الظهر، الرقبة، وبيئة العمل.",
    t5: "النوم والراحة",
    d5: "روتين صحي يدعم العافية اليومية.",
    t6: "صحة الجهاز الهضمي",
    d6: "معلومات تعليمية حول القولون والمواضيع الشائعة.",
    exploreTopic: "استكشف ←",
  },
  fr: {
    eyebrow: "Les preuves avant les réponses",
    title1: "Votre Assistant de Santé",
    title2: "Basé sur des Preuves",
    desc: "Obtenez des informations de santé claires basées sur des sources fiables.",
    start: "Commencer une conversation",
    explore: "Explorer les sujets",
    downloadApp: "Télécharger l'application",
    downloadAppSub: "Android APK · Synchronisé",
    disclaimer: "Informations éducatives uniquement. Ne remplace pas un médecin.",
    signal: "Signal de soin",
    signalTitle: "Utile, transparent, prudent.",
    grounded: "Réponses documentées",
    groundedDesc: "Basé sur les preuves récupérées.",
    aware: "Conscient des urgences",
    awareDesc: "Les signaux d'urgence reçoivent un avertissement immédiat.",
    familiar: "Commencez par un sujet",
    everyday: "Sujets de santé quotidiens",
    askOwn: "Posez votre propre question →",
    t1: "Santé cardiaque",
    d1: "Signes d'alerte et bien-être.",
    t2: "Pression artérielle",
    d2: "Hypertension et surveillance.",
    t3: "Diabète",
    d3: "Éducation générale des sources de confiance.",
    t4: "Douleur et posture",
    d4: "Dos, cou et ergonomie.",
    t5: "Sommeil et bien-être",
    d5: "Routines saines pour le bien-être.",
    t6: "Santé digestive",
    d6: "Informations sur la digestion.",
    exploreTopic: "Explorer →",
  },
  de: {
    eyebrow: "Beweise vor Antworten",
    title1: "Ihr evidenzbasierter",
    title2: "Gesundheitsassistent",
    desc: "Erhalten Sie klare Gesundheitsinformationen aus vertrauenswürdigen Quellen.",
    start: "Unterhaltung beginnen",
    explore: "Themen erkunden",
    downloadApp: "App jetzt herunterladen",
    downloadAppSub: "Android APK · Konto-Synchron",
    disclaimer: "Nur zu Bildungszwecken. Ersetzt keinen Arzt.",
    signal: "Pflegesignal",
    signalTitle: "Hilfreich, transparent, vorsichtig.",
    grounded: "Fundierte Antworten",
    groundedDesc: "Basierend auf abgerufenen Beweisen.",
    aware: "Notfallbewusst",
    awareDesc: "Notfallsignale erhalten sofortige Warnungen.",
    familiar: "Beginnen Sie hier",
    everyday: "Alltägliche Gesundheitsthemen",
    askOwn: "Eigene Frage stellen →",
    t1: "Herzgesundheit",
    d1: "Warnzeichen und Wohlbefinden.",
    t2: "Blutdruck",
    d2: "Informationen zu Bluthochdruck.",
    t3: "Diabetes",
    d3: "Allgemeine Bildung aus vertrauenswürdigen Quellen.",
    t4: "Schmerz & Haltung",
    d4: "Rücken, Nacken und Ergonomie.",
    t5: "Schlaf & Wellness",
    d5: "Gesunde Routinen.",
    t6: "Verdauung",
    d6: "Informationen zur Verdauung.",
    exploreTopic: "Erkunden →",
  },
  es: {
    eyebrow: "Evidencia antes de respuestas",
    title1: "Tu Asistente de Salud",
    title2: "Basado en Evidencia",
    desc: "Obtén información clara basada en fuentes médicas confiables.",
    start: "Iniciar conversación",
    explore: "Explorar temas",
    downloadApp: "Descargar App ahora",
    downloadAppSub: "Android APK · Sincronizada",
    disclaimer: "Solo información educativa. No reemplaza a un médico.",
    signal: "Señal de cuidado",
    signalTitle: "Útil, transparente, cuidadoso.",
    grounded: "Respuestas fundamentadas",
    groundedDesc: "Respaldado por evidencia recuperada.",
    aware: "Consciente de emergencias",
    awareDesc: "Las señales de emergencia reciben una alerta.",
    familiar: "Comienza aquí",
    everyday: "Temas de salud diarios",
    askOwn: "Haz tu propia pregunta →",
    t1: "Salud del corazón",
    d1: "Señales de advertencia y bienestar.",
    t2: "Presión arterial",
    d2: "Información sobre hipertensión.",
    t3: "Diabetes",
    d3: "Educación general de fuentes confiables.",
    t4: "Dolor y postura",
    d4: "Espalda, cuello y ergonomía.",
    t5: "Sueño y bienestar",
    d5: "Rutinas saludables.",
    t6: "Salud digestiva",
    d6: "Información sobre digestión.",
    exploreTopic: "Explorar →",
  },
  it: {
    eyebrow: "Prove prima delle risposte",
    title1: "Il tuo Assistente Sanitario",
    title2: "Basato sulle Prove",
    desc: "Ottieni informazioni chiare sulla salute da fonti affidabili.",
    start: "Inizia conversazione",
    explore: "Esplora argomenti",
    downloadApp: "Scarica l'App ora",
    downloadAppSub: "Android APK · Sincronizzata",
    disclaimer: "Solo informazioni educative.",
    signal: "Segnale di cura",
    signalTitle: "Utile, trasparente.",
    grounded: "Risposte fondate",
    groundedDesc: "Basate su prove recuperate.",
    aware: "Consapevole delle emergenze",
    awareDesc: "I segnali di emergenza ricevono un avviso.",
    familiar: "Inizia da qui",
    everyday: "Argomenti di salute",
    askOwn: "Fai la tua domanda →",
    t1: "Salute del cuore",
    d1: "Segnali di pericolo.",
    t2: "Pressione sanguigna",
    d2: "Info sull'ipertensione.",
    t3: "Diabete",
    d3: "Educazione generale.",
    t4: "Dolore e postura",
    d4: "Schiena e postura.",
    t5: "Sonno e benessere",
    d5: "Routine sane.",
    t6: "Salute digestiva",
    d6: "Informazioni sull'apparato digerente.",
    exploreTopic: "Esplora →",
  },
  ru: {
    eyebrow: "Доказательства прежде всего",
    title1: "Ваш медицинский ассистент",
    title2: "На основе доказательств",
    desc: "Получайте понятную информацию из надежных источников.",
    start: "Начать разговор",
    explore: "Темы",
    downloadApp: "Скачать приложение",
    downloadAppSub: "Android APK · Синхронизация",
    disclaimer: "Только в образовательных целях.",
    signal: "Сигнал заботы",
    signalTitle: "Полезный, прозрачный.",
    grounded: "Обоснованные ответы",
    groundedDesc: "На основе проверенных данных.",
    aware: "Учет экстренных ситуаций",
    awareDesc: "Предупреждения об опасности.",
    familiar: "Начните здесь",
    everyday: "Повседневные темы здоровья",
    askOwn: "Задать свой вопрос →",
    t1: "Здоровье сердца",
    d1: "Признаки заболеваний.",
    t2: "Кровяное давление",
    d2: "Информация о гипертонии.",
    t3: "Диабет",
    d3: "Общая информация.",
    t4: "Боль и осанка",
    d4: "Спина и эргономика.",
    t5: "Сон и здоровье",
    d5: "Здоровые привычки.",
    t6: "Пищеварение",
    d6: "Информация о пищеварении.",
    exploreTopic: "Изучить →",
  },
  zh: {
    eyebrow: "证据先于答案",
    title1: "您的基于证据的",
    title2: "健康助手",
    desc: "从可靠的医疗来源获取清晰的健康信息。",
    start: "开始对话",
    explore: "探索主题",
    downloadApp: "立即下载应用",
    downloadAppSub: "Android APK · 账户同步",
    disclaimer: "仅提供教育信息。不替代医生。",
    signal: "关怀信号",
    signalTitle: "有用，透明，谨慎。",
    grounded: "有根据的答案",
    groundedDesc: "每个答案都基于检索到的证据。",
    aware: "紧急情况意识",
    awareDesc: "紧急信号会立即收到安全警告。",
    familiar: "从熟悉的开始",
    everyday: "日常健康主题",
    askOwn: "提出您自己的问题 →",
    t1: "心脏健康",
    d1: "了解警告信号。",
    t2: "血压",
    d2: "高血压的循证信息。",
    t3: "糖尿病",
    d3: "一般健康教育。",
    t4: "疼痛与姿势",
    d4: "背部，颈部和人体工程学。",
    t5: "睡眠与健康",
    d5: "健康的日常生活。",
    t6: "消化健康",
    d6: "消化系统信息。",
    exploreTopic: "探索 →",
  },
  ja: {
    eyebrow: "答えの前に証拠を",
    title1: "証拠に基づいた",
    title2: "あなたの健康アシスタント",
    desc: "信頼できる医療情報源からの明確な情報を。",
    start: "会話を始める",
    explore: "トピックを見る",
    downloadApp: "アプリを今すぐダウンロード",
    downloadAppSub: "Android APK · アカウント同期",
    disclaimer: "教育目的のみです。医師の代わりにはなりません。",
    signal: "ケアシグナル",
    signalTitle: "有用、透明、慎重。",
    grounded: "根拠のある回答",
    groundedDesc: "検索された証拠に基づいています。",
    aware: "緊急時の対応",
    awareDesc: "緊急の兆候には警告を発します。",
    familiar: "身近なことから",
    everyday: "日常の健康トピック",
    askOwn: "自分で質問する →",
    t1: "心臓の健康",
    d1: "警告サインと健康。",
    t2: "血圧",
    d2: "高血圧について。",
    t3: "糖尿病",
    d3: "一般的な教育。",
    t4: "痛みと姿勢",
    d4: "背中、首、人間工学。",
    t5: "睡眠と健康",
    d5: "健康的な習慣。",
    t6: "消化器の健康",
    d6: "消化に関する情報。",
    exploreTopic: "見る →",
  },
  ko: {
    eyebrow: "답변 전 증거",
    title1: "당신의 증거 기반",
    title2: "건강 어시스턴트",
    desc: "신뢰할 수 있는 정보원으로부터 명확한 건강 정보를 얻으세요.",
    start: "대화 시작하기",
    explore: "주제 탐색하기",
    downloadApp: "지금 앱 다운로드",
    downloadAppSub: "Android APK · 계정 동기화",
    disclaimer: "교육 목적으로만 제공됩니다. 의사를 대신하지 않습니다.",
    signal: "케어 신호",
    signalTitle: "유용하고 투명하며 신중함.",
    grounded: "근거 있는 답변",
    groundedDesc: "검색된 증거를 기반으로 합니다.",
    aware: "비상 상황 인식",
    awareDesc: "비상 신호에는 즉각적인 경고가 제공됩니다.",
    familiar: "익숙한 것부터 시작",
    everyday: "일상적인 건강 주제",
    askOwn: "질문하기 →",
    t1: "심장 건강",
    d1: "경고 신호 및 웰빙.",
    t2: "혈압",
    d2: "고혈압에 대한 정보.",
    t3: "당뇨병",
    d3: "일반적인 교육.",
    t4: "통증 및 자세",
    d4: "등, 목, 인체공학.",
    t5: "수면 및 웰빙",
    d5: "건강한 일상.",
    t6: "소화기 건강",
    d6: "소화에 대한 정보.",
    exploreTopic: "탐색 →",
  },
  tr: {
    eyebrow: "Cevaplardan önce kanıt",
    title1: "Kanıta Dayalı",
    title2: "Sağlık Asistanınız",
    desc: "Güvenilir tıbbi kaynaklara dayanan net sağlık bilgileri alın.",
    start: "Sohbet başlat",
    explore: "Konuları keşfet",
    downloadApp: "Uygulamayı İndir",
    downloadAppSub: "Android APK · Hesap Senkronize",
    disclaimer: "Yalnızca eğitim amaçlıdır. Bir doktorun yerini almaz.",
    signal: "Bakım sinyali",
    signalTitle: "Yardımcı, şeffaf, dikkatli.",
    grounded: "Temellendirilmiş cevaplar",
    groundedDesc: "Cevaplar kanıtlara dayanır.",
    aware: "Acil durum farkındalığı",
    awareDesc: "Acil durumlarda hemen uyarı verilir.",
    familiar: "Bildik bir yerden başla",
    everyday: "Günlük sağlık konuları",
    askOwn: "Kendi sorunuzu sorun →",
    t1: "Kalp sağlığı",
    d1: "Uyarı işaretleri ve sağlık.",
    t2: "Kan basıncı",
    d2: "Hipertansiyon hakkında bilgi.",
    t3: "Diyabet",
    d3: "Genel eğitim.",
    t4: "Ağrı ve duruş",
    d4: "Sırt, boyun ve ergonomi.",
    t5: "Uyku ve yaşam",
    d5: "Sağlıklı rutinler.",
    t6: "Sindirim sağlığı",
    d6: "Sindirim hakkında bilgi.",
    exploreTopic: "Keşfet →",
  },
};

export function HomePage({ startChat }: { startChat: (prompt?: string) => void }) {
  const [lang, setLang] = useState(document.documentElement.lang || "en");
  const shouldReduceMotion = useReducedMotion();
  const pageRef = useRef<HTMLElement>(null);
  const heroRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const observer = new MutationObserver(() => setLang(document.documentElement.lang || "en"));
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
    return () => observer.disconnect();
  }, []);

  const t = translations[lang] || translations.en;

  // Scroll-linked physics pipeline (page progress + 3D Hero depth parallax)
  const { scrollYProgress } = useScroll({
    target: pageRef,
    offset: ["start start", "end end"],
  });
  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 110,
    damping: 26,
    mass: 0.5,
  });

  const { scrollYProgress: heroScroll } = useScroll({
    target: heroRef,
    offset: ["start start", "end start"],
  });
  const smoothHeroScroll = useSpring(heroScroll, {
    stiffness: 95,
    damping: 24,
    mass: 0.65,
  });

  const heroTextY = useTransform(smoothHeroScroll, [0, 1], [0, shouldReduceMotion ? 0 : 54]);
  const heroTextRotateX = useTransform(smoothHeroScroll, [0, 1], [0, shouldReduceMotion ? 0 : -7]);
  const heroCardY = useTransform(smoothHeroScroll, [0, 1], [0, shouldReduceMotion ? 0 : -36]);
  const heroCardRotateX = useTransform(smoothHeroScroll, [0, 1], [0, shouldReduceMotion ? 0 : 9]);
  const heroScale = useTransform(smoothHeroScroll, [0, 1], [1, shouldReduceMotion ? 1 : 0.96]);

  // Interactive 3D pointer physics on the Care Signal card
  const tiltX = useMotionValue(0);
  const tiltY = useMotionValue(0);
  const springTiltX = useSpring(tiltX, { stiffness: 180, damping: 20, mass: 0.5 });
  const springTiltY = useSpring(tiltY, { stiffness: 180, damping: 20, mass: 0.5 });

  const handleCardPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (shouldReduceMotion || e.pointerType === "touch") return;
    const rect = e.currentTarget.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width - 0.5;
    const py = (e.clientY - rect.top) / rect.height - 0.5;
    tiltX.set(-py * 11);
    tiltY.set(px * 12);
  };

  const handleCardPointerLeave = () => {
    tiltX.set(0);
    tiltY.set(0);
  };

  const [pwaHint, setPwaHint] = useState<string | null>(null);
  const isAr = lang === "ar";

  const handleInstallPwa = async () => {
    const isStandalone =
      typeof window !== "undefined" &&
      (window.matchMedia?.("(display-mode: standalone)").matches ||
        (window.navigator as { standalone?: boolean }).standalone === true);
    if (isStandalone) {
      setPwaHint(
        isAr
          ? "أنت تستخدم تطبيق Nuvira المثبت بالفعل؛ جميع التحديثات تصلك تلقائياً."
          : "You are already running the installed Nuvira app with automatic live updates."
      );
      return;
    }

    const promptEvent = typeof window !== "undefined" ? window.__nuviraInstallPrompt : undefined;
    if (promptEvent) {
      try {
        await promptEvent.prompt();
        const choice = await promptEvent.userChoice;
        if (choice.outcome === "accepted") {
          window.__nuviraInstallPrompt = undefined;
          setPwaHint(null);
          return;
        }
      } catch {
        // Fall through to manual browser instructions below.
      }
    }

    const isIos = typeof navigator !== "undefined" && /iphone|ipad|ipod/i.test(navigator.userAgent);
    if (isAr) {
      setPwaHint(
        isIos
          ? "على آيفون: اضغط زر المشاركة (Share) بالأسفل ثم اختر «إضافة إلى الشاشة الرئيسية»."
          : "اضغط قائمة المتصفح (⋮) بالأعلى ثم اختر «تثبيت التطبيق / Install app» ليظهر كأيقونة على جهازك."
      );
    } else {
      setPwaHint(
        isIos
          ? "On iPhone/iPad: tap Share at the bottom, then choose 'Add to Home Screen'."
          : "Open your browser menu (⋮) and choose 'Install app' or 'Add to Home screen'."
      );
    }
  };

  const handleDownloadApk = () => {
    const link = document.createElement("a");
    link.href = "/Nuvira.apk";
    link.download = "Nuvira.apk";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const topics = [
    [HeartPulse, t.t1, t.d1],
    [Activity, t.t2, t.d2],
    [Apple, t.t3, t.d3],
    [Dumbbell, t.t4, t.d4],
    [BedDouble, t.t5, t.d5],
    [Brain, t.t6, t.d6],
  ] as const;

  return (
    <main
      ref={pageRef}
      className="premium-page relative animate-cube-in transition-colors duration-300"
      style={{ perspective: 1400 }}
    >
      {/* Elastic scroll progress bar */}
      <motion.div
        aria-hidden="true"
        className="fixed inset-x-0 top-0 z-50 h-[2.5px] origin-left bg-gradient-to-r from-emerald-400 via-teal-300 to-violet-400 shadow-[0_0_12px_rgba(45,212,191,0.7)]"
        style={{ scaleX: smoothProgress }}
      />

      <section
        ref={heroRef}
        className="container-page grid gap-12 py-16 lg:grid-cols-[1.1fr_.9fr] lg:py-24"
        style={{ perspective: 1200 }}
      >
        <motion.div
          initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 24, rotateX: 8 }}
          animate={{ opacity: 1, y: 0, rotateX: 0 }}
          transition={{ duration: 0.85, ease: [0.22, 1, 0.36, 1] }}
          style={{
            y: heroTextY,
            rotateX: heroTextRotateX,
            scale: heroScale,
            transformStyle: "preserve-3d",
          }}
        >
          <p className="eyebrow text-teal-600 dark:text-teal-400">{t.eyebrow}</p>
          <motion.h1
            aria-label={`${t.title1} ${t.title2}`}
            className="font-display mt-4 max-w-3xl text-4xl font-extrabold leading-[1.08] tracking-tight text-white sm:text-6xl"
          >
            <AnimatedWaveText text={t.title1} />{" "}
            <span className="text-teal-600 dark:text-teal-400">
              <AnimatedWaveText text={t.title2} />
            </span>
          </motion.h1>
          <motion.p
            initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 14, filter: "blur(5px)" }}
            animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
            transition={{
              duration: shouldReduceMotion ? 0.15 : 0.7,
              delay: shouldReduceMotion ? 0 : 0.55,
              ease: [0.22, 1, 0.36, 1],
            }}
            className="mt-6 max-w-2xl text-lg leading-8 text-slate-300"
          >
            {t.desc}
          </motion.p>
          <motion.div
            initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 14, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{
              type: "spring",
              stiffness: 140,
              damping: 18,
              delay: shouldReduceMotion ? 0 : 0.75,
            }}
            className="mt-8 flex flex-wrap gap-4"
          >
            <LiquidButton
              variant="primary"
              size="lg"
              className="px-7 py-3 text-base font-bold"
              onClick={() => startChat()}
            >
              <span>{t.start}</span>
              <ArrowRight size={19} className="rtl:-scale-x-100 shrink-0" />
            </LiquidButton>
            <LiquidButton
              variant="secondary"
              size="lg"
              className="px-7 py-3 text-base font-bold"
              onClick={() =>
                document.getElementById("topics")?.scrollIntoView({ behavior: "smooth" })
              }
            >
              <span>{t.explore}</span>
            </LiquidButton>
          </motion.div>
          <p className="mt-6 max-w-xl text-xs leading-5 text-slate-500">{t.disclaimer}</p>
        </motion.div>

        {/* CARE SIGNAL 3D Physics Card + Direct APK Download LiquidButton */}
        <motion.div
          initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 28, rotateY: -10, scale: 0.94 }}
          animate={{ opacity: 1, y: 0, rotateY: 0, scale: 1 }}
          transition={{ type: "spring", stiffness: 120, damping: 18, delay: 0.12 }}
          style={{
            y: heroCardY,
            rotateX: shouldReduceMotion ? 0 : heroCardRotateX,
            perspective: 1200,
          }}
        >
          <motion.div
            onPointerMove={handleCardPointerMove}
            onPointerLeave={handleCardPointerLeave}
            style={{
              rotateX: shouldReduceMotion ? 0 : springTiltX,
              rotateY: shouldReduceMotion ? 0 : springTiltY,
              transformStyle: "preserve-3d",
            }}
            className="premium-glass surface overflow-hidden rounded-3xl p-6 shadow-2xl sm:p-8"
          >
            <div className="flex items-center justify-between" style={{ transform: "translateZ(18px)" }}>
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-teal-700 dark:text-teal-400">
                  {t.signal}
                </p>
                <h2 className="font-display mt-1 text-2xl font-bold text-white">
                  <AnimatedWaveText text={t.signalTitle} />
                </h2>
              </div>
              <motion.span
                whileHover={shouldReduceMotion ? undefined : { rotateY: 18, scale: 1.08 }}
                transition={{ type: "spring", stiffness: 260, damping: 14 }}
                className="rounded-2xl bg-teal-100/80 p-3 text-teal-700 dark:bg-teal-900/50 dark:text-teal-300"
              >
                <ShieldCheck size={32} />
              </motion.span>
            </div>

            <div className="mt-7 space-y-4" style={{ transform: "translateZ(12px)" }}>
              <motion.div
                whileHover={shouldReduceMotion ? undefined : { scale: 1.02, translateZ: 14 }}
                transition={{ type: "spring", stiffness: 260, damping: 18 }}
                className="premium-glass rounded-2xl p-4 shadow-sm"
              >
                <div className="flex gap-3.5">
                  <Sparkles className="mt-0.5 shrink-0 text-teal-600 dark:text-teal-400" size={20} />
                  <div>
                    <h3 className="font-display font-bold text-white">{t.grounded}</h3>
                    <p className="mt-1 text-sm leading-5 text-slate-400">{t.groundedDesc}</p>
                  </div>
                </div>
              </motion.div>

              <motion.div
                whileHover={shouldReduceMotion ? undefined : { scale: 1.02, translateZ: 14 }}
                transition={{ type: "spring", stiffness: 260, damping: 18 }}
                className="premium-glass rounded-2xl p-4 shadow-sm"
              >
                <div className="flex gap-3.5">
                  <Stethoscope className="mt-0.5 shrink-0 text-teal-600 dark:text-teal-400" size={20} />
                  <div>
                    <h3 className="font-display font-bold text-white">{t.aware}</h3>
                    <p className="mt-1 text-sm leading-5 text-slate-400">{t.awareDesc}</p>
                  </div>
                </div>
              </motion.div>

              {/* Dual App Options: Live PWA Install + Direct Android APK Download */}
              <div className="pt-2 space-y-2.5">
                <LiquidButton
                  variant="primary"
                  size="lg"
                  onClick={() => void handleInstallPwa()}
                  className="w-full justify-between rounded-2xl px-5 py-3 text-sm font-bold shadow-[0_10px_28px_-10px_rgba(20,184,166,0.65)]"
                >
                  <span className="flex items-center gap-2.5">
                    <Sparkles size={17} className="shrink-0" />
                    <span>{t.downloadApp}</span>
                  </span>
                  <span className="flex items-center gap-1.5 text-[11px] font-semibold opacity-90">
                    <span className="hidden sm:inline">{t.downloadAppSub}</span>
                    <Download size={15} className="shrink-0" />
                  </span>
                </LiquidButton>

                <LiquidButton
                  variant="nav"
                  size="default"
                  onClick={handleDownloadApk}
                  className="w-full justify-between rounded-2xl border border-teal-400/35 bg-slate-900/70 px-5 py-2.5 text-sm font-semibold text-teal-100 hover:border-teal-300/60"
                >
                  <span className="flex items-center gap-2.5">
                    <Smartphone size={17} className="shrink-0 text-teal-300" />
                    <span>{(t as Record<string, string>).downloadApk || (isAr ? "تحميل ملف Android APK" : "Download Android APK")}</span>
                  </span>
                  <span className="flex items-center gap-1.5 text-[11px] text-teal-300/90">
                    <span className="hidden sm:inline">{(t as Record<string, string>).downloadApkSub || "v1.0.3"}</span>
                    <Download size={15} className="shrink-0" />
                  </span>
                </LiquidButton>

                {pwaHint && (
                  <p className="rounded-xl border border-teal-500/30 bg-teal-950/50 px-3 py-2 text-xs leading-relaxed text-teal-100">
                    {pwaHint}
                  </p>
                )}
              </div>
            </div>
          </motion.div>
        </motion.div>
      </section>

      {/* Scroll-Driven 3D Spring Topics Section */}
      <section
        id="topics"
        className="border-y border-white/10 bg-slate-950/20 py-16 transition-colors duration-300"
        style={{ perspective: 1300 }}
      >
        <div className="container-page">
          <motion.div
            initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 28, rotateX: 12 }}
            whileInView={{ opacity: 1, y: 0, rotateX: 0 }}
            viewport={{ once: false, amount: 0.25 }}
            transition={{ type: "spring", stiffness: 130, damping: 18 }}
          >
            <p className="eyebrow text-teal-600 dark:text-teal-400">{t.familiar}</p>
            <div className="mt-3 flex flex-wrap items-end justify-between gap-4">
              <h2 className="font-display text-3xl font-bold tracking-tight text-white">
                <AnimatedWaveText text={t.everyday} />
              </h2>
              <LiquidButton
                variant="nav"
                size="sm"
                onClick={() => startChat()}
                className="text-sm font-bold text-teal-400"
              >
                {t.askOwn}
              </LiquidButton>
            </div>
          </motion.div>

          <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3" style={{ perspective: 1200 }}>
            {topics.map(([Icon, title, description], idx) => (
              <motion.button
                key={title as string}
                onClick={() => startChat(`Tell me about ${title}.`)}
                initial={
                  shouldReduceMotion
                    ? { opacity: 0 }
                    : {
                        opacity: 0,
                        y: 55,
                        rotateX: 20,
                        rotateY: idx % 2 === 0 ? -8 : 8,
                        scale: 0.9,
                      }
                }
                whileInView={{
                  opacity: 1,
                  y: 0,
                  rotateX: 0,
                  rotateY: 0,
                  scale: 1,
                }}
                viewport={{ once: false, amount: 0.16 }}
                transition={{
                  type: "spring",
                  stiffness: 135,
                  damping: 16,
                  mass: 0.78,
                  delay: shouldReduceMotion ? 0 : (idx % 3) * 0.08,
                }}
                whileHover={
                  shouldReduceMotion
                    ? undefined
                    : {
                        y: -8,
                        scale: 1.025,
                        rotateX: -4,
                        rotateY: idx % 2 === 0 ? 4 : -4,
                      }
                }
                whileTap={shouldReduceMotion ? undefined : { scale: 0.98 }}
                style={{ transformStyle: "preserve-3d" }}
                className="premium-glass group rounded-3xl p-6 text-left rtl:text-right transition-colors hover:border-cyan-300/50 hover:shadow-[0_22px_50px_-18px_rgba(34,211,238,0.35)]"
              >
                <div
                  className="flex h-12 w-12 items-center justify-center rounded-2xl bg-cyan-400/10 text-cyan-300 transition-colors group-hover:bg-cyan-400 group-hover:text-slate-950"
                  style={{ transform: "translateZ(20px)" }}
                >
                  <Icon size={24} />
                </div>
                <h3
                  className="font-display mt-5 text-lg font-bold text-white"
                  style={{ transform: "translateZ(14px)" }}
                >
                  {title as string}
                </h3>
                <p
                  className="mt-2 text-sm leading-6 text-slate-400"
                  style={{ transform: "translateZ(8px)" }}
                >
                  {description as string}
                </p>
                <span className="mt-5 inline-block text-sm font-bold text-teal-700 transition-transform group-hover:translate-x-1 rtl:group-hover:-translate-x-1 dark:text-teal-400">
                  {t.exploreTopic}
                </span>
              </motion.button>
            ))}
          </div>
        </div>
      </section>
    </main>
  );
}
