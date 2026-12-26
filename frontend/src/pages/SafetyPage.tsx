import { AlertTriangle, BookOpenCheck, ShieldAlert, Stethoscope } from "lucide-react";
import { EmergencyCard } from "../components/EmergencyCard";
import { useState, useEffect } from "react";

const translations: Record<string, any> = {
  en: { eyebrow: "Safety, scope, and transparency", title: "Useful health information needs clear boundaries.", desc: "Nuvira is a health-information service designed to help people read general material from published sources. It is not a clinic, not a doctor, and never a substitute for professional judgement, emergency services, medical evaluation, or individual care.", notDoctor: "Information service only", notDoctorDesc: "Nuvira does not provide medical evaluations, personal plans, or medication doses. Always consult a doctor.", evidence: "Honest sources", evidenceDesc: "Links are shown only when matching published evidence was retrieved. When none is found, Nuvira says so plainly.", emergency: "Emergency first", emergencyDesc: "Potential emergency signals bypass retrieval and model delays and show your local emergency number immediately.", whenToUse: "When to consult a doctor", whenToUseDesc: "Seek urgent care for severe, sudden, persistent, or worsening symptoms. If someone may be experiencing chest pain, stroke signs, severe bleeding, seizures, fainting, or serious breathing difficulty, contact local emergency services immediately." },
  ar: { eyebrow: "الأمان والشفافية", title: "المعلومات الصحية المفيدة تحتاج حدوداً واضحة.", desc: "Nuvira هي خدمة معلومات صحية عامة تساعد على فهم المحتوى الصحي المنشور، وليست عيادة ولا طبيباً ولا بديلاً عن التقييم الطبي أو خدمات الطوارئ.", notDoctor: "خدمة معلومات فقط", notDoctorDesc: "لا يقدم Nuvira تقييماً فردياً ولا خططاً علاجية ولا جرعات دوائية، ويجب دائماً استشارة الطبيب.", evidence: "مصادر أمينة", evidenceDesc: "تُعرض الروابط فقط عند استرجاع أدلة مطابقة. وعند عدم توفر مصدر موثوق، يوضح النظام ذلك صراحةً.", emergency: "الطوارئ أولاً دائماً", emergencyDesc: "إشارات الطوارئ المحتملة تُعالج فوراً قبل أي بحث أو نموذج وتُظهر رقم الطوارئ المحلي لموقعك.", whenToUse: "متى تراجع الطبيب", whenToUseDesc: "اطلب الرعاية العاجلة لأي أعراض شديدة أو مفاجئة أو متفاقمة. وفي حالات ألم الصدر أو علامات السكتة الدماغية أو النزيف الحاد أو صعوبة التنفس، اتصل بخدمات الطوارئ المحلية فوراً." },
  fr: { eyebrow: "Sécurité et transparence", title: "Les informations de santé utiles nécessitent des limites claires.", desc: "Nuvira est un service d'information générale sur la santé, conçu pour aider à comprendre des sources publiées, et non pour remplacer un médecin.", notDoctor: "Service d'information uniquement", notDoctorDesc: "Nuvira ne fournit ni évaluation personnelle ni prescription. Consultez un médecin.", evidence: "Sources honnêtes", evidenceDesc: "Les liens ne sont affichés que lorsque des sources correspondantes sont retrouvées.", emergency: "Urgences d'abord", emergencyDesc: "Les signes d'urgence potentiels affichent immédiatement un avertissement et le numéro d'urgence local.", whenToUse: "Quand consulter un médecin", whenToUseDesc: "Consultez un médecin en urgence pour des symptômes graves ou soudains." },
  de: { eyebrow: "Sicherheit und Transparenz", title: "Nützliche Gesundheitsinformationen brauchen klare Grenzen.", desc: "Nuvira ist ein allgemeiner Gesundheitsinformationsdienst zum Verstehen veröffentlichter Quellen und kein Ersatz für einen Arzt.", notDoctor: "Nur Informationsdienst", notDoctorDesc: "Nuvira stellt keine persönlichen Einschätzungen oder Verordnungen aus. Bitte konsultieren Sie einen Arzt.", evidence: "Ehrliche Quellen", evidenceDesc: "Links werden nur angezeigt, wenn passende Quellen gefunden wurden.", emergency: "Notfall zuerst", emergencyDesc: "Mögliche Notfälle lösen sofort eine Warnung mit der lokalen Notrufnummer aus.", whenToUse: "Wann ärztliche Hilfe benötigt wird", whenToUseDesc: "Suchen Sie bei schweren Symptomen dringend ärztlichen Rat." },
  es: { eyebrow: "Seguridad y transparencia", title: "La información de salud útil necesita límites claros.", desc: "Nuvira es un servicio de información general sobre salud para comprender fuentes publicadas y no sustituye a un médico.", notDoctor: "Solo servicio informativo", notDoctorDesc: "Nuvira no realiza valoraciones personales ni recetas. Consulte siempre a un médico.", evidence: "Fuentes honestas", evidenceDesc: "Solo se muestran enlaces cuando se recuperan fuentes coincidentes.", emergency: "Emergencias primero", emergencyDesc: "Las posibles emergencias muestran de inmediato una alerta y el número local.", whenToUse: "Cuándo consultar a un médico", whenToUseDesc: "Busque atención urgente ante síntomas graves o repentinos." },
  it: { eyebrow: "Sicurezza e trasparenza", title: "Le informazioni sanitarie utili necessitano di limiti chiari.", desc: "Nuvira è un servizio di informazione sanitaria generale per comprendere fonti pubblicate e non sostituisce il medico.", notDoctor: "Solo servizio informativo", notDoctorDesc: "Nuvira non fornisce valutazioni personali né prescrizioni. Consultare sempre un medico.", evidence: "Fonti trasparenti", evidenceDesc: "I link vengono mostrati solo quando si trovano fonti pertinenti.", emergency: "Emergenze prima di tutto", emergencyDesc: "Le possibili emergenze attivano subito un avviso con il numero locale.", whenToUse: "Quando consultare un medico", whenToUseDesc: "Richiedi assistenza urgente per sintomi gravi." },
  ru: { eyebrow: "Безопасность и прозрачность", title: "Полезная информация нуждается в границах.", desc: "Nuvira — информационный сервис о здоровье на основе открытых источников, который не заменяет врача.", notDoctor: "Только информационный сервис", notDoctorDesc: "Nuvira не проводит личную оценку состояния и не назначает лекарства; обратитесь к врачу.", evidence: "Честные источники", evidenceDesc: "Ссылки показываются только при наличии найденных подтверждающих материалов.", emergency: "Экстренная помощь прежде всего", emergencyDesc: "При признаках экстренной ситуации сразу показывается предупреждение и местный номер.", whenToUse: "Когда нужна помощь врача", whenToUseDesc: "При тяжелых или внезапных симптомах обратитесь к врачу." },
  zh: { eyebrow: "安全性和透明度", title: "有用的健康信息需要明确的边界。", desc: "Nuvira 是一项一般健康信息服务，帮助人们理解已发表的来源，不能替代医生。", notDoctor: "仅提供信息服务", notDoctorDesc: "Nuvira 不提供个人评估或用药建议，请咨询医生。", evidence: "如实标注来源", evidenceDesc: "仅在检索到支持内容时显示来源链接。", emergency: "紧急情况优先", emergencyDesc: "潜在紧急情况会立即显示警示和当地急救电话。", whenToUse: "何时咨询医生", whenToUseDesc: "如出现严重或突发症状，请立即就医。" },
  ja: { eyebrow: "安全性と透明性", title: "有用な健康情報には明確な境界が必要です。", desc: "Nuviraは公開された情報源の理解を助ける一般的な健康情報サービスであり、医師の代わりにはなりません。", notDoctor: "情報提供サービス", notDoctorDesc: "Nuviraは個別の判断や処方を行いません。必ず医師にご相談ください。", evidence: "誠実な出典表示", evidenceDesc: "関連する情報が見つかった場合のみリンクを表示します。", emergency: "緊急時を最優先", emergencyDesc: "緊急の兆候がある場合は直ちに警告と地域の緊急番号を表示します。", whenToUse: "医師に相談すべき場合", whenToUseDesc: "重い症状や急な症状がある場合は速やかに受診してください。" },
  ko: { eyebrow: "안전 및 투명성", title: "유용한 건강 정보는 명확한 경계가 필요합니다.", desc: "Nuvira는 공개된 출처를 이해하도록 돕는 일반 건강 정보 서비스이며 의사를 대신하지 않습니다.", notDoctor: "정보 제공 서비스", notDoctorDesc: "Nuvira는 개인적 판단이나 처방을 제공하지 않습니다. 의사와 상담하세요.", evidence: "정직한 출처", evidenceDesc: "일치하는 근거 자료가 검색된 경우에만 링크를 표시합니다.", emergency: "응급 상황 최우선", emergencyDesc: "응급 징후가 감지되면 지체 없이 경고와 지역 응급 번호를 표시합니다.", whenToUse: "의사와 상담해야 할 때", whenToUseDesc: "심각하거나 갑작스러운 증상이 있으면 즉시 의사의 진찰을 받으세요." },
  tr: { eyebrow: "Güvenlik ve şeffaflık", title: "Faydalı sağlık bilgilerinin net sınırlara ihtiyacı vardır.", desc: "Nuvira, yayımlanmış kaynakları anlamaya yardımcı olan genel bir sağlık bilgi hizmetidir ve doktorun yerini almaz.", notDoctor: "Yalnızca bilgi hizmeti", notDoctorDesc: "Nuvira kişisel değerlendirme veya reçete sunmaz; mutlaka bir doktora danışın.", evidence: "Dürüst kaynaklar", evidenceDesc: "Bağlantılar yalnızca eşleşen kaynak bulunduğunda gösterilir.", emergency: "Önce acil durum", emergencyDesc: "Olası acil durum sinyallerinde gecikmesiz uyarı ve yerel acil numara gösterilir.", whenToUse: "Ne zaman doktora başvurulmalı", whenToUseDesc: "Şiddetli veya ani belirtilerde derhal doktora başvurun." }
};

