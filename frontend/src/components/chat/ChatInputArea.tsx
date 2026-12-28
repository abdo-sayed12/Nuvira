import React, { useState, useRef, useEffect } from "react";
import { CornerDownLeft, Mic, Square, Paperclip, X, FileText, Loader2 } from "lucide-react";
import { LiquidButton } from "../LiquidButton";
import { api } from "../../lib/api";

import type { useChat } from "../../hooks/useChat";
import type { useSpeech } from "../../hooks/useSpeech";

interface ChatInputAreaProps {
  chat: ReturnType<typeof useChat>;
  speech: ReturnType<typeof useSpeech>;
}

function preferredAudioMimeType(): string {
  if (typeof MediaRecorder === "undefined") return "";
  for (const candidate of [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
    "audio/ogg;codecs=opus",
  ]) {
    if (MediaRecorder.isTypeSupported(candidate)) {
      return candidate;
    }
  }
  return "";
}

function extensionForMime(mime: string): string {
  const lower = (mime || "").toLowerCase();
  if (lower.includes("mp4") || lower.includes("m4a")) return "m4a";
  if (lower.includes("ogg")) return "ogg";
  if (lower.includes("wav")) return "wav";
  return "webm";
}

export function ChatInputArea({ chat, speech }: ChatInputAreaProps) {
  const { draft, setDraft, loading, send, stopGenerating, setError, lang, t } = chat;
  const { handleInput, handleKeyDown } = speech;
  const isRtl = lang === "ar";

  // Attachment state
  const [attachedFile, setAttachedFile] = useState<File | null>(null);
  const [filePreview, setFilePreview] = useState<string | null>(null);

  // Audio recording & Whisper transcription state
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [recordingTime, setRecordingTime] = useState(0);
  const [audioLevel, setAudioLevel] = useState(0);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const levelIntervalRef = useRef<number | null>(null);
  const timerRef = useRef<number | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const shouldTranscribeRef = useRef<boolean>(false);

  const stopAudioHardware = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (levelIntervalRef.current) {
      clearInterval(levelIntervalRef.current);
      levelIntervalRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
    if (audioContextRef.current) {
      audioContextRef.current.close().catch(() => {});
      audioContextRef.current = null;
    }
    analyserRef.current = null;
    setAudioLevel(0);
  };

  useEffect(() => {
    return () => {
      if (filePreview && attachedFile?.type.startsWith("image/")) {
        URL.revokeObjectURL(filePreview);
      }
      shouldTranscribeRef.current = false;
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        try {
          mediaRecorderRef.current.stop();
        } catch {}
      }
      stopAudioHardware();
    };
  }, []);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const isSupportedDocument = (file: File): boolean => {
    const lower = (file.name || "").toLowerCase();
    return (
      file.type.startsWith("image/") ||
      file.type === "application/pdf" ||
      file.type === "application/vnd.openxmlformats-officedocument.presentationml.presentation" ||
      lower.endsWith(".pdf") ||
      lower.endsWith(".pptx")
    );
  };

  const compressImageIfNeeded = async (file: File): Promise<string> => {
    const rawDataUrl = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as string);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });

    if (!file.type.startsWith("image/") || file.size <= 900 * 1024) {
      return rawDataUrl;
    }

    return new Promise<string>((resolve) => {
      const img = new Image();
      img.onload = () => {
        const maxDim = 1600;
        const scale = Math.min(1, maxDim / Math.max(img.width, img.height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(img.width * scale));
        canvas.height = Math.max(1, Math.round(img.height * scale));
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          resolve(rawDataUrl);
          return;
        }
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        resolve(canvas.toDataURL("image/jpeg", 0.85));
      };
      img.onerror = () => resolve(rawDataUrl);
      img.src = rawDataUrl;
    });
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!isSupportedDocument(file)) {
      setError(
        isRtl
          ? "يرجى إرفاق صورة أو ملف PDF أو PPTX فقط."
          : "Please attach an Image, PDF, or PPTX file."
      );
      if (fileInputRef.current) fileInputRef.current.value = "";
      return;
    }

    const maxBytes = file.type.startsWith("image/") ? 10 * 1024 * 1024 : 3.2 * 1024 * 1024;
    if (file.size > maxBytes) {
      setError(
        isRtl
          ? "حجم الملف أكبر من الحد المسموح (3.2 ميجابايت للمستندات و10 ميجابايت للصور)."
          : "File exceeds size limit (3.2 MB for PDF/PPTX, 10 MB for images)."
      );
      if (fileInputRef.current) fileInputRef.current.value = "";
      return;
    }

    setError(undefined);
    setAttachedFile(file);
    if (file.type.startsWith("image/")) {
      setFilePreview(URL.createObjectURL(file));
    } else {
      setFilePreview(null);
    }
  };

  const clearAttachment = () => {
    setAttachedFile(null);
    if (filePreview && attachedFile?.type.startsWith("image/")) {
      URL.revokeObjectURL(filePreview);
    }
    setFilePreview(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const submitCurrentMessage = async () => {
    if (loading || isTranscribing || (!draft.trim() && !attachedFile)) return;

    let base64File: string | undefined = undefined;
    if (attachedFile) {
      base64File = await compressImageIfNeeded(attachedFile);
    }

    const fileLabel = attachedFile?.name;
    clearAttachment();
    await send(draft, undefined, base64File, fileLabel);
  };

  const handleCustomSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await submitCurrentMessage();
  };

  const handleTextareaKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submitCurrentMessage();
      return;
    }
    handleKeyDown(e);
  };

  const startRecording = async () => {
    if (isRecording || isTranscribing || loading) return;

    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError(isRtl ? "تسجيل الصوت غير مدعوم في هذا المتصفح." : "Audio recording is not supported in this browser.");
      return;
    }

    try {
      setError(undefined);
      let stream: MediaStream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
            channelCount: 1,
          },
        });
      } catch {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      }
      mediaStreamRef.current = stream;
      chunksRef.current = [];
      shouldTranscribeRef.current = false;

      const mimeType = preferredAudioMimeType();
      let recorder: MediaRecorder;
      try {
        // 96 kbps mono preserves consonant clarity (ص/ق/ع) while remaining tiny (~12 KB/s).
        const options: MediaRecorderOptions = mimeType
          ? { mimeType, audioBitsPerSecond: 96000 }
          : { audioBitsPerSecond: 96000 };
        recorder = new MediaRecorder(stream, options);
      } catch {
        recorder = mimeType
          ? new MediaRecorder(stream, { mimeType })
          : new MediaRecorder(stream);
      }
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (event: BlobEvent) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      recorder.onstop = async () => {
        const shouldTranscribe = shouldTranscribeRef.current;
        const activeMime = recorder.mimeType || mimeType || "audio/webm";
        const recordedChunks = [...chunksRef.current];
        chunksRef.current = [];
        stopAudioHardware();
        setIsRecording(false);

        if (!shouldTranscribe) return;

        const audioBlob = new Blob(recordedChunks, { type: activeMime });
        if (audioBlob.size < 512) {
          setError(isRtl ? "التسجيل قصير جداً، يرجى المحاولة مرة أخرى." : "Recording was too short. Please try again.");
          return;
        }

        setIsTranscribing(true);
        try {
          const ext = extensionForMime(activeMime);
          const result = await api.transcribe(audioBlob, `recording.${ext}`);
          const spokenText = (result.text || "").trim();
          if (spokenText) {
            setDraft(draft.trim() ? `${draft.trim()} ${spokenText}` : spokenText);
          } else {
            setError(isRtl ? "لم يتم التعرف على كلام واضح في التسجيل." : "No clear speech was detected in the recording.");
          }
        } catch (err) {
          setError(
            err instanceof Error
              ? err.message
              : isRtl
                ? "تعذر تحويل الصوت إلى نص الآن."
                : "Could not transcribe audio right now."
          );
        } finally {
          setIsTranscribing(false);
        }
      };

      // Live microphone waveform levels via Web Audio AnalyserNode
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (AudioCtx) {
        const audioCtx = new AudioCtx();
        const source = audioCtx.createMediaStreamSource(stream);
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 64;
        source.connect(analyser);
        audioContextRef.current = audioCtx;
        analyserRef.current = analyser;
        const dataArray = new Uint8Array(analyser.frequencyBinCount);

        levelIntervalRef.current = window.setInterval(() => {
          if (!analyserRef.current) return;
          analyserRef.current.getByteFrequencyData(dataArray);
          const avg = dataArray.reduce((sum, val) => sum + val, 0) / dataArray.length;
          setAudioLevel(Math.min(255, Math.round(avg * 2.2)));
        }, 80);
      }

      recorder.start(250);
      setIsRecording(true);
      setRecordingTime(0);

      timerRef.current = window.setInterval(() => {
        setRecordingTime((prev) => prev + 1);
      }, 1000);
    } catch {
      stopAudioHardware();
      setIsRecording(false);
      setError(
        isRtl
          ? "تعذر الوصول إلى الميكروفون. تأكد من منح الصلاحية في المتصفح."
          : "Microphone access denied or unavailable."
      );
    }
  };

  const stopAndTranscribe = () => {
    if (!mediaRecorderRef.current || mediaRecorderRef.current.state === "inactive") {
      setIsRecording(false);
      stopAudioHardware();
      return;
    }
    shouldTranscribeRef.current = true;
    mediaRecorderRef.current.stop();
  };

  const cancelRecording = () => {
    shouldTranscribeRef.current = false;
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    } else {
      stopAudioHardware();
      setIsRecording(false);
    }
  };

  return (
    <div className="bg-transparent px-4 pb-4 sm:px-8 sm:pb-6 pt-2 transition-colors duration-300 w-full shrink-0">
      <div className="max-w-[780px] mx-auto w-full">
        {/* CHIPS */}
        <div className="flex flex-nowrap items-center gap-2 overflow-x-auto custom-scrollbar pb-1" style={{ marginBottom: "8px" }}>
          {t.prompts.map((prompt: string) => (
            <LiquidButton
              key={prompt}
              variant="nav"
              size="xs"
              onClick={() => void send(prompt)}
              className="shrink-0 border border-emerald-500/20 bg-slate-950/60 px-3 py-1 text-xs font-medium text-teal-200 backdrop-blur-md hover:border-cyan-400/50"
            >
              {prompt}
            </LiquidButton>
          ))}
        </div>

        {/* ATTACHMENT THUMBNAIL */}
        {attachedFile && (
          <div className="flex items-center gap-2 mb-2 p-2 rounded-lg bg-slate-800/60 border border-slate-700/50 max-w-fit shadow-md">
            {attachedFile.type.startsWith("image/") && filePreview ? (
              <img src={filePreview} alt="Preview" className="w-10 h-10 object-cover rounded-md" />
            ) : (
              <div className="w-10 h-10 flex items-center justify-center bg-slate-700/50 rounded-md">
                <FileText size={20} className="text-teal-400" />
              </div>
            )}
            <div className="flex flex-col flex-1 min-w-[120px] max-w-[200px]">
              <span className="text-xs text-slate-200 truncate font-medium">{attachedFile.name}</span>
              <span className="text-[10px] text-slate-400">{(attachedFile.size / 1024 / 1024).toFixed(2)} MB</span>
            </div>
            <button type="button" onClick={clearAttachment} className="p-1 hover:bg-red-500/20 text-slate-400 hover:text-red-400 rounded-full transition-colors">
              <X size={16} />
            </button>
          </div>
        )}

        {/* RECORDING / TRANSCRIBING OVERLAY OR NORMAL INPUT */}
        {isRecording ? (
          <div
            className="relative flex items-center justify-between gap-3 shadow-lg"
            style={{
              minHeight: "48px",
              padding: "6px 16px",
              borderRadius: "20px",
              background: "rgba(15, 23, 42, 0.8)",
              border: "1px solid rgba(239, 68, 68, 0.4)",
              backdropFilter: "blur(16px)",
            }}
          >
            <div className="flex items-center gap-3">
              <div className="w-2.5 h-2.5 bg-red-500 rounded-full animate-pulse shadow-[0_0_8px_rgba(239,68,68,0.8)]"></div>
              <span className="text-red-400 font-mono text-sm font-medium">
                {Math.floor(recordingTime / 60)}:{(recordingTime % 60).toString().padStart(2, "0")}
              </span>
            </div>

            <div className="flex-1 flex items-center justify-center gap-1 overflow-hidden h-[30px] px-4">
              {[...Array(15)].map((_, i) => (
                <div
                  key={i}
                  className="w-1 bg-red-400/80 rounded-full transition-all duration-75"
                  style={{ height: `${Math.max(4, (audioLevel / 255) * 24 * (1 - Math.abs(i - 7) / 7))}px` }}
                />
              ))}
            </div>

            <div className="flex items-center gap-2">
              <button type="button" onClick={cancelRecording} className="text-slate-400 hover:text-white px-2 py-1 text-sm font-medium transition-colors">
                {isRtl ? "إلغاء" : "Cancel"}
              </button>
              <button
                type="button"
                onClick={stopAndTranscribe}
                className="bg-red-500 hover:bg-red-600 text-white rounded-full p-2 flex items-center justify-center transition-colors shadow-md"
                title={isRtl ? "إيقاف وتحويل الصوت" : "Stop and transcribe"}
              >
                <Square size={16} fill="currentColor" />
              </button>
            </div>
          </div>
        ) : isTranscribing ? (
          <div
            className="relative flex items-center justify-center gap-3 shadow-lg"
            style={{
              minHeight: "48px",
              padding: "6px 16px",
              borderRadius: "20px",
              background: "rgba(15, 23, 42, 0.8)",
              border: "1px solid rgba(45, 212, 191, 0.4)",
              backdropFilter: "blur(16px)",
            }}
          >
            <Loader2 size={18} className="animate-spin text-teal-400" />
            <span className="text-sm font-medium text-teal-200">
              {isRtl ? "جاري تحويل الصوت إلى نص عبر Whisper..." : "Transcribing speech with Whisper..."}
            </span>
          </div>
        ) : (
          <form
            onSubmit={handleCustomSubmit}
            className="relative flex items-end gap-2 shadow-lg transition-all focus-within:shadow-[0_0_20px_rgba(6,182,212,0.15)]"
            style={{
              minHeight: "48px",
              padding: "6px 12px",
              borderRadius: "20px",
              background: "rgba(15, 23, 42, 0.65)",
              border: "1px solid rgba(16, 185, 129, 0.28)",
              backdropFilter: "blur(16px)",
            }}
          >
            {/* ATTACH BUTTON */}
            <label
              className="relative flex shrink-0 items-center justify-center transition-all duration-300 rounded-full bg-transparent text-slate-400 hover:bg-slate-700/50 hover:text-teal-400 cursor-pointer"
              style={{ width: "36px", height: "36px", marginBottom: "1px" }}
              title={isRtl ? "إرفاق صورة أو PDF أو PPTX" : "Attach Image, PDF, or PPTX"}
            >
              <Paperclip size={18} className="relative z-10" />
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*,application/pdf,.pdf,.pptx,application/vnd.openxmlformats-officedocument.presentationml.presentation"
                className="hidden"
                onChange={handleFileChange}
              />
            </label>

            {/* TEXTAREA */}
            <textarea
              rows={1}
              value={draft}
              onChange={handleInput}
              onKeyDown={handleTextareaKeyDown}
              placeholder={t.placeholder}
              className="flex-1 resize-none border-0 bg-transparent px-2 py-1.5 text-sm text-slate-100 outline-none placeholder:text-slate-400/70 font-sans custom-scrollbar self-center"
              style={{ minHeight: "36px", maxHeight: "150px" }}
              maxLength={4000}
              dir="auto"
            />

            {/* MICROPHONE (Whisper STT) */}
            {!draft.trim() && !loading && !attachedFile && (
              <button
                type="button"
                onClick={() => void startRecording()}
                className="relative flex shrink-0 items-center justify-center transition-all duration-300 rounded-full bg-transparent text-teal-500 hover:bg-teal-500/10 hover:text-teal-400"
                style={{ width: "34px", height: "34px", marginBottom: "1px" }}
                title={isRtl ? "التحدث عبر Whisper" : "Speak with Whisper"}
                aria-label={isRtl ? "التحدث عبر Whisper" : "Speak with Whisper"}
              >
                <Mic size={18} className="relative z-10" />
              </button>
            )}

            {/* SEND / STOP */}
            {loading ? (
              <LiquidButton
                variant="destructive"
                size="icon"
                onClick={(e: React.MouseEvent) => {
                  e.preventDefault();
                  stopGenerating();
                }}
                className="mb-[1px] shrink-0 bg-red-500/20 text-red-400 shadow-md"
                aria-label="Stop Generating"
              >
                <Square size={14} fill="currentColor" />
              </LiquidButton>
            ) : (draft.trim() || attachedFile) ? (
              <LiquidButton
                type="submit"
                variant="primary"
                size="icon"
                disabled={loading || isRecording || isTranscribing}
                className="mb-[1px] shrink-0 shadow-md"
                aria-label="Send question"
              >
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" className="rtl:-scale-x-100 shrink-0">
                  <line x1="22" y1="2" x2="11" y2="13"></line>
                  <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
                </svg>
              </LiquidButton>
            ) : null}
          </form>
        )}

        <p className="flex justify-center items-center gap-1.5 text-slate-400" style={{ fontSize: "0.72rem", opacity: 0.6, marginTop: "4px" }}>
          <CornerDownLeft size={11} className="text-teal-400 rtl:-scale-x-100" />
          {t.pressEnter}
        </p>
      </div>
    </div>
  );
}
