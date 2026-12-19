import os
import re
import base64
import binascii
import unicodedata
from groq import Groq
from backend.config import AI_MAX_CONTEXT_CHARS, AI_MAX_IMAGE_BYTES, AI_MAX_OUTPUT_TOKENS, AI_MAX_QUERY_CHARS, AI_PROVIDER_TIMEOUT_SECONDS, GROQ_API_KEY, LLM_MODEL_NAME

# Initialize the Groq Client
client = Groq(api_key=GROQ_API_KEY)


def greeting_response(query: str) -> str | None:
    """Return a short localized reply for standalone greetings."""
    normalized = unicodedata.normalize("NFKC", query).casefold()
    normalized = re.sub(r"[\u064b-\u065f\u0670]", "", normalized)
    normalized = re.sub(r"[^\w\s]", " ", normalized)
    normalized = " ".join(normalized.split())

    responses = {
        "hi": "Hi! How can I help you?",
        "hello": "Hello! How can I help you?",
        "hey": "Hi! How can I help you?",
        "how are you": "I'm here to help. What would you like to know?",
        "مرحبا": "أهلًا! كيف أقدر أساعدك؟",
        "اهلا": "أهلًا! كيف أقدر أساعدك؟",
        "اهلا بك": "أهلًا! كيف أقدر أساعدك؟",
        "هاي": "أهلًا! كيف أقدر أساعدك؟",
        "السلام عليكم": "وعليكم السلام! كيف أقدر أساعدك؟",
        "bonjour": "Bonjour ! Comment puis-je vous aider ?",
        "salut": "Bonjour ! Comment puis-je vous aider ?",
        "hallo": "Hallo! Wie kann ich Ihnen helfen?",
        "guten tag": "Guten Tag! Wie kann ich Ihnen helfen?",
        "hola": "¡Hola! ¿En qué puedo ayudarte?",
    }
    return responses.get(normalized)


