const API_BASE = import.meta.env.VITE_API_URL ?? "/api";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: "teacher" | "student";
  account_type?: string | null;
}

function formatApiError(err: unknown, fallback: string): string {
  if (err && typeof err === "object" && "detail" in err) {
    const detail = (err as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            const loc = Array.isArray((item as { loc?: unknown[] }).loc)
              ? (item as { loc: unknown[] }).loc.slice(-1)[0]
              : "";
            return loc ? `${loc}: ${(item as { msg: string }).msg}` : String((item as { msg: string }).msg);
          }
          return String(item);
        })
        .join("; ");
    }
  }
  return fallback;
}

async function safeFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(input, init);
  } catch {
    throw new Error("Can't reach the server. Is the backend running?");
  }
  if (res.status === 401 && !String(input).includes("/auth/login")) {
    localStorage.removeItem("token");
    window.location.reload();
    throw new Error("Session expired, please log in again");
  }
  return res;
}

export async function registerUser(data: {
  email: string;
  full_name: string;
  password: string;
  role: "teacher" | "student";
}): Promise<User> {
  const res = await safeFetch(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(formatApiError(err, "Registration failed"));
  }
  return res.json();
}

export async function loginUser(email: string, password: string): Promise<string> {
  const res = await safeFetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(formatApiError(err, "Login failed"));
  }
  const data = await res.json();
  return data.access_token;
}

