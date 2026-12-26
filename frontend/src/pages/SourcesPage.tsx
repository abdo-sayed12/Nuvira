import { ExternalLink, Globe, ArrowRight } from "lucide-react";
import { useState, useEffect } from "react";
import { motion } from "framer-motion";

const translations: Record<string, any> = {
  en: {
    title: "Published Health Information Sources",
    subtitle: "Independent external publishers whose pages Nuvira may link to as information sources. Nuvira is not operated by, endorsed by, or affiliated with any of these organizations.",
    visitOfficial: "Open Source Index",
    badge: "Independent External Sources",
  },
  ar: {
    title: "مصادر المعلومات الصحية",
    subtitle: "جهات نشر مستقلة قد يعرض نوفيرا روابط لصفحاتها كمصادر للمعلومات فقط. نوفيرا غير تابعة لأي من هذه الجهات ولا تُدار من قِبلها ولا تحمل اعتماداً منها.",
    visitOfficial: "فتح صفحة المصدر",
    badge: "مصادر معلومات مستقلة",
  }
};

/* The publishers Nuvira actually cites. Each card opens that publisher's own
   health-information index, and every answer links to the exact page it used. */
const topMedicalSources = [
  {
    name: "World Health Organization (WHO)",
    nameAr: "منظمة الصحة العالمية",
    desc: "Fact sheets and guidance on the health topics Nuvira answers.",
    descAr: "صحائف الوقائع والإرشادات في المواضيع الصحية التي يجيب عنها نوفيرا.",
    url: "https://www.who.int/health-topics",
  },
  {
    name: "MedlinePlus (U.S. National Library of Medicine)",
    nameAr: "ميدلاين بلس (المكتبة الوطنية الأمريكية للطب)",
    desc: "Plain-language health information from the world's largest medical library.",
    descAr: "معلومات صحية بلغة مبسطة من أكبر مكتبة طبية في العالم.",
    url: "https://medlineplus.gov/healthtopics.html",
  },
  {
    name: "Mayo Clinic",
    nameAr: "مايو كلينك",
    desc: "General health overview pages on symptoms and conditions from Mayo Clinic.",
    descAr: "صفحات معلومات صحية عامة حول الأعراض والحالات من مايو كلينك.",
    url: "https://www.mayoclinic.org/diseases-conditions",
  },
  {
    name: "NHS (UK)",
    nameAr: "هيئة الصحة البريطانية (NHS)",
    desc: "General health condition overviews and guidance on when to seek medical advice, from the NHS.",
    descAr: "نظرة عامة على الحالات الصحية ومتى تطلب المشورة الطبية، من هيئة الصحة البريطانية.",
    url: "https://www.nhs.uk/conditions/",
  },
  {
    name: "Saudi Ministry of Health",
    nameAr: "وزارة الصحة السعودية",
    desc: "Arabic awareness pages on chronic and common conditions.",
    descAr: "صفحات توعية عربية عن الأمراض المزمنة والشائعة.",
    url: "https://www.moh.gov.sa/awarenessplateform/Pages/default.aspx",
  },
  {
    name: "MSD Manual (Arabic)",
    nameAr: "دليل MSD الطبي (بالعربية)",
    desc: "The Arabic edition of the MSD Manual, for symptom and disorder overviews.",
    descAr: "النسخة العربية من دليل MSD، لنظرات عامة عن الأعراض والاضطرابات.",
    url: "https://www.msdmanuals.com/ar/home",
  },
  {
    name: "Saudi Food & Drug Authority",
    nameAr: "الهيئة العامة للغذاء والدواء (السعودية)",
    desc: "Official drug safety notices and recalls.",
    descAr: "تنبيهات سلامة الأدوية والاستدعاءات الرسمية.",
    url: "https://www.sfda.gov.sa/ar",
  },
];

