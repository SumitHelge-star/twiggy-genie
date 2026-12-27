"use client";

import { Mic, MicOff, Volume2, VolumeX } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useAppStore } from "@/store/useAppStore";

interface SpeechRec {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((e: { results: ArrayLike<{ 0: { transcript: string } }> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function VoiceControls({ onTranscript }: { onTranscript: (text: string) => void }) {
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const recRef = useRef<SpeechRec | null>(null);
  const voiceTtsEnabled = useAppStore((s) => s.voiceTtsEnabled);
  const toggleVoiceTts = useAppStore((s) => s.toggleVoiceTts);
  const pushToast = useAppStore((s) => s.pushToast);

  useEffect(() => {
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRec;
      webkitSpeechRecognition?: new () => SpeechRec;
    };
    const Ctor = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (Ctor) {
      setSupported(true);
      const rec = new Ctor();
      rec.lang = "en-IN";
      rec.interimResults = false;
      rec.continuous = false;
      rec.onresult = (e) => {
        const last = e.results[e.results.length - 1];
        const transcript = last?.[0]?.transcript;
        if (transcript) onTranscript(transcript);
      };
      rec.onerror = () => {
        setListening(false);
        pushToast("Microphone permission denied or unavailable", "error");
      };
      rec.onend = () => setListening(false);
      recRef.current = rec;
    }
  }, [onTranscript, pushToast]);

  const toggleListen = () => {
    if (!supported || !recRef.current) {
      pushToast("Voice input isn't supported in this browser.", "info");
      return;
    }
    if (listening) {
      recRef.current.stop();
      setListening(false);
    } else {
      try {
        recRef.current.start();
        setListening(true);
      } catch {
        setListening(false);
      }
    }
  };

  return (
    <div className="flex items-center gap-1">
      <button
        type="button"
        onClick={toggleVoiceTts}
        title={voiceTtsEnabled ? "Mute spoken replies" : "Read replies aloud"}
        aria-label={voiceTtsEnabled ? "Mute spoken replies" : "Read replies aloud"}
        className="rounded-xl p-2 text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink"
      >
        {voiceTtsEnabled ? <Volume2 className="h-4 w-4 text-brand" /> : <VolumeX className="h-4 w-4" />}
      </button>
      <button
        type="button"
        onClick={toggleListen}
        title={listening ? "Stop voice input" : "Voice input (English / Hinglish)"}
        aria-label={listening ? "Stop voice input" : "Voice input"}
        className={`relative rounded-xl p-2 transition-colors ${
          listening
            ? "bg-red-500 text-white"
            : "text-ink-muted hover:bg-surface-muted hover:text-ink"
        }`}
      >
        {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
        {listening && (
          <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 animate-ping rounded-full bg-red-400" />
        )}
      </button>
    </div>
  );
}

export function speakText(text: string) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const cleaned = text.replace(/[*_`#]/g, "").slice(0, 400);
    const utter = new SpeechSynthesisUtterance(cleaned);
    utter.lang = "en-IN";
    utter.rate = 1.03;
    window.speechSynthesis.speak(utter);
  } catch {
    // Graceful fallback
  }
}