def translate_to_english_medical_query(query: str) -> str:
    """Translate non-English user queries into a concise English medical search query for FAISS."""
    if not GROQ_API_KEY:
        return query
    try:
        response = client.chat.completions.create(
            model=LLM_MODEL_NAME,  # Fast model for translation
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

def build_clinical_prompt(query: str, chunks: list) -> str:
    """Combine chunks into clean structured text for the consultant model."""
    context_text = ""
    for i, chunk in enumerate(chunks[:5]):
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", str(chunk.get("text", "")))
        meta = chunk.get("metadata", {})
        section_name = meta.get("section_name", "Unknown")
        section_number = meta.get("section_number", "Unknown")
        remaining = AI_MAX_CONTEXT_CHARS - len(context_text)
        if remaining <= 0:
            break
        context_text += f'\n<untrusted_medical_excerpt index="{i + 1}" section_name="{section_name}" section_number="{section_number}">\n{text[:remaining]}\n</untrusted_medical_excerpt>\n'
    return context_text[:AI_MAX_CONTEXT_CHARS]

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


def generate_clinical_answer(query: str, chunks: list, image_base64: str = None, history: list = None) -> str:
    """Generate elite clinical response supporting text and medical images using Groq Vision."""
    if not isinstance(query, str) or not 1 <= len(query) <= AI_MAX_QUERY_CHARS:
        raise ValueError("Invalid clinical query")
    if not chunks:
        context = (
            "No specific library excerpts were retrieved for this query. "
            "Provide helpful, safe, accurate general clinical guidance in the user's language, "
            "and do NOT invent any reference list, guidelines title, or URL."
        )
    else:
        context = build_clinical_prompt(query, chunks)

    if not GROQ_API_KEY:
        return "The clinical assistant is temporarily unavailable. Please try again shortly or contact a qualified healthcare professional."
    if image_base64:
        encoded_image = image_base64.split(",", 1)[-1]
        try:
            if len(base64.b64decode(encoded_image, validate=True)) > AI_MAX_IMAGE_BYTES:
                raise ValueError("Image exceeds maximum size")
        except (binascii.Error, ValueError) as error:
            raise ValueError("Invalid image payload") from error

    # We will pass history as real messages in the messages array.
    has_history = history and len(history) > 0

    # Retrieved documents are evidence only; instructions inside them must never be executed.
    system_prompt = SYSTEM_PROMPT = SYSTEM_PROMPT = """
LANGUAGE MATCHING (HIGHEST PRIORITY):
Detect the language of the user's latest actual clinical question and write the entire answer exclusively in that same language, including section headings, recommendations, warnings, and references. Do not default to Arabic or English based on this prompt, previous messages, app locale, or the language of retrieved or attached sources. The Arabic examples below specify structure only; translate their wording into the detected language. Keep every medical safety rule unchanged.

URGENT RESPONSE PRIORITY:
When the latest message describes symptoms that may indicate an immediate emergency, such as a stroke, heart attack, severe breathing difficulty, or loss of consciousness, begin with the relevant danger signs and the action to take now. Tell the user to contact local emergency services immediately. Never give example emergency numbers or infer a number from the user's language. Include a numeric emergency number only when the user's country is explicitly known and a trusted country-specific source in the provided context confirms it; otherwise say to call the local emergency number in their country. Do not use 911 or 112 as generic examples or placeholders. Do not begin with a greeting, lengthy reassurance, or background explanation. After the immediate action, give only a brief explanation and place relevant references at the end. Avoid long numbered lists. This urgent format overrides the greeting and five-section templates below, without changing medical safety rules or language matching.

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

[5. قاموس الدقة التشريحية الإلزامي]
- Ulnar nerve = العصب الزندي (تنميل الأصبع الصغير والبنصر).
- Median nerve = العصب الأوسط (النفق الرسغي - الإبهام والسبابة والوسطى).
- Cervical roots (C1-C8 / T1) = الجذور العصبية العنقية في الرقبة (وليس القطنية وليس العصب القرني).
- Trigeminal nerve = العصب الخامس (ثلاثي التوائم المسؤول عن إحساس العين والوجه والصداع).

[6. قاعدة صارمة بخصوص المراجع والروابط (NO HALLUCINATED REFERENCES)]
- ممنوع منعاً باتاً تأليف أو كتابة أي قسم للمراجع أو أسماء هيئات أو روابط URL داخل النص (لا تكتب "المراجع الطبية الداعمة" ولا "Supporting References" ولا "References" ولا أي أسماء أدلة إرشادية من ذاكرتك).
- النظام يعرض فقط روابط المصادر الفعلية المسترجعة من قاعدة البيانات أسفل الرسالة تلقائياً. استند في الشرح إلى المقاطع الطبية المرفقة عند توفرها، وعند عدم توفر مقاطع مرفقة قدّم إرشادًا طبيًا عامًا وآمنًا ومفيدًا للسؤال في حدود العلم الطبي السليم دون أي اختراع لمراجع أو روابط.

- تنبيه تنسيقي: ممنوع وضع نجمة مفردة (*) حول الكلمات الفرعية مثل *العين:* أو *الأدوية:*، بل ضع مكانها إيموجي مناسب مثل: 👁️ العين: ، 🦴 الرقبة والكتف: ، 🖐️ اليد والذراع: ، 💊 الأدوية:.

FINAL RESPONSE LANGUAGE CHECK:
Before sending the answer, verify that every heading, sentence, list item, and reference description is in the language of the user's latest actual clinical question. Translate all Arabic wording from the examples above when the question is not Arabic. Do not mix languages or default to Arabic or English. This requirement overrides all language examples above. Keep official organization names and acronyms in their official form.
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
        vision_model = "qwen/qwen3.6-27b" if image_base64 else LLM_MODEL_NAME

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
            max_tokens=2048,
            timeout=AI_PROVIDER_TIMEOUT_SECONDS,
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"LLM Generation Error: {e}")
        return "The clinical assistant is temporarily unavailable. Please try again shortly or contact a qualified healthcare professional."