import { useEffect, useRef, useState } from "react";
import { getLabels } from "./i18n";
import {
  askLecture,
  ChatAnswer,
  fetchAuthorizedAudioUrl,
  generateNotes,
  generateStudyPack,
  getLectureDetail,
  LectureDetail,
  NotePoint,
  publishLecture,
  retryTranscription,
  saveCleanedTranscript,
  saveEditedNotes,
  StudyPack,
  User,
} from "./api";

interface LectureViewProps {
  token: string;
  user: User;
  classroomId: number;
  lectureId: number;
  onBack: () => void;
}

export default function LectureView({
  token,
  user,
  classroomId,
  lectureId,
  onBack,
}: LectureViewProps) {
  const [lecture, setLecture] = useState<LectureDetail | null>(null);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [notesDraft, setNotesDraft] = useState<NotePoint[]>([]);
  const [cleanedDraft, setCleanedDraft] = useState("");
  const [noteLang, setNoteLang] = useState("en");
  const [viewLang, setViewLang] = useState("en");
  const [studyLang, setStudyLang] = useState("en");
  const [chatQ, setChatQ] = useState("");
  const [chatAns, setChatAns] = useState<ChatAnswer | null>(null);
  const [studyPack, setStudyPack] = useState<StudyPack | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  async function load() {
    setError("");
    try {
      const data = await getLectureDetail(token, classroomId, lectureId);
      setLecture(data);
      setNotesDraft(data.latest_note?.notes ?? []);
      setCleanedDraft(data.cleaned_transcript_text ?? data.transcript_text ?? "");
      if (data.latest_note?.language) setViewLang(data.latest_note.language);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load lecture");
    }
  }

  useEffect(() => {
    load();
    let objectUrl: string | null = null;
    fetchAuthorizedAudioUrl(token, classroomId, lectureId)
      .then((url) => {
        objectUrl = url;
        setAudioUrl(url);
      })
      .catch(() => {});
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [token, classroomId, lectureId]);

  function seekTo(seconds: number) {
    if (audioRef.current) {
      audioRef.current.currentTime = seconds;
      audioRef.current.play().catch(() => {});
    }
  }

  function seekToSegment(segmentId: number) {
    const seg = lecture?.segments.find((s) => s.id === segmentId);
    if (seg) seekTo(seg.start_time);
  }

  async function handleGenerate() {
    setBusy(true);
    setError("");
    try {
      await generateNotes(token, classroomId, lectureId, noteLang);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleSave() {
    if (!lecture?.latest_note) return;
    setBusy(true);
    setError("");
    try {
      await saveEditedNotes(
        token,
        classroomId,
        lectureId,
        lecture.latest_note.id,
        notesDraft,
        lecture.latest_note.announcements
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  async function handlePublish() {
    setBusy(true);
    setError("");
    try {
      await publishLecture(token, classroomId, lectureId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Publish failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleRetry() {
    setBusy(true);
    setError("");
    try {
      await retryTranscription(token, classroomId, lectureId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Retry failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveCleaned() {
    setBusy(true);
    setError("");
    try {
      await saveCleanedTranscript(token, classroomId, lectureId, cleanedDraft);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save cleaned transcript");
    } finally {
      setBusy(false);
    }
  }

  async function handleAsk() {
    if (!chatQ.trim()) return;
    setBusy(true);
    setError("");
    try {
      setChatAns(await askLecture(token, classroomId, lectureId, chatQ, viewLang));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleStudyPack() {
    setBusy(true);
    setError("");
    try {
      setStudyPack(await generateStudyPack(token, classroomId, lectureId, viewLang));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Study pack failed");
    } finally {
      setBusy(false);
    }
  }

  if (!lecture) {
    return (
      <div className="space-y-3">
        <button onClick={onBack} className="text-sm text-slate-600 hover:underline">
          ← Back
        </button>
        {error ? <p className="text-sm text-red-600">{error}</p> : <p className="text-sm">Loading...</p>}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <button onClick={onBack} className="text-sm text-slate-600 hover:underline">
          ← Back to lectures
        </button>
        <div className="flex items-center gap-2">
          {user.role === "teacher" && (
            <button
              type="button"
              onClick={async () => {
                if (!window.confirm(`Delete lecture "${lecture.title}"?`)) return;
                const res = await fetch(
                  `${import.meta.env.VITE_API_URL ?? "/api"}/classrooms/${classroomId}/lectures/${lectureId}`,
                  { method: "DELETE", headers: { Authorization: `Bearer ${token}` } }
                );
                if (res.ok) onBack();
              }}
              className="rounded bg-red-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-red-700"
            >
              Delete lecture
            </button>
          )}
          <span className="text-xs px-2 py-1 rounded bg-slate-200">
            {lecture.is_published
              ? "Published"
              : lecture.status === "processing"
                ? `processing (${lecture.progress_percent ?? 0}%)`
                : lecture.status}
          </span>
        </div>
      </div>

      <h2 className="text-lg font-bold">{lecture.title}</h2>
      {lecture.status === "failed" && lecture.error_message && (
        <div role="alert" className="rounded-lg bg-red-50 p-3 text-xs text-red-700 border border-red-200">
          Transcription failed: {lecture.error_message}
        </div>
      )}
      {error && <div className="rounded-lg bg-red-50 p-3 text-xs text-red-700">{error}</div>}

      {audioUrl && <audio ref={audioRef} controls src={audioUrl} className="w-full" />}

      {user.role === "teacher" && (
        <div className="rounded-xl bg-white p-4 border border-slate-200 flex flex-wrap gap-2 items-center">
          <select
            value={noteLang}
            onChange={(e) => setNoteLang(e.target.value)}
            className="rounded-lg border border-slate-300 px-2 py-1.5 text-xs bg-white"
          >
            <option value="en">English</option>
            <option value="ur">Urdu (اردو)</option>
            <option value="ur-Latn">Roman Urdu / Mixed</option>
          </select>
          <button
            onClick={handleGenerate}
            disabled={busy || lecture.segments.length === 0}
            className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
          >
            Generate Notes
          </button>
          {(lecture.status === "failed" ||
            (lecture.status === "processing" && lecture.segments.length === 0)) && (
            <button
              onClick={handleRetry}
              disabled={busy}
              className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
            >
              Retry Transcription
            </button>
          )}
          {lecture.status === "completed" && (
            <button
              onClick={async () => {
                setBusy(true);
                try {
                  await fetch(
                    `${import.meta.env.VITE_API_URL ?? "/api"}/classrooms/${classroomId}/lectures/${lectureId}/retranscribe`,
                    { method: "POST", headers: { Authorization: `Bearer ${token}` } }
                  );
                  await load();
                } finally {
                  setBusy(false);
                }
              }}
              disabled={busy}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium"
            >
              Re-transcribe
            </button>
          )}
          {lecture.latest_note && (
            <button
              onClick={handleSave}
              disabled={busy}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium"
            >
              Save Edits
            </button>
          )}
          {!lecture.is_published && (
            <button
              onClick={handlePublish}
              disabled={busy}
              className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white"
            >
              Approve & Publish
            </button>
          )}
        </div>
      )}

      {lecture.latest_note && (
        <section
          dir={viewLang === "ur" ? "rtl" : "ltr"}
          style={viewLang === "ur" ? { fontFamily: "'Noto Nastaliq Urdu', serif" } : undefined}
          className="rounded-xl bg-white p-4 border border-slate-200 space-y-3"
        >
          <div className="flex items-center justify-between gap-2" dir="ltr">
            <h3 className="text-sm font-semibold">{getLabels(viewLang).notes}</h3>
            <select
              value={viewLang}
              onChange={(e) => setViewLang(e.target.value)}
              className="rounded-lg border border-slate-300 px-2 py-1 text-xs bg-white"
            >
              <option value="en">English</option>
              <option value="ur">Urdu (اردو)</option>
              <option value="ur-Latn">Roman Urdu / Mixed</option>
            </select>
            <button
              type="button"
              onClick={async () => {
                const res = await fetch(
                  `${import.meta.env.VITE_API_URL ?? "/api"}/classrooms/${classroomId}/lectures/${lectureId}/notes/pdf`,
                  { headers: { Authorization: `Bearer ${token}` } }
                );
                if (!res.ok) {
                  const err = await res.json().catch(() => ({}));
                  return setError(err.detail || `PDF download failed (${res.status})`);
                }
                const url = URL.createObjectURL(await res.blob());
                const a = document.createElement("a");
                a.href = url;
                a.download = `lecture-${lectureId}-notes.pdf`;
                a.click();
                URL.revokeObjectURL(url);
              }}
              className="rounded-lg border border-slate-300 px-2 py-1 text-xs font-medium hover:bg-slate-50"
            >
              Download PDF
            </button>
          </div>
          <ul className="space-y-2">
            {notesDraft.map((pt, idx) => (
              <li key={idx} className="flex items-start gap-2 text-sm">
                {user.role === "teacher" ? (
                  <div className="flex-1 flex items-center gap-1">
                    <input
                      value={pt.text}
                      onChange={(e) => {
                        const next = [...notesDraft];
                        next[idx] = { ...pt, text: e.target.value };
                        setNotesDraft(next);
                      }}
                      className="flex-1 rounded border border-slate-300 px-2 py-1 text-sm"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        if (idx === 0) return;
                        const next = [...notesDraft];
                        [next[idx - 1], next[idx]] = [next[idx], next[idx - 1]];
                        setNotesDraft(next);
                      }}
                      className="text-xs px-1.5 py-0.5 border rounded"
                      title="Move up"
                    >
                      ↑
                    </button>
                    <button
                      type="button"
                      onClick={() => setNotesDraft(notesDraft.filter((_, i) => i !== idx))}
                      className="text-xs px-1.5 py-0.5 bg-red-50 text-red-700 border border-red-200 rounded"
                      title="Remove"
                    >
                      ×
                    </button>
                  </div>
                ) : (
                  <span className="flex-1">{pt.text}</span>
                )}
                <button
                  type="button"
                  onClick={() => seekToSegment(pt.segment_id)}
                  className="text-xs text-blue-600 hover:underline shrink-0"
                >
                  ▶ Seg #{pt.segment_id}
                </button>
              </li>
            ))}
          </ul>

          {lecture.latest_note.announcements.length > 0 && (
            <div className="pt-2 border-t border-slate-100 space-y-1">
              <h4 className="text-xs font-semibold uppercase text-slate-500">{getLabels(viewLang).important_announcements}</h4>
              {lecture.latest_note.announcements.map((a, i) => (
                <div key={i} className="text-sm flex items-center justify-between gap-2">
                  <span>
                    <strong className="uppercase text-xs mr-1">[{a.type}]</strong>
                    {a.text}
                  </span>
                  <button
                    type="button"
                    onClick={() => seekToSegment(a.segment_id)}
                    className="text-xs text-blue-600 hover:underline shrink-0"
                  >
                    ▶ Seg #{a.segment_id}
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {(user.role === "teacher" || lecture.cleaned_transcript_text) && (
        <section className="rounded-xl bg-white p-4 border border-slate-200 space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Cleaned Transcript</h3>
            {user.role === "teacher" && (
              <button
                type="button"
                onClick={handleSaveCleaned}
                disabled={busy}
                className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-medium"
              >
                Save Cleaned Transcript
              </button>
            )}
          </div>
          {user.role === "teacher" ? (
            <textarea
              rows={4}
              value={cleanedDraft}
              onChange={(e) => setCleanedDraft(e.target.value)}
              className="w-full rounded-lg border border-slate-300 p-2 text-sm"
            />
          ) : (
            <p className="text-sm whitespace-pre-wrap">{lecture.cleaned_transcript_text}</p>
          )}
        </section>
      )}

      <section className="rounded-xl bg-white p-4 border border-slate-200 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">Ask Lecture (Transcript-Only)</h3>
          <div className="flex items-center gap-2">
            <select
              value={studyLang}
              onChange={(e) => setStudyLang(e.target.value)}
              aria-label="Study pack language"
              className="rounded-lg border border-slate-300 px-2 py-1 text-xs bg-white"
            >
              <option value="en">English</option>
              <option value="ur">Urdu (اردو)</option>
              <option value="ur-Latn">Roman Urdu / Mixed</option>
            </select>
            <button
              type="button"
              onClick={async () => {
                setBusy(true);
                setError("");
                try {
                  setStudyPack(await generateStudyPack(token, classroomId, lectureId, studyLang));
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Study pack failed");
                } finally {
                  setBusy(false);
                }
              }}
              disabled={busy || lecture.segments.length === 0}
              className="rounded-lg bg-slate-900 px-3 py-1 text-xs font-medium text-white disabled:opacity-50"
            >
              Generate MCQs &amp; Flashcards
            </button>
          </div>
        </div>
        <div className="flex gap-2">
          <input
            type="text"
            placeholder="Ask a question about this lecture..."
            value={chatQ}
            onChange={(e) => setChatQ(e.target.value)}
            className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
          <button
            type="button"
            onClick={handleAsk}
            disabled={busy || lecture.segments.length === 0}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium"
          >
            Ask
          </button>
        </div>
        {chatAns && (
          <div className="rounded-lg bg-slate-50 p-3 text-sm space-y-1">
            <p>{chatAns.answer}</p>
            <div className="flex flex-wrap gap-2">
              {chatAns.citations.map((cid) => (
                <button
                  key={cid}
                  type="button"
                  onClick={() => seekToSegment(cid)}
                  className="text-xs text-blue-600 hover:underline"
                >
                  ▶ Seg #{cid}
                </button>
              ))}
            </div>
          </div>
        )}
        {studyPack && (
          <div className="space-y-3 pt-2 border-t border-slate-100 text-sm">
            <div>
              <h4 className="text-xs font-semibold uppercase text-slate-500 mb-1">{getLabels(studyLang).mcqs}</h4>
              {studyPack.mcqs.map((m, i) => (
                <div key={i} className="mb-2">
                  <p className="font-medium">
                    {i + 1}. {m.question}{" "}
                    <button onClick={() => seekToSegment(m.segment_id)} className="text-xs text-blue-600 hover:underline">
                      ▶ Seg #{m.segment_id}
                    </button>
                  </p>
                  <ul className="pl-4 text-xs text-slate-600">
                    {m.options.map((o, j) => (
                      <li key={j}>{j === m.correct_index ? `✓ ${o}` : o}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase text-slate-500 mb-1">{getLabels(studyLang).flashcards}</h4>
              {studyPack.flashcards.map((f, i) => (
                <div key={i} className="text-xs mb-1">
                  <strong>{f.front}:</strong> {f.back}{" "}
                  <button onClick={() => seekToSegment(f.segment_id)} className="text-blue-600 hover:underline">
                    ▶ Seg #{f.segment_id}
                  </button>
                </div>
              ))}
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase text-slate-500 mb-1">{getLabels(studyLang).revision_questions}</h4>
              {studyPack.revision_questions.map((r, i) => (
                <div key={i} className="text-xs mb-1">
                  <strong>Q:</strong> {r.question}: <em>{r.answer}</em>{" "}
                  <button onClick={() => seekToSegment(r.segment_id)} className="text-blue-600 hover:underline">
                    ▶ Seg #{r.segment_id}
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      <section className="rounded-xl bg-white p-4 border border-slate-200 space-y-2">
        <h3 className="text-sm font-semibold">Transcript</h3>
        {lecture.segments.length === 0 ? (
          <p className="text-sm text-slate-500">No transcript segments yet.</p>
        ) : (
          <ul className="space-y-1.5">
            {lecture.segments.map((seg) => (
              <li key={seg.id} className="text-sm flex gap-2">
                <button
                  type="button"
                  onClick={() => seekTo(seg.start_time)}
                  className="text-xs font-mono text-blue-600 hover:underline shrink-0"
                >
                  [{seg.start_time.toFixed(1)}s]
                </button>
                <span>{seg.text}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
