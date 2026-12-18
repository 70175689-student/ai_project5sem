import { FormEvent, useEffect, useRef, useState } from "react";
import { uploadLectureAudio } from "./api";

interface LectureRecorderProps {
  token: string;
  classroomId: number;
  onUploaded: () => void;
}

export default function LectureRecorder({ token, classroomId, onUploaded }: LectureRecorderProps) {
  const [title, setTitle] = useState("");
  const [language, setLanguage] = useState("ur-Latn");
  const [consent, setConsent] = useState(false);
  const [noLimit, setNoLimit] = useState(false);
  const [limitH, setLimitH] = useState(3);
  const [limitM, setLimitM] = useState(0);
  const [limitS, setLimitS] = useState(0);
  const [recState, setRecState] = useState<"idle" | "recording" | "paused" | "stopped">("idle");
  const [elapsedSec, setElapsedSec] = useState(0);
  const [byteSize, setByteSize] = useState(0);
  const [safeStatus, setSafeStatus] = useState("");
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const wakeLockRef = useRef<{ release: () => Promise<void> } | null>(null);
  const startedAtRef = useRef<number>(0);
  const pausedAtRef = useRef<number>(0);
  const pausedTotalMsRef = useRef<number>(0);
  const autoStoppedRef = useRef<boolean>(false);

  async function acquireWakeLock() {
    try {
      const nav = navigator as Navigator & { wakeLock?: { request: (t: string) => Promise<{ release: () => Promise<void> }> } };
      if (nav.wakeLock) {
        wakeLockRef.current = await nav.wakeLock.request("screen");
      }
    } catch {
      // Ignore if unsupported
    }
  }

  useEffect(() => {
    function onVis() {
      if (document.visibilityState === "visible" && recState === "recording") {
        acquireWakeLock();
      }
    }
    function onBeforeUnload(e: BeforeUnloadEvent) {
      if (recState === "recording" || recState === "paused") {
        e.preventDefault();
        e.returnValue = "";
      }
    }
    document.addEventListener("visibilitychange", onVis);
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => {
      document.removeEventListener("visibilitychange", onVis);
      window.removeEventListener("beforeunload", onBeforeUnload);
    };
  }, [recState]);

  useEffect(() => {
    if (recState !== "recording") return;
    const maxSec = noLimit ? 0 : limitH * 3600 + limitM * 60 + limitS;
    const id = setInterval(() => {
      const sec = Math.floor((Date.now() - startedAtRef.current - pausedTotalMsRef.current) / 1000);
      setElapsedSec(sec);
      if (maxSec > 0 && sec >= maxSec) {
        autoStoppedRef.current = true;
        recorderRef.current?.stop();
        setRecState("stopped");
        setSafeStatus("Recording stopped: time limit reached");
      }
    }, 500);
    return () => clearInterval(id);
  }, [recState, noLimit, limitH, limitM, limitS]);

  async function startRecording() {
    setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      startedAtRef.current = Date.now();
      pausedTotalMsRef.current = 0;
      autoStoppedRef.current = false;
      setElapsedSec(0);
      setByteSize(0);
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) {
          chunksRef.current.push(e.data);
          setByteSize((b) => b + e.data.size);
          localStorage.setItem(`rec_backup_${classroomId}`, String(chunksRef.current.length));
          setSafeStatus("Saved");
        }
      };
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        setRecordedBlob(blob);
        stream.getTracks().forEach((t) => t.stop());
        wakeLockRef.current?.release().catch(() => {});
        if (autoStoppedRef.current && consent && title.trim()) {
          uploadLectureAudio(token, classroomId, title, language, blob, "recording.webm")
            .then(() => {
              setTitle("");
              setRecordedBlob(null);
              setRecState("idle");
              onUploaded();
            })
            .catch(() => {});
        }
      };
      recorder.start(30000);
      recorderRef.current = recorder;
      await acquireWakeLock();
      setFile(null);
      setRecordedBlob(null);
      setSafeStatus("Recording is safe");
      setRecState("recording");
    } catch {
      setError("Microphone access denied or unavailable.");
    }
  }

  function pauseRecording() {
    pausedAtRef.current = Date.now();
    recorderRef.current?.pause();
    setRecState("paused");
  }

  function resumeRecording() {
    pausedTotalMsRef.current += Date.now() - pausedAtRef.current;
    recorderRef.current?.resume();
    setRecState("recording");
  }

  function stopRecording() {
    recorderRef.current?.stop();
    setRecState("stopped");
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!consent) return setError("Please confirm recording consent before submitting.");
    const audioBlob = file || recordedBlob;
    if (!audioBlob) return setError("Record audio or select a file first.");
    setError("");
    setSubmitting(true);
    try {
      const filename = file ? file.name : "recording.webm";
      await uploadLectureAudio(token, classroomId, title, language, audioBlob, filename);
      localStorage.removeItem(`rec_backup_${classroomId}`);
      setTitle("");
      setFile(null);
      setRecordedBlob(null);
      setRecState("idle");
      setSafeStatus("");
      onUploaded();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setSubmitting(false);
    }
  }

  const mins = Math.floor(elapsedSec / 60);
  const secs = String(elapsedSec % 60).padStart(2, "0");
  const maxSeconds = noLimit ? 0 : limitH * 3600 + limitM * 60 + limitS;
  const remaining = maxSeconds > 0 ? Math.max(0, maxSeconds - elapsedSec) : 0;
  const nearMax = maxSeconds > 600 && remaining <= 300 && recState === "recording";

  return (
    <form onSubmit={handleSubmit} className="rounded-xl bg-white p-4 border border-slate-200 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Record or Upload Lecture</h3>
        {(recState === "recording" || recState === "paused") && (
          <div className="flex items-center gap-3">
            <span className="inline-block h-2.5 w-2.5 rounded-full bg-red-600 animate-pulse" />
            <span className="text-lg font-semibold tabular-nums">{mins}:{secs}</span>
            {maxSeconds > 0 && (
              <span className="text-xs text-slate-500">
                Time left: {Math.floor(remaining / 60)}:{String(remaining % 60).padStart(2, "0")}
              </span>
            )}
            <span className="text-xs text-emerald-700">✓ {safeStatus || "Saved"}</span>
          </div>
        )}
      </div>
      {safeStatus === "Recording stopped: time limit reached" && recState === "stopped" && (
        <div className="rounded-lg bg-blue-50 px-3 py-2 text-xs text-blue-800 border border-blue-200">
          ℹ Recording stopped: time limit reached
        </div>
      )}
      <p className="text-xs text-slate-500">
        On phones, keep the screen on while recording until the Android app is installed.
      </p>
      {nearMax && (
        <div className="rounded-lg bg-blue-50 px-3 py-2 text-xs text-blue-800 border border-blue-200">
          ℹ Less than 5 minutes remaining before auto-stop.
        </div>
      )}
      {error && (
        <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700 border border-red-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <input
          type="text"
          required
          placeholder="Lecture title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <select
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
        >
          <option value="en">English</option>
          <option value="ur">Urdu (اردو)</option>
          <option value="ur-Latn">Roman Urdu / Mixed</option>
        </select>
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <span className="font-medium text-slate-700">Auto-stop after:</span>
          <input type="number" min={0} disabled={noLimit} value={limitH} onChange={(e) => setLimitH(Number(e.target.value))} aria-label="Hours" className="w-12 rounded border border-slate-300 px-1.5 py-1 text-xs disabled:opacity-50" />h
          <input type="number" min={0} max={59} disabled={noLimit} value={limitM} onChange={(e) => setLimitM(Number(e.target.value))} aria-label="Minutes" className="w-12 rounded border border-slate-300 px-1.5 py-1 text-xs disabled:opacity-50" />m
          <input type="number" min={0} max={59} disabled={noLimit} value={limitS} onChange={(e) => setLimitS(Number(e.target.value))} aria-label="Seconds" className="w-12 rounded border border-slate-300 px-1.5 py-1 text-xs disabled:opacity-50" />s
          <label className="flex items-center gap-1 ml-1">
            <input type="checkbox" checked={noLimit} onChange={(e) => setNoLimit(e.target.checked)} />
            No limit
          </label>
        </div>
      </div>
      <p className="text-[11px] text-slate-400">Default 3 hours; warns 5 minutes before stopping.</p>

      <div className="flex flex-wrap gap-2">
        {(recState === "idle" || recState === "stopped") && (
          <button type="button" onClick={startRecording} className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700">
            Start Recording
          </button>
        )}
        {recState === "recording" && (
          <button type="button" onClick={pauseRecording} className="rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-medium text-white">
            Pause
          </button>
        )}
        {recState === "paused" && (
          <button type="button" onClick={resumeRecording} className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white">
            Resume
          </button>
        )}
        {(recState === "recording" || recState === "paused") && (
          <button type="button" onClick={stopRecording} className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-white">
            Stop
          </button>
        )}
        <label className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium cursor-pointer hover:bg-slate-50">
          {file ? file.name : "Or Upload (.mp3, .wav, .m4a, .webm)"}
          <input
            type="file"
            accept=".mp3,.wav,.m4a,.webm"
            className="hidden"
            onChange={(e) => {
              setFile(e.target.files?.[0] || null);
              setRecordedBlob(null);
            }}
          />
        </label>
      </div>

      <label className="flex items-start gap-2 text-xs text-slate-600">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5" />
        <span>I confirm I have consent to record and process this lecture audio.</span>
      </label>

      <button type="submit" disabled={submitting} className="w-full sm:w-auto rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50">
        {submitting ? "Uploading..." : "Upload & Transcribe"}
      </button>
    </form>
  );
}
