/* ================================================================
   CHAT HELPERS
   ----------------------------------------------------------------
   Pure, side-effect-free utilities shared across the chat feature:
   RTL/Arabic detection, translation dictionaries, and message-language
   detection.
   ================================================================ */

/* ----------------------------------------------------------------
   RTL DETECTION
   ---------------------------------------------------------------- */

export const isArabic = (text: string) => /[\u0600-\u06FF]/.test(text);

/* ----------------------------------------------------------------
   MESSAGE LANGUAGE DETECTION
   ---------------------------------------------------------------- */

export const detectMessageLanguage = (
  text: string,
  currentAppLang: string
): string => {
  if (!text?.trim()) {
    return currentAppLang === "ar" ? "ar-SA" : "en-US";
  }

  const arabicCount = (text.match(/[\u0600-\u06FF]/g) || []).length;
  const latinCount = (text.match(/[A-Za-z]/g) || []).length;

  /*
   * Arabic gets priority because medical Arabic frequently
   * contains English medical terminology.
   */
  if (arabicCount > 0 && arabicCount >= Math.max(1, latinCount * 0.15)) {
    return "ar-SA";
  }

  return currentAppLang === "ar" ? "ar-SA" : "en-US";
};

/* ----------------------------------------------------------------
   UI TRANSLATIONS (Arabic & English)
   ---------------------------------------------------------------- */

export const translations: Record<string, any> = {
  en: {
    welcomeTitle: "Health Information Intelligence",
    welcomeSub: "Evidence-grounded · Verified clinical safety boundaries",
    newChat: "New conversation",
    thisSession: "Chat History",
    noRecent: "Your past conversations will appear here.",
    placeholder: "Ask a general health question…",
    listening: "Listening now... Speak clearly!",
    pressEnter: "Press Enter for a new line; use Send when ready.",
    prompts: [
      "What are warning signs of a stroke?",
      "How does physical activity support health?",
      "General diet for diabetes?",
    ],
  },

  ar: {
    welcomeTitle: "مركز الذكاء الصحي المتطور",
    welcomeSub: "مبني على الأدلة العلمية · معايير أمان سريري معتمدة",
    newChat: "محادثة جديدة",
    thisSession: "سجل المحادثات",
    noRecent: "محادثاتك السابقة ستظهر هنا.",
    placeholder: "اطرح سؤالاً صحياً...",
    listening: "جاري الاستماع... تحدث بوضوح!",
    pressEnter: "اضغط Enter لسطر جديد، واضغط زر الإرسال عند الانتهاء.",
    prompts: [
      "ما هي علامات السكتة الدماغية؟",
      "كيف تدعم الرياضة صحة القلب؟",
      "النظام الغذائي لمرضى السكري؟",
    ],
  },
};
