import { useEffect, useState } from "react";
import { api, ChatResponse } from "../lib/api";

type Message = {
  role: "user" | "assistant";
  content: string;
};

type ChatPanelProps = {
  connected: boolean;
  transport: "socket" | "http";
  latestResponse: ChatResponse | null;
  token: string;
  onSend: (message: string) => void;
};

export function ChatPanel({ connected, transport, latestResponse, token, onSend }: ChatPanelProps) {
  const [draft, setDraft] = useState("Find me a laptop for video editing under 60000 with EMI options");
  const [recording, setRecording] = useState(false);
  const [mediaRecorder, setMediaRecorder] = useState<MediaRecorder | null>(null);
  const [voiceStatus, setVoiceStatus] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content: "Ask for products, comparisons, EMI options, or even post-purchase support."
    }
  ]);

  useEffect(() => {
    if (!latestResponse) {
      return;
    }
    setMessages((current) => [...current, { role: "assistant", content: latestResponse.response_text }]);
  }, [latestResponse]);

  function handleSend() {
    if (!draft.trim()) {
      return;
    }
    setMessages((current) => [...current, { role: "user", content: draft }]);
    onSend(draft);
    setDraft("");
  }

  async function handleVoiceInput() {
    if (recording && mediaRecorder) {
      mediaRecorder.stop();
      return;
    }

    const speechWindow = window as Window & {
      SpeechRecognition?: new () => any;
      webkitSpeechRecognition?: new () => any;
    };
    const SpeechRecognitionCtor = speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;

    if (SpeechRecognitionCtor) {
      try {
        const recognition = new SpeechRecognitionCtor();
        recognition.lang = "en-IN";
        recognition.interimResults = false;
        recognition.maxAlternatives = 1;
        setRecording(true);
        setVoiceStatus("Listening...");
        recognition.onresult = (event: any) => {
          const transcript = event.results[0]?.[0]?.transcript ?? "";
          setDraft(transcript);
          setVoiceStatus(transcript ? "Voice captured" : "No speech detected");
        };
        recognition.onerror = () => {
          setVoiceStatus("Browser speech recognition failed");
          setRecording(false);
        };
        recognition.onend = () => {
          setRecording(false);
        };
        recognition.start();
        return;
      } catch {
        setVoiceStatus("Falling back to server transcription...");
      }
    }

    try {
      setVoiceStatus("Listening...");
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.ondataavailable = (event) => chunks.push(event.data);
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        setVoiceStatus("Transcribing...");
        try {
          const transcript = await api.transcribeVoice(token, new Blob(chunks, { type: "audio/webm" }));
          setDraft(transcript.text);
          setVoiceStatus(transcript.text ? "Voice captured" : "No speech detected");
        } catch (error) {
          setVoiceStatus(error instanceof Error ? error.message : "Voice input is unavailable");
        }
      };
      recorder.start();
      setMediaRecorder(recorder);
      setRecording(true);
    } catch {
      setVoiceStatus("Microphone permission is unavailable");
    }
  }

  async function speakLatest() {
    if (!latestResponse?.response_text) return;
    try {
      setVoiceStatus("Preparing audio...");
      const audio = await api.synthesizeVoice(token, latestResponse.response_text);
      const url = URL.createObjectURL(audio);
      const player = new Audio(url);
      player.onended = () => URL.revokeObjectURL(url);
      await player.play();
      setVoiceStatus("Playing response");
    } catch {
      setVoiceStatus("Voice output is unavailable");
    }
  }

  return (
    <section className="rounded-3xl border border-white/60 bg-white/80 p-6 shadow-xl backdrop-blur">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm uppercase tracking-[0.3em] text-ember">Conversation</p>
          <h2 className="mt-2 font-display text-3xl text-ink">Live shopping chat</h2>
        </div>
        <span className={`rounded-full px-3 py-1 text-sm ${connected ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-500"}`}>
          {connected ? "WebSocket connected" : transport === "http" ? "HTTP fallback" : "Connecting..."}
        </span>
      </div>
      <div className="mt-6 h-[420px] space-y-4 overflow-y-auto rounded-2xl bg-canvas p-4">
        {messages.map((message, index) => (
          <div
            key={`${message.role}-${index}`}
            className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm ${
              message.role === "user" ? "ml-auto bg-ink text-white" : "bg-white text-slate-700"
            }`}
          >
            {message.content}
          </div>
        ))}
      </div>
      <div className="mt-4 flex gap-3">
        <textarea
          className="min-h-[96px] flex-1 rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-ember"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="Ask for a product recommendation, comparison, or support help"
        />
        <button className="rounded-2xl bg-ember px-5 py-3 font-medium text-white hover:bg-orange-600" onClick={handleSend}>
          Send
        </button>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          className={`rounded-xl px-4 py-2 text-sm font-medium ${recording ? "bg-red-100 text-red-700" : "bg-white text-slate-700"}`}
          onClick={handleVoiceInput}
        >
          {recording ? "Stop voice" : "Voice input"}
        </button>
        <button
          className="rounded-xl bg-white px-4 py-2 text-sm font-medium text-slate-700 disabled:opacity-40"
          disabled={!latestResponse}
          onClick={speakLatest}
        >
          Read response
        </button>
        {voiceStatus ? <span className="text-xs text-slate-500">{voiceStatus}</span> : null}
      </div>
      {latestResponse?.follow_up_questions.length ? (
        <div className="mt-4 flex flex-wrap gap-2">
          {latestResponse.follow_up_questions.map((question) => (
            <button
              key={question}
              className="rounded-full bg-white px-4 py-2 text-xs text-slate-600 shadow-sm hover:text-ink"
              onClick={() => {
                setDraft(question);
              }}
            >
              {question}
            </button>
          ))}
        </div>
      ) : null}
    </section>
  );
}
