/*
 * تحذير هام: هذه البيانات وهمية ومخصصة للتصميم والأغراض النموذجية الأولية فقط (Prototype Data Only).
 * يُحظر تماماً نشرها أو استيرادها أو تفعيلها في البيئة الحية قبل استيفاء جميع المتطلبات التالية:
 * 1. استخراج سجل تجاري وبطاقة ضريبية سارية للكيان المالك للمنصة.
 * 2. وجود اتفاقية أو عقد رسمي موقّع مع كل معمل أو مركز أشعة أو عيادة مذكورة.
 * 3. مراجعة قانونية كاملة لصياغة الإعلان والخدمات الطبية طبقاً لقرار المجلس الأعلى لتنظيم الإعلام رقم 9 لسنة 2025،
 *    والالتزام الكامل بضوابط حماية البيانات الشخصية للمرضى وفق قانون حماية البيانات رقم 151 لسنة 2020.
 * 4. صدور قرار تشغيل صريح ومكتوب من المالك بتفعيل الصفحة بعد مراجعة الموافقات الرسمية.
 */

export type LocalizedText = { ar: string; en: string };

export type PrototypeProvider =
  | {
      id: number;
      name: LocalizedText;
      type: "lab" | "scan" | "clinic";
      description: LocalizedText;
      bookingType: "online";
      basePrice: number;
      rating: string;
    }
  | {
      id: number;
      name: LocalizedText;
      type: "lab" | "scan" | "clinic";
      description: LocalizedText;
      bookingType: "phone";
      phone: string;
      rating: string;
    };

export const PROTOTYPE_ADMIN_WHATSAPP =
  (import.meta as { env?: Record<string, string | undefined> }).env?.VITE_SERVICES_WHATSAPP_NUMBER ?? "";

