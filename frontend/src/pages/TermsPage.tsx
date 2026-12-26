import { FileText, Lock, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";

export const TERMS_STORAGE_KEY = "nuvira_terms_accepted_at";
export const TERMS_VERSION = "2026-12";

export const termsContent = {
  ar: {
    eyebrow: "الشروط وإشعار الخصوصية",
    title: "ما هي خدمة Nuvira وكيف نتعامل مع بياناتك",
    updated: "آخر تحديث: ديسمبر ٢٠٢٦",
    sections: [
      {
        heading: "١. ما هي الخدمة، وما ليست عليه",
        body: "Nuvira هي خدمة معلومات صحية عامة تساعدك على فهم الموضوعات الصحية اليومية وعرض روابط لمصادر منشورة. Nuvira ليست خدمة طبية، وليست طبيباً، وليست عيادة، ولا تقدم تشخيصاً لحالتك، ولا توصي بخطة علاج أو دواء أو جرعة شخصية، ولا تغني أبداً عن مراجعة الطبيب. في أي حالة طارئة اتصل بخدمات الطوارئ المحلية فوراً.",
      },
      {
        heading: "٢. استقلالية المصادر وعدم وجود تبعية",
        body: "تُعرض أسماء الجهات الصحية والطبية المنشورة (مثل منظمة الصحة العالمية، مايو كلينك، وزارة الصحة السعودية، هيئة الصحة البريطانية NHS، أو MedlinePlus) بصفتها مصادر للمعلومات مع روابط صفحاتها فقط. خدمة Nuvira غير تابعة لأي من هذه الجهات ولا تُدار من قِبلها ولا تحمل اعتماداً أو توصية منها.",
      },
      {
        heading: "٣. البيانات التي يتم تخزينها ومدة الاحتفاظ بها",
        body: "عند إنشاء حساب أو استخدام المحادثة، يُحفظ بريدك الإلكتروني وسجل محادثاتك في قاعدة البيانات المرتبطة بحسابك حتى تتمكن من الرجوع إليها، ويمكنك حذف أي محادثة في أي وقت من الشريط الجانبي. كما يُحفظ محلياً في متصفحك اختيار اللغة وتاريخ ووقت موافقتك على هذه الشروط، ونسخة محادثات مرتبطة بمعرّف حسابك. لا نبيع بياناتك ولا نشاركها لأغراض إعلانية، وتُعالج بيانات الصوت المؤقتة أو عدادات الطلبات في الذاكرة لفترة وجيزة فقط.",
      },
    ],
    acceptedBanner: "تم قبول الشروط وإشعار الخصوصية بتاريخ:",
  },
  en: {
    eyebrow: "Terms & Privacy Notice",
    title: "What Nuvira is, what it is not, and how data is handled",
    updated: "Last updated: December 2026",
    sections: [
      {
        heading: "1. What this service is, and what it is not",
        body: "Nuvira is a general health information service that helps you read about everyday health topics and opens links to published reference pages. Nuvira is NOT a medical service, NOT a doctor, and NOT a clinic. It does not diagnose any condition, does not recommend personal treatment plans, medications, or doses, and is not a substitute for consulting a doctor. In an emergency, contact your local emergency services immediately.",
      },
      {
        heading: "2. Independent sources and no affiliation",
        body: "Publisher names (such as the World Health Organization, Mayo Clinic, the Saudi Ministry of Health, NHS, or MedlinePlus) appear solely as attributed links to external information pages. Nuvira is not operated by, endorsed by, sponsored by, or affiliated with any of these organizations.",
      },
      {
        heading: "3. Data stored and how long it is kept",
        body: "When you sign in and use the chat, your email address, account conversations, and message feedback are stored in your account database so you can access them across sessions; you can delete any conversation at any time from the sidebar. Your browser also stores your language preference, your Terms acceptance timestamp, and account-scoped session history locally. Temporary text-to-speech audio and rate-limit counters are held briefly in memory only. We do not sell personal data.",
      },
    ],
    acceptedBanner: "Terms and Privacy Notice accepted on:",
  },
} as const;

export function TermsPage() {
  const [lang, setLang] = useState(document.documentElement.lang || "en");
  const isRtl = lang === "ar";
  const acceptedAt =
    typeof window !== "undefined" ? localStorage.getItem(TERMS_STORAGE_KEY) : null;

  useEffect(() => {
    const observer = new MutationObserver(() => {
      setLang(document.documentElement.lang || "en");
    });
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["lang"],
    });
    return () => observer.disconnect();
  }, []);

  const t = isRtl ? termsContent.ar : termsContent.en;
  const icons = [ShieldCheck, FileText, Lock];

  return (
    <main
      className="premium-page container-page py-12 sm:py-16"
      dir={isRtl ? "rtl" : "ltr"}
    >
      <p className="eyebrow text-teal-600 dark:text-teal-400">{t.eyebrow}</p>
      <h1 className="mt-3 max-w-3xl text-3xl font-black tracking-tight text-white sm:text-4xl">
        {t.title}
      </h1>
      <p className="mt-2 text-xs font-medium text-slate-400">{t.updated}</p>

      {acceptedAt && (
        <div className="mt-6 rounded-2xl border border-teal-500/30 bg-teal-500/10 px-4 py-3 text-xs text-teal-200">
          <span className="font-semibold">{t.acceptedBanner}</span>{" "}
          <span dir="ltr">{new Date(acceptedAt).toLocaleString()}</span>
        </div>
      )}

      <div className="mt-8 grid gap-6">
        {t.sections.map((section, idx) => {
          const Icon = icons[idx % icons.length];
          return (
            <section
              key={section.heading}
              className="premium-glass surface rounded-3xl p-6 sm:p-8"
            >
              <div className="flex items-start gap-3.5">
                <Icon className="mt-0.5 shrink-0 text-teal-400" size={22} />
                <div>
                  <h2 className="text-lg font-bold text-white">{section.heading}</h2>
                  <p className="mt-2 text-sm leading-7 text-slate-300">
                    {section.body}
                  </p>
                </div>
              </div>
            </section>
          );
        })}
      </div>
    </main>
  );
}