export function SafetyPage() {
  const [lang, setLang] = useState(document.documentElement.lang || 'en');
  useEffect(() => {
    const observer = new MutationObserver(() => setLang(document.documentElement.lang || 'en'));
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
    return () => observer.disconnect();
  }, []);
  const t = translations[lang] || translations.en;

  return (
    <main className="premium-page container-page py-12 sm:py-16 animate-cube-in transition-colors duration-300">
      <p className="eyebrow text-teal-600 dark:text-teal-400">{t.eyebrow}</p>
      <h1 className="mt-3 max-w-3xl text-4xl font-black tracking-tight text-slate-900 dark:text-white sm:text-5xl">{t.title}</h1>
      <p className="mt-5 max-w-3xl text-lg leading-8 text-slate-600 dark:text-slate-300">{t.desc}</p>
      <div className="mt-10"><EmergencyCard arabic={lang === "ar"} /></div>
      <section className="mt-10 grid gap-6 md:grid-cols-3">
        <article className="premium-glass surface p-7 rounded-3xl hover:border-teal-300 dark:hover:border-teal-600 transition-colors">
          <Stethoscope className="text-teal-600 dark:text-teal-400" size={28} />
          <h2 className="mt-4 text-lg font-bold text-slate-900 dark:text-white">{t.notDoctor}</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600 dark:text-slate-400">{t.notDoctorDesc}</p>
        </article>
        <article className="premium-glass surface p-7 rounded-3xl hover:border-teal-300 dark:hover:border-teal-600 transition-colors">
          <BookOpenCheck className="text-teal-600 dark:text-teal-400" size={28} />
          <h2 className="mt-4 text-lg font-bold text-slate-900 dark:text-white">{t.evidence}</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600 dark:text-slate-400">{t.evidenceDesc}</p>
        </article>
        <article className="premium-glass surface p-7 rounded-3xl hover:border-teal-300 dark:hover:border-teal-600 transition-colors">
          <ShieldAlert className="text-teal-600 dark:text-teal-400" size={28} />
          <h2 className="mt-4 text-lg font-bold text-slate-900 dark:text-white">{t.emergency}</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600 dark:text-slate-400">{t.emergencyDesc}</p>
        </article>
      </section>
      <section className="mt-10 rounded-3xl border border-amber-200 dark:border-amber-900/50 bg-amber-50/70 dark:bg-amber-900/10 p-7 shadow-sm">
        <div className="flex gap-4">
          <AlertTriangle className="shrink-0 text-amber-600 dark:text-amber-500 mt-0.5" size={24} />
          <div>
            <h2 className="font-bold text-amber-950 dark:text-amber-400 text-lg">{t.whenToUse}</h2>
            <p className="mt-2 max-w-3xl text-sm leading-7 text-amber-900/90 dark:text-amber-200/80">{t.whenToUseDesc}</p>
          </div>
        </div>
      </section>
    </main>
  );
}