export const prototypeProviders: PrototypeProvider[] = [
  {
    id: 1,
    name: { ar: "معامل البرج", en: "Al Borg Labs" },
    type: "lab",
    description: {
      ar: "باقة تحاليل الاطمئنان الشامل (صورة دم، سكر، كبد، كلى).",
      en: "Comprehensive Checkup (CBC, Blood Sugar, Liver, Kidney).",
    },
    bookingType: "online",
    basePrice: 200,
    rating: "4.9",
  },
  {
    id: 2,
    name: { ar: "معامل المختبر", en: "Al Mokhtabar Labs" },
    type: "lab",
    description: {
      ar: "تحاليل الغدة الدرقية والهرمونات والفيتامينات.",
      en: "Thyroid, Hormones, and Vitamins tests.",
    },
    bookingType: "online",
    basePrice: 350,
    rating: "4.8",
  },
  {
    id: 3,
    name: { ar: "معامل ألفا", en: "Alfa Labs" },
    type: "lab",
    description: {
      ar: "باقة دلالات الأورام والتحاليل المناعية المتقدمة.",
      en: "Tumor markers and advanced immunity profiles.",
    },
    bookingType: "online",
    basePrice: 450,
    rating: "4.7",
  },
  {
    id: 4,
    name: { ar: "معامل كايرو لاب", en: "Cairo Lab" },
    type: "lab",
    description: {
      ar: "تحاليل الحساسية واختبارات ما قبل الزواج الشاملة.",
      en: "Allergy testing and premarital comprehensive checkups.",
    },
    bookingType: "phone",
    phone: "19400",
    rating: "4.6",
  },
  {
    id: 5,
    name: { ar: "رويال لاب", en: "Royal Lab" },
    type: "lab",
    description: {
      ar: "تحاليل السكر التراكمي ووظائف الكبد والكلى السريعة.",
      en: "HbA1c, fast liver and kidney functions tests.",
    },
    bookingType: "online",
    basePrice: 280,
    rating: "4.8",
  },
  {
    id: 6,
    name: { ar: "مركز كايرو سكان", en: "Cairo Scan" },
    type: "scan",
    description: {
      ar: "أشعة مقطعية وموجات فوق صوتية بأحدث الأجهزة.",
      en: "CT Scans and Ultrasound with the latest technology.",
    },
    bookingType: "online",
    basePrice: 500,
    rating: "4.8",
  },
  {
    id: 7,
    name: { ar: "ألفا سكان", en: "Alfa Scan" },
    type: "scan",
    description: {
      ar: "أشعة رنين مغناطيسي (MRI) عالية الدقة المفتوحة.",
      en: "High-resolution Open MRI scans.",
    },
    bookingType: "online",
    basePrice: 900,
    rating: "4.9",
  },
  {
    id: 8,
    name: { ar: "تكنو سكان", en: "Techno Scan" },
    type: "scan",
    description: {
      ar: "أشعة بانوراما أسنان، وماموجرام رقمي للسيدات.",
      en: "Dental Panorama and Digital Mammogram.",
    },
    bookingType: "phone",
    phone: "19234",
    rating: "4.7",
  },
  {
    id: 9,
    name: { ar: "مركز النيل للأشعة", en: "Nile Scan" },
    type: "scan",
    description: {
      ar: "مسح ذري بوزيتروني (PET/CT) وأشعة تداخلية.",
      en: "PET/CT and Interventional Radiology scans.",
    },
    bookingType: "online",
    basePrice: 1500,
    rating: "4.8",
  },
  {
    id: 10,
    name: { ar: "مركز مصر للأشعة", en: "Misr Radiology Center" },
    type: "scan",
    description: {
      ar: "موجات فوق صوتية ودوبلر ملون على الأوعية الدموية.",
      en: "Ultrasound and Color Doppler on blood vessels.",
    },
    bookingType: "online",
    basePrice: 650,
    rating: "4.6",
  },
  {
    id: 11,
    name: { ar: "عيادة د. مجدي يعقوب (مركز أسوان)", en: "Dr. Magdi Yacoub Clinic" },
    type: "clinic",
    description: {
      ar: "استشاري جراحات القلب والأوعية الدموية.",
      en: "Consultant of Cardiovascular Surgery.",
    },
    bookingType: "phone",
    phone: "19731",
    rating: "5.0",
  },
  {
    id: 12,
    name: { ar: "مستشفى كليوباترا", en: "Cleopatra Hospital" },
    type: "clinic",
    description: {
      ar: "كشف استشاري الباطنة والجهاز الهضمي والمناظير.",
      en: "Internal Medicine and Gastroenterology consultants.",
    },
    bookingType: "online",
    basePrice: 400,
    rating: "4.8",
  },
  {
    id: 13,
    name: { ar: "مستشفى دار الفؤاد", en: "Dar Al Fouad Hospital" },
    type: "clinic",
    description: {
      ar: "كشف استشاري أمراض المخ والأعصاب والعمود الفقري.",
      en: "Neurology and Spine Surgery consultants.",
    },
    bookingType: "online",
    basePrice: 550,
    rating: "4.9",
  },
  {
    id: 14,
    name: { ar: "مستشفى السعودي الألماني", en: "Saudi German Hospital" },
    type: "clinic",
    description: {
      ar: "كشف استشاري جراحة العظام وإصابات الملاعب المتقدمة.",
      en: "Orthopedic Surgery and Sports Injuries.",
    },
    bookingType: "online",
    basePrice: 600,
    rating: "4.7",
  },
  {
    id: 15,
    name: { ar: "عيادات أندلسية", en: "Andalusia Clinics" },
    type: "clinic",
    description: {
      ar: "كشف طب الأطفال وحديثي الولادة ورعاية المبتسرين.",
      en: "Pediatrics, Neonatology, and Premature Care.",
    },
    bookingType: "phone",
    phone: "16781",
    rating: "4.8",
  },
  {
    id: 16,
    name: { ar: "مستشفى السلام الدولي", en: "As-Salam International Hospital" },
    type: "clinic",
    description: {
      ar: "كشف استشاري أمراض الصدر والجهاز التنفسي.",
      en: "Pulmonology and Respiratory System consultants.",
    },
    bookingType: "online",
    basePrice: 700,
    rating: "4.9",
  },
];
