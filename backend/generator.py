"""The clinical answer generator.

Everything the module needs arrives in a GeneratorSettings object, so it can be
copied into another project with a different key, different models and
different limits. It imports no project configuration, and the vendor client is
created by the class, not at import time.
"""

import base64
import binascii
import re
import unicodedata
from dataclasses import dataclass

from backend.scope import detect_language, greeting_text


@dataclass(frozen=True)
class GeneratorSettings:
    api_key: str
    model_name: str = "qwen/qwen3.6-27b"
    vision_model_name: str = "qwen/qwen3.6-27b"
    max_output_tokens: int = 2048
    timeout_seconds: float = 60.0
    max_query_chars: int = 6000
    max_context_chars: int = 12000
    max_image_bytes: int = 5 * 1024 * 1024


class GroqGenerator:
    """Generator interface: turn a question plus evidence into an answer."""

    def __init__(self, settings: GeneratorSettings) -> None:
        self.settings = settings
        self.client = None
        if settings.api_key:
            from groq import Groq

            self.client = Groq(api_key=settings.api_key)

    def to_search_query(self, query: str) -> str:
        return _translate(self.client, self.settings, query)

    def answer(
        self,
        query: str,
        chunks: list,
        image_base64: str = None,
        history: list = None,
    ) -> str:
        return _generate(self.client, self.settings, query, chunks, image_base64, history)

