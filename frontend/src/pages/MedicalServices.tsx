/*
 * سبب إغلاق صفحة الخدمات الطبية مؤقتاً (DO NOT ENABLE WITHOUT COMPLIANCE):
 * الصفحة مغلقة بقرار أمان وقانوني لأن بيانات الشركاء والأسعار السابقة كانت نموذجاً أولياً غير تعاقدي.
 * نشر أسعار أو إعلان عن خدمات طبية باسم جهات خارجية دون موافقة وزارة الصحة وتعاقد رسمي
 * يخالف قرار المجلس الأعلى لتنظيم الإعلام رقم 9 لسنة 2025، كما يتطلب التعامل مع بيانات المرضى
 * التزاماً كاملاً بقانون حماية البيانات الشخصية رقم 151 لسنة 2020 وتوافر سجل تجاري وبطاقة ضريبية.
 * لا تقم بتغيير SERVICES_LIVE إلى true أو استيراد src/data/services.prototype.ts إلا بعد استكمال التعاقد والترخيص.
 */

import { useEffect, useState } from "react";
import { Clock, Stethoscope } from "lucide-react";
import { LiquidButton } from "../components/LiquidButton";

export const SERVICES_LIVE = false;

const copy = {
  ar: {
    title: "الخدمات الصحية الشريكة (قريباً)",
    description:
      "نعمل على اتفاقيات رسمية مع معامل التحاليل ومراكز الأشعة، وسنعلن عنها هنا عند اكتمال الترخيص والتعاقد",
    button: "قريبًا",
  },
  en: {
    title: "Partner Health Services (Coming Soon)",
    description:
      "We are working on official agreements with medical analysis laboratories and scan centers, and we will announce them here once licensing and contracts are finalized.",
    button: "Coming soon",
  },
} as const;

export function MedicalServices() {
  const [lang, setLang] = useState(document.documentElement.lang || "en");
  const isRtl = lang === "ar";

  useEffect(() => {
    const observer = new MutationObserver(() => {
      setLang(document.documentElement.lang || "en");
    });
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
    return () => observer.disconnect();
  }, []);

  if (!SERVICES_LIVE) {
    const t = isRtl ? copy.ar : copy.en;
    return (
      <main
        className="premium-page flex min-h-[calc(100dvh-10rem)] items-center justify-center px-4 py-16 font-sans"
        dir={isRtl ? "rtl" : "ltr"}
      >
        <section className="premium-glass w-full max-w-xl rounded-3xl border border-white/10 p-8 text-center shadow-2xl sm:p-10">
          <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-teal-500/15 text-teal-300 ring-1 ring-teal-400/25">
            <Stethoscope size={30} />
          </div>
          <h1 className="font-display text-3xl font-black tracking-tight text-white">
            {t.title}
          </h1>
          <p className="mt-4 text-sm leading-7 text-slate-300 sm:text-base">
            {t.description}
          </p>
          <LiquidButton
            variant="ghost"
            disabled
            aria-disabled="true"
            className="mt-7 cursor-not-allowed px-6 py-3 text-sm font-bold text-slate-400 opacity-75"
          >
            <Clock size={16} />
            <span>{t.button}</span>
          </LiquidButton>
        </section>
      </main>
    );
  }

  return null;
}
