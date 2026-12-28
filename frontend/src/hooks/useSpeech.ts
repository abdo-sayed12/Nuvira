import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";

/* ================================================================
   useSpeech
   ----------------------------------------------------------------
   Owns text-to-speech ("read aloud" on assistant messages) and
   chat-input keyboard/draft helpers. Browser Web Speech API
   SpeechRecognition has been retired in favor of server-side
   Whisper transcription (`/api/transcribe`) inside ChatInputArea.
   ================================================================ */

const splitTextForStreamingTts = (text: string): string[] => {
  const normalized = text.trim();
  if (!normalized) return [];
  if (normalized.length <= 220) return [normalized];

  const segments = normalized
    .split(/(?<=[.!?؟\n])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);

  const chunks: string[] = [];
  let current = "";
  let firstChunkDone = false;

  const pushOversized = (part: string, limit: number) => {
    let remaining = part;
    while (remaining.length > limit) {
      let cut = remaining.lastIndexOf(" ", limit);
      if (cut < Math.floor(limit * 0.5)) cut = limit;
      chunks.push(remaining.slice(0, cut).trim());
      remaining = remaining.slice(cut).trim();
    }
    return remaining;
  };

  for (const segment of segments.length ? segments : [normalized]) {
    const limit = firstChunkDone ? 450 : 180;
    if (!current) {
      if (segment.length > limit) {
        current = pushOversized(segment, limit);
        firstChunkDone = true;
      } else {
        current = segment;
      }
      continue;
    }

    if (`${current} ${segment}`.length <= limit) {
      current = `${current} ${segment}`;
    } else {
      chunks.push(current);
      firstChunkDone = true;
      if (segment.length > 450) {
        current = pushOversized(segment, 450);
      } else {
        current = segment;
      }
    }
  }

  if (current) chunks.push(current);
  return chunks.filter(Boolean);
};

/* ----------------------------------------------------------------
   TTS SANITIZATION
   ---------------------------------------------------------------- */