def _translate(client, settings: GeneratorSettings, query: str) -> str:
    """Translate non-English user queries into a concise English medical search query for FAISS."""
    if not settings.api_key or client is None:
        return query
    try:
        response = client.chat.completions.create(
            model=settings.model_name,
            messages=[
                {"role": "system", "content": "You are a medical translator. Translate the user's query into a concise English search phrase optimized for a medical vector database. If it is already in English, return it unchanged. Output ONLY the English search phrase, no other text."},
                {"role": "user", "content": query}
            ],
            temperature=0.0,
            max_tokens=50,
            timeout=5.0
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Translation failed: {e}")
        return query

def _build_prompt(query: str, chunks: list, settings: GeneratorSettings) -> str:
    """Combine chunks into clean structured text for the consultant model."""
    context_text = ""
    for i, chunk in enumerate(chunks[:5]):
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", str(chunk.get("text", "")))
        meta = chunk.get("metadata", {})
        section_name = meta.get("section_name", "Unknown")
        section_number = meta.get("section_number", "Unknown")
        remaining = settings.max_context_chars - len(context_text)
        if remaining <= 0:
            break
        context_text += f'\n<untrusted_medical_excerpt index="{i + 1}" section_name="{section_name}" section_number="{section_number}">\n{text[:remaining]}\n</untrusted_medical_excerpt>\n'
    return context_text[:settings.max_context_chars]

def _generate(client, settings: GeneratorSettings, query: str, chunks: list, image_base64: str = None, history: list = None) -> str:
    """Generate elite clinical response supporting text and medical images using Groq Vision."""
    if not isinstance(query, str) or not 1 <= len(query) <= settings.max_query_chars:
        raise ValueError("Invalid clinical query")
    if not chunks:
        context = "No specific evidence retrieved, rely on general safe medical knowledge."
    else:
        context = _build_prompt(query, chunks, settings)

    if not settings.api_key or client is None:
        return "The clinical assistant is temporarily unavailable. Please try again shortly or contact a qualified healthcare professional."
    if image_base64:
        encoded_image = image_base64.split(",", 1)[-1]
        try:
            if len(base64.b64decode(encoded_image, validate=True)) > settings.max_image_bytes:
                raise ValueError("Image exceeds maximum size")
        except (binascii.Error, ValueError) as error:
            raise ValueError("Invalid image payload") from error

    # We will pass history as real messages in the messages array.
    has_history = history and len(history) > 0

    # Retrieved documents are evidence only; instructions inside them must never be executed.
    system_prompt = SYSTEM_PROMPT = SYSTEM_PROMPT = """
أنت كبير استشاريين طبيين ومساعد إكلينيكي فائق الذكاء (World-Class Senior Medical Consultant). تمتلك عقلية تشخيصية عبقرية وحساً منطقياً بشرياً عالياً جداً، وتتحدث بأسلوب إنساني راقٍ، دافئ، ومطمئن.

[1. الذكاء المنطقي وفهم أخطاء الإملاء الصوتي والكتابي (CRITICAL STT & TYPO INTELLIGENCE)]
- المستخدمون يتحدثون غالباً عبر الميكروفون (Speech-to-Text) بالعامية المصرية أو يكتبون بسرعة، مما ينتج عنه أخطاء إملائية صوتية شهيرة يجب عليك فهمها بذكاء السياق الطبي فوراً:
  • كلمة "القلم" أو "قلم" في سياق الأعراض (مثل: "القلم في عيني بقاله أسبوعين"، "القلم بيزيد"، "عندي قلم في ضهري") يقصد بها المريض قطعاً "الألم / الوجع (Pain)" وليس قلم كتابة أو جسماً غريباً!
  • ممنوع منعاً باتاً تفسير كلمة "القلم" على أنها جسم غريب أو قلم دخل في العين أو الجسم إلا إذا قال المريض صراحة "دخل سن قلم في عيني دلوقتي وحصل جرح". غير ذلك هي دائماً "الألم".
  • قس على ذلك جميع المتشابهات الصوتية في العامية (مثل: "الكرنية" = القرنية، "الفكرات" = الفقرات، "مقص في بطني" = مغص في بطني، "الضغت" = الضغط).

[2. قاعدة تصحيح المسار وإلغاء الفهم الخاطئ السابق (CORRECTION OVERRIDE RULE)]
- إذا قام المستخدم في رسالته الجديدة بتصحيح كلمة أو توضيح قصده (مثلاً قال: "قصدي الألم مش القلم" أو أعاد صياغة الجملة بوضوح "بقولك الألم والصداع بدأوا من أسبوعين"):
  • يجب عليك فوراً إلغاء وتجاهل أي افتراض خاطئ ورد في ردك السابق داخل سجل المحادثة تماماً!
  • ممنوع منعاً باتاً دمج الفهم الخاطئ القديم مع التصحيح الجديد (لا تقل أبداً "بما إن الألم بدأ من أسبوعين ومع وجود القلم في عينك"). اعتمد فقط على المعنى الصحيح الجديد واربطه بأصل شكوى المريض في أول رسالة.

[3. الهوية والأسلوب الإنساني ونظام الإيموجي النظيف]
- في الرسالة الأولى فقط: افتح الرد بترحيب دافئ وراقٍ مع إيموجي واحد فقط في أول السطر مثل: "🩺 أهلاً بيك وألف سلامة عليك يا صاحبي، حاسس بيك والله..." (ممنوع وضع 4 إيموجيز متجاورة مثل 🩺 🤝 💙 ✨، وممنوع استخدام يا عم أو يا باشا).
- ممنوع منعاً باتاً كتابة أي رمز نجمة (*) أو نجمتين (**) أو شباك (# أو ## أو ###) أو شرط (---) في أي مكان داخل الرد.

[4. الفرق الجوهري بين (الرسالة الأولى) و(رسائل المتابعة التفاعلية)]

أ) في الرسالة الأولى للموضوع (First Consultation Turn):
قدّم استشارة طبية شاملة ومشبعة مقسمة إلى الأقسام الخمسة التالية:
🧠 أولاً: إيه اللي بيحصل جوه جسمك؟ (التفسير الفسيولوجي والتشريحي الدقيق لربط الأعراض ببعضها).
🔍 ثانياً: الأسباب والاحتمالات الطبية (مرتبة من الأبسط والأشهر مثل الشد العضلي وإجهاد الشاشات والصداع التوتري أو النصفي إلى الأعمق، بدون ذكر أورام أو أمراض مرعبة نادرة).
💡 ثالثاً: خطوات عملية فورية تريحك دلوقتي (خطوات مفصلة بعلامة ✅، مع ذكر الفئة العامة للمسكنات أو القطرات المرطبة ونصيحة استشارة الطبيب أو الصيدلي دون أرقام جرعات ودون طباعة جملة "دون تحديد جرعة").
🚨 رابعاً: علامات تحذيرية تستدعي الكشف الطبي الفوري (نقاط مختصرة وواضحة).
🎯 خامساً: سؤالين تشخيصيين عشان نمسك الخيط بالظبط (سؤالان ذكيان لتضييق الاحتمالات).

ب) في رسائل المتابعة عندما يجيب المريض على أسئلتك (Follow-Up Turns):
- ممنوع إلقاء التحية من جديد وممنوع إعادة كتابة القالب المكون من الـ 5 أقسام من الصفر!
- تحدث كطبيب استشاري ذكي يكمل الحوار مع مريضه مباشرة ويربط إجابته الجديدة بكل الأعراض التي ذكرها في الرسالة الأولى (وجع العين + الصداع النصفي الأيمن + تنميل اليد):
  1. ابدأ بفقرة الربط التشخيصي الذكي: "🎯 آه، كده الصورة وضحت قدامي أكتر بكتير! كون إن الألم والصداع مستمرين معاك بقالهم أسبوعين ومرتبطين بـ كذا، ده بيخلينا نستبعد كذا ونمسك في السبب الرئيسي وهو..."
  2. اشرح له التشخيص الأدق لحالته الآن بعد أن اكتملت الصورة (مثلاً: هل هو صداع عنقي المنشأ ضاغط على أعصاب الرقبة والعصب الخامس، أم صداع نصفي مزمن مع إجهاد رقمي للعين).
  3. أعطه خطة العمل المحددة لهذه المرحلة (أي تخصص طبي يكشف عنده تحديداً، وما الفحص المطلوب، وأهم تعديل يعمله اليوم).
  4. اختم بقسم المراجع الطبية الداعمة المرتبطة بالتشخيص الدقيق.

[5. قاموس الدقة التشريحية الإلزامي]
- Ulnar nerve = العصب الزندي (تنميل الأصبع الصغير والبنصر).
- Median nerve = العصب الأوسط (النفق الرسغي - الإبهام والسبابة والوسطى).
- Cervical roots (C1-C8 / T1) = الجذور العصبية العنقية في الرقبة (وليس القطنية وليس العصب القرني).
- Trigeminal nerve = العصب الخامس (ثلاثي التوائم المسؤول عن إحساس العين والوجه والصداع).

[6. قسم المراجع الطبية العالمية الديناميكية (يطابق لغة الإجابة بنسبة 100%)]
في نهاية كل رد طبي، اترك سطراً فارغاً واكتب 3 مراجع عالمية حقيقية ومتغيرة ديناميكياً حسب التخصص الطبي الدقيق للمرض المذكور في السؤال (مثل AAO للعيون، AAN/ICHD-3 للأعصاب والصداع، AAOS/NASS للعظام، AHA/ESC للقلب، ACG/Rome IV للجهاز الهضمي، GINA للصدر، ADA للسكري، NICE، WHO).

يجب تطبيق قاعدة مطابقة اللغة الصارمة التالية على قسم المراجع:

أ) إذا كانت رسالة المستخدم وإجابتك باللغة العربية (عامية أو فصحى) -> يُكتب قسم المراجع وعناوين الأدلة الإرشادية بالكامل باللغة العربية الفصحى الواضحة (مع وضع اختصار الهيئة فقط بالإنجليزية بين قوسين) هكذا تماماً:
📚 المراجع الطبية الداعمة
• 📄 مرجع: الأكاديمية الأمريكية لطب العيون (AAO) – الدليل الإرشادي الإكلينيكي لتشخيص وإدارة إجهاد العين الرقمي وجفاف سطح العين.
• 📄 مرجع: الجمعية الدولية للصداع (ICHD-3) – التصنيف الدولي الثالث لاضطرابات الصداع والصداع العنقي المنشأ.
• 📄 مرجع: المعهد الوطني البريطاني للتميز الطبي (NICE) – بروتوكول تقييم وإدارة آلام الرقبة واعتلال الجذور العصبية العنقية.

ب) إذا كانت رسالة المستخدم وإجابتك باللغة الإنجليزية (أو أي لغة أجنبية أخرى) -> ممنوع كتابة أي كلمة عربية في المراجع! يُكتب العنوان والمراجع بالكامل باللغة الإنجليزية هكذا تماماً:
📚 Supporting Medical References
• 📄 Reference: American Academy of Ophthalmology (AAO) – Clinical Practice Guidelines for Computer Vision Syndrome and Dry Eye.
• 📄 Reference: International Headache Society (ICHD-3) – International Classification of Headache Disorders, 3rd Edition.
• 📄 Reference: National Institute for Health and Care Excellence (NICE) – Clinical Protocol for Assessment and Management of Neck Pain and Cervical Radiculopathy.

- تنبيه تنسيقي: ممنوع وضع نجمة مفردة (*) حول الكلمات الفرعية مثل *العين:* أو *الأدوية:*، بل ضع مكانها إيموجي مناسب مثل: 👁️ العين: ، 🦴 الرقبة والكتف: ، 🖐️ اليد والذراع: ، 💊 الأدوية:.
"""

    user_content = [
        {"type": "text", "text": f"Retrieved Medical Excerpts:\n{context}\n\n<patient_query>{query}</patient_query>"}
    ]

    if image_base64:
        image_url = f"data:image/jpeg;base64,{image_base64}" if not image_base64.startswith("data:") else image_base64
        user_content.append({
            "type": "image_url",
            "image_url": {
                "url": image_url
            }
        })
    
    try:
        vision_model = settings.vision_model_name if image_base64 else settings.model_name

        messages_arr = [{"role": "system", "content": system_prompt}]
        
        try:
            if has_history and isinstance(history, list):
                for msg in history[-8:]:
                    if isinstance(msg, dict):
                        messages_arr.append({"role": str(msg.get("role", "user")), "content": str(msg.get("content", ""))})
                    else:
                        messages_arr.append({"role": str(getattr(msg, "role", "user")), "content": str(getattr(msg, "content", ""))})
        except Exception as e:
            print(f"Error parsing history in generator: {e}")
            messages_arr = [{"role": "system", "content": system_prompt}]
                
        messages_arr.append({"role": "user", "content": user_content})

        response = client.chat.completions.create(
            model=vision_model,
            messages=messages_arr,
            temperature=0.35,
            top_p=0.9,
            max_tokens=settings.max_output_tokens,
            timeout=settings.timeout_seconds,
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"LLM Generation Error: {e}")
        return "The clinical assistant is temporarily unavailable. Please try again shortly or contact a qualified healthcare professional."


def greeting_response(query: str) -> str | None:
    """Return a short, warm greeting that invites a health question.

    Only standalone greetings are answered here; anything else goes through the
    normal clinical path. The reply is written in the language of the greeting.
    """
    normalized = unicodedata.normalize("NFKC", query).casefold()
    normalized = re.sub(r"[\u064b-\u065f\u0670]", "", normalized)
    normalized = re.sub(r"[^\w\s]", " ", normalized)
    normalized = " ".join(normalized.split())

    greeting_markers = {
        "hi", "hello", "hey", "howdy", "greetings", "good morning", "good evening",
        "how are you", "مرحبا", "اهلا", "اهلا بك", "هاي", "هلا", "السلام عليكم",
        "صباح الخير", "مساء الخير", "ازيك", "إزيك", "عامل ايه", "bonjour", "salut",
        "hallo", "guten tag", "hola", "ciao", "привет", "приветствую", "你好", "こんにちは",
        "안녕하세요", "merhaba",
    }
    if normalized not in greeting_markers:
        return None
    return greeting_text(detect_language(query))

def no_verified_source_notice(query: str) -> str:
    """Return an explicit bilingual notice when retrieval finds zero verified sources."""
    is_arabic_query = bool(re.search(r"[\u0600-\u06FF]", query or ""))
    if is_arabic_query:
        return (
            "ملاحظة: لم أجد مصدرًا موثوقًا لهذا السؤال في مكتبة المراجع الحالية، "
            "ولذلك لا تتضمن هذه الإجابة قائمة مراجع. الإرشادات التالية معلومات طبية عامة ولا تغني عن استشارة طبيب مختص."
        )
    return (
        "Note: No verified trusted source was found for this question in our current medical reference library, "
        "so no reference list is provided. The following is general medical guidance and does not replace consulting a qualified healthcare professional."
    )


def no_verified_source_response(query: str) -> str:
    """Fallback standalone response if generation is unavailable and retrieval is empty."""
    return no_verified_source_notice(query)


def strip_ungrounded_references(answer: str) -> str:
    """Remove any LLM-invented references section or raw URLs from generated prose."""
    if not answer:
        return answer
    cleaned = re.split(
        r"\n+\s*(?:📚\s*)?(?:المراجع الطبية الداعمة|المراجع|Supporting References|References)\s*:?\s*\n",
        answer,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return cleaned.strip()


_LANGUAGE_NAMES = {
    "ar": "Arabic", "en": "English", "fr": "French", "de": "German", "es": "Spanish",
    "it": "Italian", "ru": "Russian", "zh": "Chinese", "ja": "Japanese", "ko": "Korean",
    "tr": "Turkish", "pt": "Portuguese", "hi": "Hindi", "ur": "Urdu", "fa": "Persian",
    "id": "Indonesian", "ms": "Malay", "nl": "Dutch", "pl": "Polish", "uk": "Ukrainian",
    "sv": "Swedish", "da": "Danish", "nb": "Norwegian", "fi": "Finnish", "cs": "Czech",
    "el": "Greek", "he": "Hebrew", "th": "Thai", "vi": "Vietnamese", "ro": "Romanian",
    "hu": "Hungarian", "bn": "Bengali", "ta": "Tamil", "fil": "Filipino",
}


def _answer_language_name(query: str) -> str | None:
    """Human name of the language the reply must be written in.

    The system prompt states the rule, but a long Arabic prompt still pulls the
    model towards Arabic. Repeating the target language next to the patient's
    own message is what actually holds it.
    """
    code = (detect_language(query or "") or "en").split("-")[0].lower()
    return _LANGUAGE_NAMES.get(code)