export async function getMe(token: string): Promise<User> {
  const res = await fetch(`${API_BASE}/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    throw new Error("Session expired");
  }
  return res.json();
}

export interface Classroom {
  id: number;
  name: string;
  subject: string | null;
  join_code: string;
  teacher_id: number;
}

export interface Lecture {
  id: number;
  classroom_id: number;
  title: string;
  language: string;
  status: string;
  progress_percent?: number;
  error_message?: string | null;
  is_published: boolean;
}

export interface Segment {
  id: number;
  start_time: number;
  end_time: number;
  text: string;
}

export interface NotePoint {
  text: string;
  segment_id: number;
}

export interface Announcement {
  type: "exam" | "quiz" | "assignment" | "deadline";
  text: string;
  segment_id: number;
}

export interface LectureNotes {
  id: number;
  lecture_id: number;
  language: string;
  notes: NotePoint[];
  announcements: Announcement[];
}

export interface LectureDetail extends Lecture {
  transcript_text: string | null;
  cleaned_transcript_text: string | null;
  segments: Segment[];
  latest_note: LectureNotes | null;
}

export async function listClassrooms(token: string): Promise<Classroom[]> {
  const res = await fetch(`${API_BASE}/classrooms`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to load classrooms");
  return res.json();
}

export async function createClassroom(
  token: string,
  name: string,
  subject?: string
): Promise<Classroom> {
  const res = await fetch(`${API_BASE}/classrooms`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ name, subject: subject || null }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to create classroom");
  }
  return res.json();
}

export async function joinClassroom(token: string, joinCode: string): Promise<void> {
  const res = await fetch(`${API_BASE}/classrooms/join`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ join_code: joinCode }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to join classroom");
  }
}

export async function listLectures(token: string, classroomId: number): Promise<Lecture[]> {
  const res = await fetch(`${API_BASE}/classrooms/${classroomId}/lectures`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to load lectures");
  return res.json();
}

export async function uploadLectureAudio(
  token: string,
  classroomId: number,
  title: string,
  language: string,
  file: Blob,
  filename: string
): Promise<Lecture> {
  const form = new FormData();
  form.append("title", title);
  form.append("language", language);
  form.append("file", file, filename);

  const res = await fetch(`${API_BASE}/classrooms/${classroomId}/lectures/upload`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Upload failed");
  }
  return res.json();
}

export async function getLectureDetail(
  token: string,
  classroomId: number,
  lectureId: number
): Promise<LectureDetail> {
  const res = await fetch(`${API_BASE}/classrooms/${classroomId}/lectures/${lectureId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to load lecture");
  return res.json();
}

export async function generateNotes(
  token: string,
  classroomId: number,
  lectureId: number,
  language: string
): Promise<LectureNotes> {
  const res = await fetch(`${API_BASE}/classrooms/${classroomId}/lectures/${lectureId}/notes`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ language }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to generate notes");
  }
  return res.json();
}

export async function saveEditedNotes(
  token: string,
  classroomId: number,
  lectureId: number,
  noteId: number,
  notes: NotePoint[],
  announcements: Announcement[]
): Promise<LectureNotes> {
  const res = await fetch(
    `${API_BASE}/classrooms/${classroomId}/lectures/${lectureId}/notes/${noteId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ notes, announcements }),
    }
  );
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to save notes");
  }
  return res.json();
}

export async function publishLecture(
  token: string,
  classroomId: number,
  lectureId: number
): Promise<Lecture> {
  const res = await fetch(
    `${API_BASE}/classrooms/${classroomId}/lectures/${lectureId}/publish`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!res.ok) throw new Error("Failed to publish");
  return res.json();
}

export async function retryTranscription(
  token: string,
  classroomId: number,
  lectureId: number
): Promise<Lecture> {
  const res = await fetch(
    `${API_BASE}/classrooms/${classroomId}/lectures/${lectureId}/retry`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!res.ok) throw new Error("Failed to retry transcription");
  return res.json();
}

export async function saveCleanedTranscript(
  token: string,
  classroomId: number,
  lectureId: number,
  cleanedText: string
): Promise<Lecture> {
  const res = await fetch(
    `${API_BASE}/classrooms/${classroomId}/lectures/${lectureId}/cleaned-transcript`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ cleaned_transcript_text: cleanedText }),
    }
  );
  if (!res.ok) throw new Error("Failed to save cleaned transcript");
  return res.json();
}

export interface SearchResult {
  lecture_id: number;
  title: string;
  language: string;
}

export interface ClassroomAnnouncement {
  lecture_id: number;
  lecture_title: string;
  type: "exam" | "quiz" | "assignment" | "deadline";
  text: string;
  segment_id: number;
}

export async function searchClassroom(
  token: string,
  classroomId: number,
  q: string
): Promise<SearchResult[]> {
  const res = await fetch(
    `${API_BASE}/classrooms/${classroomId}/search?q=${encodeURIComponent(q)}`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (!res.ok) throw new Error("Search failed");
  return res.json();
}

export async function listClassroomAnnouncements(
  token: string,
  classroomId: number
): Promise<ClassroomAnnouncement[]> {
  const res = await fetch(`${API_BASE}/classrooms/${classroomId}/announcements`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to load announcements");
  return res.json();
}

export interface ChatAnswer {
  answer: string;
  citations: number[];
}

export interface StudyPack {
  mcqs: { question: string; options: string[]; correct_index: number; segment_id: number }[];
  flashcards: { front: string; back: string; segment_id: number }[];
  revision_questions: { question: string; answer: string; segment_id: number }[];
}

export async function askLecture(
  token: string,
  classroomId: number,
  lectureId: number,
  question: string,
  language: string
): Promise<ChatAnswer> {
  const res = await fetch(
    `${API_BASE}/classrooms/${classroomId}/lectures/${lectureId}/chat`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ question, language }),
    }
  );
  if (!res.ok) throw new Error("Chat failed");
  return res.json();
}

export async function generateStudyPack(
  token: string,
  classroomId: number,
  lectureId: number,
  language: string
): Promise<StudyPack> {
  const res = await fetch(
    `${API_BASE}/classrooms/${classroomId}/lectures/${lectureId}/study-pack`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ language }),
    }
  );
  if (!res.ok) throw new Error("Study pack generation failed");
  return res.json();
}

export async function fetchAuthorizedAudioUrl(
  token: string,
  classroomId: number,
  lectureId: number
): Promise<string> {
  const res = await fetch(
    `${API_BASE}/classrooms/${classroomId}/lectures/${lectureId}/audio`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (!res.ok) throw new Error("Audio unavailable");
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}