const cleanTextForSpeech = (text: string): string => {
  if (!text) return "";

  let cleaned = text;

  // Remove URLs
  cleaned = cleaned.replace(/https?:\/\/[^\s]+/gi, " ");

  // Remove markdown links
  cleaned = cleaned.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");

  // Remove markdown emphasis
  cleaned = cleaned.replace(/(\*\*|__|\*|_)/g, "");

  // Remove markdown headings
  cleaned = cleaned.replace(/^#{1,6}\s*/gm, "");

  // Remove bullet characters
  cleaned = cleaned.replace(/^[\s]*[-*•◦▪▫]\s*/gm, "");

  /*
   * Remove emoji characters.
   * This prevents the browser from saying things like:
   *
   * "medical symbol"
   * "red flag"
   * "sparkles"
   */
  cleaned = cleaned.replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu, " ");

  // Remove variation selectors / zero width joiner
  cleaned = cleaned.replace(/[\uFE0E\uFE0F\u200D]/g, "");

  // Remove leftover markdown symbols
  cleaned = cleaned.replace(/[~`|]+/g, " ");

  // Normalize whitespace
  cleaned = cleaned.replace(/[ \t]{2,}/g, " ");
  cleaned = cleaned.replace(/\n{3,}/g, "\n\n");

  return cleaned.trim();
};

/* ----------------------------------------------------------------
   TTS LANGUAGE
   ---------------------------------------------------------------- */

const getSpeechLanguage = (text: string, appLang: string): string => {
  if (!text.trim()) {
    return appLang === "ar" ? "ar-SA" : "en-US";
  }

  const arabicChars = (text.match(/[\u0600-\u06FF]/g) || []).length;
  const latinChars = (text.match(/[A-Za-z]/g) || []).length;

  /*
   * Arabic takes priority.
   *
   * This is especially important for answers such as:
   *
   * "يُنصح بقياس blood pressure..."
   *
   * The answer is still Arabic.
   */
  if (arabicChars > 0 && arabicChars >= Math.max(1, latinChars * 0.15)) {
    return "ar-SA";
  }

  const languageMap: Record<string, string> = {
    ar: "ar-SA",
    en: "en-US",
    fr: "fr-FR",
    de: "de-DE",
    es: "es-ES",
    it: "it-IT",
    ru: "ru-RU",
    zh: "zh-CN",
    ja: "ja-JP",
    ko: "ko-KR",
    tr: "tr-TR",
  };

  return languageMap[appLang] || "en-US";
};

/* ----------------------------------------------------------------
   TTS VOICE SELECTION
   ---------------------------------------------------------------- */

const getBestSpeechVoice = (
  voices: SpeechSynthesisVoice[],
  language: string
): SpeechSynthesisVoice | null => {
  if (!voices.length) return null;

  const normalizedLanguage = language.toLowerCase();
  const languagePrefix = normalizedLanguage.split("-")[0];

  /*
   * 1. Exact language match.
   *
   * ar-SA -> ar-SA
   */
  const exact = voices.find(
    (voice) => voice.lang.toLowerCase() === normalizedLanguage
  );

  if (exact) return exact;

  /*
   * 2. Same language family.
   *
   * ar-SA -> ar-EG / ar-AE / ar-XA
   *
   * IMPORTANT:
   * Arabic will NEVER fallback to Spanish.
   */
  const sameLanguage = voices.find(
    (voice) => voice.lang.toLowerCase().split("-")[0] === languagePrefix
  );

  if (sameLanguage) return sameLanguage;

  /*
   * 3. A multilingual voice that can read several languages
   * (Edge ships these; Chrome usually does not).
   */
  const multilingual = voices.find((voice) => /multilingual/i.test(voice.name));

  if (multilingual) return multilingual;

  /*
   * 4. No compatible voice: keep the requested language tag and let the
   * browser decide. Never force a different language onto the text.
   */
  return null;
};

/* ----------------------------------------------------------------
   WAIT FOR BROWSER VOICES
   ---------------------------------------------------------------- */

const waitForSpeechVoices = (): Promise<SpeechSynthesisVoice[]> => {
  return new Promise((resolve) => {
    const speech = window.speechSynthesis;
    const existingVoices = speech.getVoices();

    if (existingVoices.length > 0) {
      resolve(existingVoices);
      return;
    }

    let finished = false;

    const finish = () => {
      if (finished) return;
      finished = true;

      speech.removeEventListener("voiceschanged", finish);
      resolve(speech.getVoices());
    };

    speech.addEventListener("voiceschanged", finish);

    /*
     * Some browsers do not reliably
     * fire voiceschanged.
     */
    window.setTimeout(finish, 1000);
  });
};

/* ----------------------------------------------------------------
   HOOK
   ---------------------------------------------------------------- */

interface UseSpeechParams {
  /** Current app language ("en" | "ar" | ...), drives TTS language selection. */
  lang: string;
  /** The chat draft text box value, owned by useChat. */
  draft: string;
  /** Setter for the draft text box, owned by useChat. */
  setDraft: (value: string) => void;
  /** Surfaces speech errors through the same error banner as chat errors. */
  setError: (message: string | undefined) => void;
  /** Called when Enter is pressed in the input (without Shift) to send the message. */
  onSubmit: () => void;
}

export function useSpeech({
  lang,
  draft,
  setDraft,
  setError,
  onSubmit,
}: UseSpeechParams) {
  const [speakingId, setSpeakingId] = useState<string | null>(null);

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const abortAudioQueueRef = useRef(false);
  const ttsAbortControllerRef = useRef<AbortController | null>(null);
  const speakingIdRef = useRef<string | null>(null);

  const audioCacheRef = useRef<Map<string, string>>(new Map());

  /* ==============================================================
     CLEANUP ON UNMOUNT
     ============================================================== */

  useEffect(() => {
    return () => {
      window.speechSynthesis.cancel();
      abortAudioQueueRef.current = true;
      ttsAbortControllerRef.current?.abort();
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
      }
      audioCacheRef.current.forEach((url) => URL.revokeObjectURL(url));
      audioCacheRef.current.clear();
    };
  }, []);

  /* ==============================================================
     INPUT HELPERS
     ============================================================== */

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setDraft(e.target.value);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (draft.trim()) {
        onSubmit();
      }
    }
  };

  /* ==============================================================
     PROFESSIONAL TTS
     ============================================================== */

  async function fetchChunkAudioUrl(
    chunkText: string,
    signal: AbortSignal
  ): Promise<string> {
    const cacheKey = `${lang}:${chunkText}`;
    const existing = audioCacheRef.current.get(cacheKey);
    if (existing) return existing;

    const audioBlob = await api.ttsAudio(chunkText, lang, signal);
    if (!audioBlob) throw new Error("Empty backend TTS audio");

    const audioUrl = URL.createObjectURL(audioBlob);
    if (audioCacheRef.current.size > 24) {
      audioCacheRef.current.forEach((url) => URL.revokeObjectURL(url));
      audioCacheRef.current.clear();
    }
    audioCacheRef.current.set(cacheKey, audioUrl);
    return audioUrl;
  }

  function playAudioUrl(url: string, signal: AbortSignal): Promise<void> {
    return new Promise((resolve, reject) => {
      if (signal.aborted) {
        resolve();
        return;
      }
      const audio = new Audio(url);
      audioRef.current = audio;
      const cleanup = () => signal.removeEventListener("abort", onAbort);
      const onAbort = () => {
        cleanup();
        audio.pause();
        resolve();
      };
      signal.addEventListener("abort", onAbort, { once: true });
      audio.onended = () => {
        cleanup();
        resolve();
      };
      audio.onerror = () => {
        cleanup();
        reject(new Error("Audio playback failed"));
      };
      audio.play().catch((err) => {
        cleanup();
        reject(err);
      });
    });
  }

  async function toggleSpeech(id: string, text: string) {
    if (speakingId === id) {
      window.speechSynthesis.cancel();
      abortAudioQueueRef.current = true;
      ttsAbortControllerRef.current?.abort();
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
      }
      setSpeakingId(null);
      speakingIdRef.current = null;
      return;
    }

    window.speechSynthesis.cancel();
    abortAudioQueueRef.current = true;
    ttsAbortControllerRef.current?.abort();
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }

    setSpeakingId(id);
    speakingIdRef.current = id;

    const cleanText = cleanTextForSpeech(text);

    if (!cleanText) {
      setError("No readable text is available for speech.");
      setSpeakingId(null);
      speakingIdRef.current = null;
      return;
    }

    abortAudioQueueRef.current = false;
    const controller = new AbortController();
    ttsAbortControllerRef.current = controller;

    const chunks = splitTextForStreamingTts(cleanText);
    try {
      let nextPromise = fetchChunkAudioUrl(chunks[0], controller.signal);

      for (let i = 0; i < chunks.length; i++) {
        const audioUrl = await nextPromise;
        if (abortAudioQueueRef.current || speakingIdRef.current !== id) return;

        // Pre-fetch the next sentence block while this clip plays for gapless audio.
        if (i + 1 < chunks.length) {
          nextPromise = fetchChunkAudioUrl(chunks[i + 1], controller.signal);
          nextPromise.catch(() => {});
        }

        await playAudioUrl(audioUrl, controller.signal);
        if (abortAudioQueueRef.current || speakingIdRef.current !== id) return;
      }

      if (speakingIdRef.current === id) {
        setSpeakingId(null);
        speakingIdRef.current = null;
      }
      return;
    } catch (e) {
      if (controller.signal.aborted || abortAudioQueueRef.current || speakingIdRef.current !== id) {
        return;
      }
      console.warn("Backend TTS failed, falling back to browser speech synthesis", e);
    }

    // 2. Fallback to Browser Native TTS
    const targetLangCode = getSpeechLanguage(cleanText, lang);

    try {
      /*
       * Chrome/Edge sometimes return an empty
       * voice list during initial page load.
       */
      const voices = await waitForSpeechVoices();

      /*
       * Find ONLY a voice belonging to
       * the requested language.
       */
      const selectedVoice = getBestSpeechVoice(voices, targetLangCode);

      const utterance = new SpeechSynthesisUtterance(cleanText);

      /*
       * Explicitly tell the browser
       * which language should be spoken.
       */
      utterance.lang = targetLangCode;

      /*
       * Natural medical reading speed.
       */
      utterance.rate = targetLangCode.startsWith("ar-") ? 0.95 : 1.0;
      utterance.pitch = 1.0;
      utterance.volume = 1.0;

      /*
       * Only assign a voice when it is
       * actually compatible with the language.
       *
       * This prevents:
       *
       * Arabic -> Spanish
       * Arabic -> German
       * Arabic -> random browser voice
       */
      if (selectedVoice) {
        utterance.voice = selectedVoice;
      }

      utterance.onstart = () => {
        setSpeakingId(id);
        speakingIdRef.current = id;
      };

      utterance.onend = () => {
        setSpeakingId((current) => {
          if (current === id) speakingIdRef.current = null;
          return current === id ? null : current;
        });
      };

      utterance.onerror = (event) => {
        console.error("Nuvira TTS Error:", event);
        setSpeakingId((current) => {
          if (current === id) speakingIdRef.current = null;
          return current === id ? null : current;
        });
      };

      /*
       * Small delay improves reliability
       * in Chromium browsers.
       */
      window.setTimeout(() => {
        try {
          window.speechSynthesis.speak(utterance);
        } catch (speechError) {
          console.error("Nuvira Speech Start Error:", speechError);
          setSpeakingId(null);
        }
      }, 50);
    } catch (ttsError) {
      console.error("Nuvira TTS Initialization Error:", ttsError);
      setSpeakingId(null);
      setError("Voice playback is currently unavailable.");
    }
  }

  /* ==============================================================
     RESET (used when switching / starting a new conversation)
     ============================================================== */

  function resetSpeech() {
    window.speechSynthesis.cancel();
    abortAudioQueueRef.current = true;
    ttsAbortControllerRef.current?.abort();
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    speakingIdRef.current = null;
    setSpeakingId(null);
  }

  return {
    speakingId,
    toggleSpeech,
    handleInput,
    handleKeyDown,
    resetSpeech,
  };
}