export function SourcesPage() {
  const [lang, setLang] = useState(document.documentElement.lang || 'en');
  useEffect(() => {
    const observer = new MutationObserver(() => setLang(document.documentElement.lang || 'en'));
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
    return () => observer.disconnect();
  }, []);
  
  const t = translations[lang] || translations.en;

  /* One row, one card per publisher. Three rows of the same seven cards put the
     same source on screen twice with the same number, which reads as a bug on
     the page that is supposed to establish credibility. */

  const MarqueeRow = ({ items, direction, speed }: { items: typeof topMedicalSources, direction: 'left' | 'right', speed: number }) => (
    <div className="flex w-full overflow-hidden" dir="ltr">
      <div 
        className={`flex gap-4 sm:gap-6 px-2 sm:px-3 min-w-max will-change-transform ${direction === 'left' ? 'animate-marquee-left' : 'animate-marquee-right'}`}
        style={{ animationDuration: `${speed}s` }}
      >
        {[...items, ...items].map((source, i) => (
          <a 
            key={i} 
            href={source.url} 
            target="_blank" 
            rel="noopener noreferrer"
            dir={lang === 'ar' ? 'rtl' : 'ltr'}
            className="flex-shrink-0 w-[280px] h-[300px] sm:w-[320px] sm:h-[360px] bg-slate-900/80 hover:bg-slate-800 border border-slate-700/50 rounded-[2rem] p-6 sm:p-8 flex flex-col justify-between transition-all duration-300 hover:shadow-[0_0_40px_rgba(45,212,191,0.15)] hover:border-teal-500/40 group cursor-pointer"
          >
            <div>
              <div className="flex items-center justify-between mb-5">
                <span className="w-10 h-10 rounded-2xl bg-slate-800 text-teal-400 flex items-center justify-center font-bold text-sm border border-slate-700/50 group-hover:bg-teal-950/50 transition-colors">
                  #{ (topMedicalSources.findIndex(s => s.name === source.name) + 1) }
                </span>
                <ExternalLink size={20} className="text-slate-500 group-hover:text-teal-400 transition-colors" />
              </div>
              <h3 className="text-xl sm:text-2xl font-black text-slate-200 group-hover:text-white leading-tight">
                {lang === "ar" ? source.nameAr : source.name}
              </h3>
            </div>
            
            <div>
              <p className="text-sm text-slate-400 line-clamp-3 mb-5">
                {lang === "ar" ? source.descAr : source.desc}
              </p>
              <div className="flex items-center gap-2 text-xs font-bold text-teal-500 uppercase tracking-widest">
                <span>{t.visitOfficial}</span>
                <ArrowRight size={14} className="rtl:-scale-x-100 group-hover:translate-x-2 transition-transform" />
              </div>
            </div>
          </a>
        ))}
      </div>
    </div>
  );

  return (
    <main className="relative w-full min-h-[calc(100vh-64px)] bg-[#020617] flex flex-col font-sans py-12 overflow-hidden">
      
      {/* Title Section */}
      <motion.div
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
        className="relative z-20 mb-10 flex-shrink-0 px-4 text-center"
      >
        <span className="mb-4 inline-flex items-center gap-2 rounded-full border border-teal-500/20 bg-teal-500/10 px-4 py-2 text-xs font-bold uppercase tracking-wider text-teal-400 shadow-[0_0_20px_rgba(45,212,191,0.1)] backdrop-blur-md">
          <Globe size={14} /> {t.badge}
        </span>
        <h1 className="mb-4 bg-gradient-to-r from-white via-teal-100 to-cyan-200 bg-clip-text text-4xl font-black tracking-tight text-transparent sm:text-5xl lg:text-6xl">
          {t.title}
        </h1>
        <p className="mx-auto max-w-2xl text-base leading-relaxed text-slate-400 sm:text-lg">
          {t.subtitle}
        </p>
      </motion.div>

      {/* Marquee Rows Container */}
      <div className="relative z-10 flex flex-col gap-4 sm:gap-6 pause-on-hover flex-grow justify-center py-4">
        {/* Left/Right Fade Gradients */}
        <div className="absolute inset-y-0 left-0 w-16 sm:w-48 bg-gradient-to-r from-[#020617] to-transparent z-20 pointer-events-none"></div>
        <div className="absolute inset-y-0 right-0 w-16 sm:w-48 bg-gradient-to-l from-[#020617] to-transparent z-20 pointer-events-none"></div>

        <MarqueeRow items={topMedicalSources} direction="left" speed={70} />
      </div>

      <style>{`
        @keyframes marqueeLeft {
          0% { transform: translateX(0); }
          100% { transform: translateX(-50%); }
        }
        @keyframes marqueeRight {
          0% { transform: translateX(-50%); }
          100% { transform: translateX(0); }
        }
        .animate-marquee-left {
          animation: marqueeLeft linear infinite;
        }
        .animate-marquee-right {
          animation: marqueeRight linear infinite;
        }
        /* Pause all animations when hovering anywhere over the container */
        .pause-on-hover:hover .animate-marquee-left,
        .pause-on-hover:hover .animate-marquee-right {
          animation-play-state: paused !important;
        }
      `}</style>
    </main>
  );
}