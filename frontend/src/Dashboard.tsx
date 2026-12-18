import { FormEvent, useEffect, useState } from "react";
import {
  Classroom,
  ClassroomAnnouncement,
  createClassroom,
  joinClassroom,
  Lecture,
  listClassroomAnnouncements,
  listClassrooms,
  listLectures,
  searchClassroom,
  SearchResult,
  User,
} from "./api";
import KebabMenu from "./KebabMenu";
import LectureRecorder from "./LectureRecorder";
import LectureView from "./LectureView";
import Settings from "./Settings";

interface DashboardProps {
  user: User;
  token: string;
  onLogout: () => void;
}

const ACCOUNT_TYPES = [
  "School student",
  "University student",
  "Teacher or lecturer",
  "Coaching academy or institute",
  "Corporate or training team",
  "Parent",
  "Self learner",
];

export default function Dashboard({ user, token, onLogout }: DashboardProps) {
  const [accountType, setAccountType] = useState<string | null>(user.account_type ?? null);
  const [classrooms, setClassrooms] = useState<Classroom[]>([]);
  const [selected, setSelected] = useState<Classroom | null>(null);
  const [selectedLectureId, setSelectedLectureId] = useState<number | null>(null);
  const [lectures, setLectures] = useState<Lecture[]>([]);
  const [tab, setTab] = useState<"lectures" | "announcements">("lectures");
  const [announcements, setAnnouncements] = useState<ClassroomAnnouncement[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchResult[] | null>(null);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const [toast, setToast] = useState<string>("");
  const [showSettings, setShowSettings] = useState(false);
  const [name, setName] = useState("");
  const [subject, setSubject] = useState("");
  const [joinCode, setJoinCode] = useState("");
  const [error, setError] = useState("");

  async function refreshClassrooms() {
    try {
      setClassrooms(await listClassrooms(token));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error loading classrooms");
    }
  }

  useEffect(() => {
    refreshClassrooms();
  }, [token]);

  async function handleSelect(c: Classroom) {
    setSelected(c);
    setSelectedLectureId(null);
    setSearchResults(null);
    setError("");
    try {
      const [lecs, anns] = await Promise.all([
        listLectures(token, c.id),
        listClassroomAnnouncements(token, c.id),
      ]);
      setLectures(lecs);
      setAnnouncements(anns);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error loading lectures");
    }
  }

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (!selected || !searchQuery.trim()) {
      setSearchResults(null);
      return;
    }
    try {
      setSearchResults(await searchClassroom(token, selected.id, searchQuery));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    }
  }

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await createClassroom(token, name, subject);
      setName("");
      setSubject("");
      await refreshClassrooms();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create");
    }
  }

  async function handleJoin(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await joinClassroom(token, joinCode);
      setJoinCode("");
      await refreshClassrooms();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to join");
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 px-4 py-3 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-bold">Classmate AI</h1>
          <p className="text-xs text-slate-500">
            {user.full_name} · <span className="capitalize">{user.role}</span>
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowSettings(true)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-100"
          >
            Settings
          </button>
          <button
            onClick={onLogout}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-100"
          >
            Sign out
          </button>
        </div>
      </header>

      {!accountType ? (
        <main className="max-w-lg mx-auto p-6 mt-8 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
          <h2 className="text-lg font-bold">How will you use ClassMate AI?</h2>
          <div className="grid grid-cols-1 gap-2">
            {ACCOUNT_TYPES.map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={async () => {
                  const res = await fetch(`${import.meta.env.VITE_API_URL ?? "/api"}/auth/me`, {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                    body: JSON.stringify({ account_type: opt }),
                  });
                  if (res.ok) setAccountType(opt);
                }}
                className="text-left rounded-xl border border-slate-200 dark:border-slate-700 px-4 py-2.5 text-sm font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                {opt}
              </button>
            ))}
          </div>
        </main>
      ) : showSettings ? (
        <Settings
          user={user}
          token={token}
          onBack={() => setShowSettings(false)}
          onLogout={onLogout}
          onUserUpdated={() => {}}
        />
      ) : (
      <main className="max-w-3xl mx-auto p-4 space-y-6">
        {toast && (
          <div className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800 border border-emerald-200">
            {toast}
          </div>
        )}
        {error && (
          <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 border border-red-200">
            {error}
          </div>
        )}

        {user.role === "teacher" ? (
          <form
            onSubmit={handleCreate}
            className="rounded-xl bg-white p-4 border border-slate-200 space-y-3"
          >
            <h2 className="text-sm font-semibold">Create Classroom</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input
                type="text"
                required
                placeholder="Classroom name (e.g. Physics 101)"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Subject (optional)"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              className="w-full sm:w-auto rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              Create
            </button>
          </form>
        ) : (
          <form
            onSubmit={handleJoin}
            className="rounded-xl bg-white p-4 border border-slate-200 flex flex-col sm:flex-row gap-3"
          >
            <input
              type="text"
              required
              placeholder="Enter join code"
              value={joinCode}
              onChange={(e) => setJoinCode(e.target.value)}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase"
            />
            <button
              type="submit"
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              Join Classroom
            </button>
          </form>
        )}

        <section className="space-y-2">
          <h2 className="text-sm font-semibold text-slate-700">Your Classrooms</h2>
          {classrooms.length === 0 ? (
            <div className="rounded-xl bg-white p-6 border border-dashed border-slate-300 text-center text-sm text-slate-500">
              {user.role === "teacher"
                ? "No classrooms yet. Create one above to get a join code."
                : "No classrooms yet. Enter a teacher's join code above to join."}
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {classrooms.map((c) => (
                <button
                  key={c.id}
                  onClick={() => handleSelect(c)}
                  className={`text-left rounded-xl p-4 border transition ${
                    selected?.id === c.id
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-white border-slate-200 hover:border-slate-400"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="font-semibold">{c.name}</div>
                      {c.subject && (
                        <div className={`text-xs ${selected?.id === c.id ? "text-slate-300" : "text-slate-500"}`}>
                          {c.subject}
                        </div>
                      )}
                    </div>
                    <KebabMenu
                      label={`${c.name} actions`}
                      dark={selected?.id === c.id}
                      items={
                        user.role === "teacher"
                          ? [
                              {
                                label: copiedId === c.id ? "Copied!" : "Copy code",
                                onClick: () => {
                                  navigator.clipboard?.writeText(c.join_code);
                                  setCopiedId(c.id);
                                  setTimeout(() => setCopiedId(null), 2000);
                                },
                              },
                              {
                                label: "Share",
                                onClick: () => {
                                  const msg = `Join ${c.name} on Classmate AI with code ${c.join_code}: ${window.location.origin}`;
                                  if (navigator.share) {
                                    navigator.share({ title: c.name, text: msg }).catch(() => {});
                                  } else {
                                    window.open(`https://wa.me/?text=${encodeURIComponent(msg)}`, "_blank", "noopener,noreferrer");
                                  }
                                },
                              },
                              {
                                label: "Delete",
                                danger: true,
                                onClick: async () => {
                                  const typed = window.prompt(`Type "${c.name}" to confirm deleting this classroom:`);
                                  if (typed !== c.name) return;
                                  const res = await fetch(`${import.meta.env.VITE_API_URL ?? "/api"}/classrooms/${c.id}`, {
                                    method: "DELETE",
                                    headers: { Authorization: `Bearer ${token}` },
                                  });
                                  if (!res.ok) {
                                    const err = await res.json().catch(() => ({}));
                                    return setError(err.detail || "Failed to delete classroom");
                                  }
                                  setClassrooms((prev) => prev.filter((x) => x.id !== c.id));
                                  if (selected?.id === c.id) setSelected(null);
                                  setToast("Classroom deleted");
                                  setTimeout(() => setToast(""), 3000);
                                },
                              },
                            ]
                          : [
                              {
                                label: "Leave classroom",
                                danger: true,
                                onClick: async () => {
                                  if (!window.confirm(`Leave ${c.name}?`)) return;
                                  await fetch(`${import.meta.env.VITE_API_URL ?? "/api"}/classrooms/${c.id}/leave`, {
                                    method: "POST",
                                    headers: { Authorization: `Bearer ${token}` },
                                  });
                                  if (selected?.id === c.id) setSelected(null);
                                  await refreshClassrooms();
                                },
                              },
                            ]
                      }
                    />
                  </div>
                  {user.role === "teacher" && (
                    <div className={`mt-2 text-xs ${selected?.id === c.id ? "text-slate-300" : "text-slate-500"}`}>
                      Code: <span className="font-mono select-all">{c.join_code}</span>
                    </div>
                  )}
                </button>
              ))}
            </div>
          )}
        </section>

        {selected && selectedLectureId !== null ? (
          <LectureView
            token={token}
            user={user}
            classroomId={selected.id}
            lectureId={selectedLectureId}
            onBack={() => {
              setSelectedLectureId(null);
              handleSelect(selected);
            }}
          />
        ) : selected && (
          <div className="space-y-4">
            {user.role === "teacher" && (
              <LectureRecorder
                token={token}
                classroomId={selected.id}
                onUploaded={() => handleSelect(selected)}
              />
            )}
            <section className="rounded-xl bg-white p-4 border border-slate-200 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setTab("lectures")}
                    className={`text-xs px-3 py-1 rounded-lg font-medium ${tab === "lectures" ? "bg-slate-900 text-white" : "bg-slate-100"}`}
                  >
                    Lectures
                  </button>
                  <button
                    type="button"
                    onClick={() => setTab("announcements")}
                    className={`text-xs px-3 py-1 rounded-lg font-medium ${tab === "announcements" ? "bg-slate-900 text-white" : "bg-slate-100"}`}
                  >
                    Announcements ({announcements.length})
                  </button>
                </div>
                <button
                  type="button"
                  onClick={() => handleSelect(selected)}
                  className="text-xs text-slate-600 hover:underline"
                >
                  Refresh status
                </button>
              </div>

              <form onSubmit={handleSearch} className="flex gap-2">
                <input
                  type="text"
                  placeholder="Search lectures & transcripts..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
                <button type="submit" className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs text-white">
                  Search
                </button>
              </form>

              {searchResults !== null ? (
                <ul className="divide-y divide-slate-100">
                  {searchResults.length === 0 ? (
                    <li className="py-2 text-xs text-slate-500">No matches found.</li>
                  ) : (
                    searchResults.map((r) => (
                      <li key={r.lecture_id} className="py-2 text-sm">
                        <button
                          type="button"
                          onClick={() => setSelectedLectureId(r.lecture_id)}
                          className="font-medium text-blue-600 hover:underline"
                        >
                          {r.title}
                        </button>
                      </li>
                    ))
                  )}
                </ul>
              ) : tab === "announcements" ? (
                announcements.length === 0 ? (
                  <p className="text-sm text-slate-500">No announcements yet.</p>
                ) : (
                  <ul className="divide-y divide-slate-100">
                    {announcements.map((a, i) => (
                      <li key={i} className="py-2 text-sm flex items-center justify-between gap-2">
                        <span>
                          <strong className="uppercase text-xs mr-1">[{a.type}]</strong>
                          {a.text}
                        </span>
                        <button
                          type="button"
                          onClick={() => setSelectedLectureId(a.lecture_id)}
                          className="text-xs text-blue-600 hover:underline shrink-0"
                        >
                          {a.lecture_title}
                        </button>
                      </li>
                    ))}
                  </ul>
                )
              ) : lectures.length === 0 ? (
                <p className="text-sm text-slate-500">No lectures available.</p>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {lectures.map((lec) => (
                    <li key={lec.id} className="py-2 flex items-center justify-between text-sm">
                      <button
                        type="button"
                        onClick={() => setSelectedLectureId(lec.id)}
                        className="font-medium text-blue-600 hover:underline text-left"
                      >
                        {lec.title}
                      </button>
                      <div className="flex items-center gap-2">
                        <span
                          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                            lec.is_published
                              ? "bg-emerald-50 text-emerald-700"
                              : lec.status === "failed"
                                ? "bg-red-50 text-red-700"
                                : lec.status === "completed"
                                  ? "bg-blue-50 text-blue-700"
                                  : "bg-amber-50 text-amber-700"
                          }`}
                        >
                          {lec.is_published ? "Published" : lec.status}
                        </span>
                        {user.role === "teacher" && (
                          <KebabMenu
                            label={`${lec.title} actions`}
                            items={[
                              {
                                label: "Open",
                                onClick: () => setSelectedLectureId(lec.id),
                              },
                              {
                                label: "Delete",
                                danger: true,
                                onClick: async () => {
                                  if (!window.confirm(`Delete lecture "${lec.title}"?`)) return;
                                  const res = await fetch(
                                    `${import.meta.env.VITE_API_URL ?? "/api"}/classrooms/${selected.id}/lectures/${lec.id}`,
                                    { method: "DELETE", headers: { Authorization: `Bearer ${token}` } }
                                  );
                                  if (!res.ok) {
                                    const err = await res.json().catch(() => ({}));
                                    return setError(err.detail || "Failed to delete lecture");
                                  }
                                  setLectures((prev) => prev.filter((x) => x.id !== lec.id));
                                  setToast("Lecture deleted");
                                  setTimeout(() => setToast(""), 3000);
                                },
                              },
                            ]}
                          />
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        )}
      </main>
      )}
    </div>
  );
}
