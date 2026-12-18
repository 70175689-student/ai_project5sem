import { FormEvent, useEffect, useState } from "react";
import { getMe, loginUser, registerUser, User } from "./api";
import Dashboard from "./Dashboard";
import { PrivacyPage, TermsPage } from "./LegalPages";

export default function App() {
  const [showAuth, setShowAuth] = useState(false);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [role, setRole] = useState<"student" | "teacher">("student");
  const [acceptedLegal, setAcceptedLegal] = useState(false);
  const [legalPage, setLegalPage] = useState<"privacy" | "terms" | null>(() =>
    window.location.pathname === "/privacy"
      ? "privacy"
      : window.location.pathname === "/terms"
        ? "terms"
        : null
  );
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (token) {
      getMe(token)
        .then(setUser)
        .catch(() => localStorage.removeItem("token"));
    }
  }, []);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (mode === "register") {
        await registerUser({ email, full_name: fullName, password, role });
      }
      const token = await loginUser(email, password);
      localStorage.setItem("token", token);
      setUser(await getMe(token));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  function handleLogout() {
    localStorage.removeItem("token");
    setUser(null);
  }

  if (legalPage === "privacy") {
    return <PrivacyPage onBack={() => setLegalPage(null)} />;
  }
  if (legalPage === "terms") {
    return <TermsPage onBack={() => setLegalPage(null)} />;
  }

  if (user) {
    const token = localStorage.getItem("token") || "";
    return <Dashboard user={user} token={token} onLogout={handleLogout} />;
  }

  if (!showAuth) {
    return (
      <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
        <header className="bg-white border-b border-slate-200 px-4 sm:px-8 py-4 flex items-center justify-between">
          <span className="text-lg font-bold tracking-tight">Classmate AI</span>
          <div className="flex gap-2">
            {mode === "register" && (
            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                required
                checked={acceptedLegal}
                onChange={(e) => setAcceptedLegal(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I accept the{" "}
                <button type="button" onClick={() => setLegalPage("privacy")} className="underline">Privacy Policy</button>{" "}
                and{" "}
                <button type="button" onClick={() => setLegalPage("terms")} className="underline">Terms and Conditions</button>.
              </span>
            </label>
          )}

          <button
              onClick={() => { setMode("login"); setShowAuth(true); }}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium hover:bg-slate-100"
            >
              Sign in
            </button>
            {mode === "register" && (
            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                required
                checked={acceptedLegal}
                onChange={(e) => setAcceptedLegal(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I accept the{" "}
                <button type="button" onClick={() => setLegalPage("privacy")} className="underline">Privacy Policy</button>{" "}
                and{" "}
                <button type="button" onClick={() => setLegalPage("terms")} className="underline">Terms and Conditions</button>.
              </span>
            </label>
          )}

          <button
              onClick={() => { setMode("register"); setShowAuth(true); }}
              className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
            >
              Get Started
            </button>
          </div>
        </header>

        <main className="flex-1 max-w-5xl mx-auto px-4 sm:px-8 py-12 sm:py-16 space-y-16">
          <section className="text-center space-y-4">
            <h1 className="text-3xl sm:text-5xl font-bold tracking-tight">
              Lecture Notes Grounded in Your Teacher&apos;s Words
            </h1>
            <p className="text-base sm:text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto">
              Record or upload lectures in English, Urdu, or Roman Urdu / Mixed.
              Every note, announcement, MCQ, and flashcard cites the exact audio timestamp.
            </p>
            <div className="pt-2 flex flex-wrap justify-center gap-3">
              <button
                onClick={() => { setMode("register"); setShowAuth(true); }}
                className="rounded-xl bg-slate-900 dark:bg-slate-100 dark:text-slate-900 px-6 py-3 text-sm font-semibold text-white hover:bg-slate-800"
              >
                Create Free Account
              </button>
              <button
                onClick={() => { setMode("login"); setShowAuth(true); }}
                className="rounded-xl border border-slate-300 dark:border-slate-700 px-6 py-3 text-sm font-semibold hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                Sign in
              </button>
            </div>
          </section>

          <section className="space-y-4">
            <h2 className="text-xl font-bold text-center">How It Works</h2>
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 text-sm">
              {[
                ["1. Create or Join", "Teachers create a classroom with a join code; students join with that code."],
                ["2. Record or Upload", "Record in the browser or upload mp3, wav, m4a, or webm lecture audio."],
                ["3. Review & Publish", "AI transcribes and drafts structured notes; teachers edit and publish."],
                ["4. Study & Listen", "Students read notes, take MCQs, and click timestamps to play audio."],
              ].map(([title, desc]) => (
                <div key={title} className="rounded-2xl bg-white dark:bg-slate-900 p-4 border border-slate-200 dark:border-slate-800 space-y-1">
                  <h3 className="font-semibold">{title}</h3>
                  <p className="text-xs text-slate-600 dark:text-slate-400">{desc}</p>
                </div>
              ))}
            </div>
          </section>

          <section className="space-y-4">
            <h2 className="text-xl font-bold text-center">Features</h2>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="rounded-2xl bg-white dark:bg-slate-900 p-5 border border-slate-200 dark:border-slate-800 space-y-1">
                <h3 className="font-semibold text-sm">Transcript-Only Notes</h3>
                <p className="text-xs text-slate-600 dark:text-slate-400">
                  Notes, announcements, MCQs, flashcards, and Q&amp;A cite real transcript segments, never outside facts.
                </p>
              </div>
              <div className="rounded-2xl bg-white dark:bg-slate-900 p-5 border border-slate-200 dark:border-slate-800 space-y-1">
                <h3 className="font-semibold text-sm">Urdu, Roman Urdu &amp; English</h3>
                <p className="text-xs text-slate-600 dark:text-slate-400">
                  Full support for English, right-to-left Urdu, and Roman Urdu / Mixed lectures and PDFs.
                </p>
              </div>
              <div className="rounded-2xl bg-white dark:bg-slate-900 p-5 border border-slate-200 dark:border-slate-800 space-y-1">
                <h3 className="font-semibold text-sm">Click-to-Play Timestamps</h3>
                <p className="text-xs text-slate-600 dark:text-slate-400">
                  Tap any timestamp or citation to jump straight to that moment in the lecture audio.
                </p>
              </div>
            </div>
          </section>

          <section className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div className="rounded-2xl bg-white dark:bg-slate-900 p-5 border border-slate-200 dark:border-slate-800 space-y-2">
              <h2 className="font-bold">Who It&apos;s For</h2>
              <p className="text-xs text-slate-600 dark:text-slate-400">
                Built for school and university students, teachers, coaching academies, training teams, and self-learners.
              </p>
            </div>
            <div className="rounded-2xl bg-white dark:bg-slate-900 p-5 border border-slate-200 dark:border-slate-800 space-y-2">
              <h2 className="font-bold">Privacy Note</h2>
              <p className="text-xs text-slate-600 dark:text-slate-400">
                Audio and notes are private to your classroom. Students only see lectures that their teacher has published.
              </p>
            </div>
          </section>

          <section className="rounded-2xl bg-white dark:bg-slate-900 p-5 border border-slate-200 dark:border-slate-800 space-y-3 text-sm">
            <h2 className="font-bold">FAQ</h2>
            <div>
              <p className="font-semibold text-xs">Does it invent information outside the lecture?</p>
              <p className="text-xs text-slate-600 dark:text-slate-400">No. Notes and study tools use only the teacher&apos;s transcript and cite segment IDs.</p>
            </div>
            <div>
              <p className="font-semibold text-xs">Can teachers edit before students see anything?</p>
              <p className="text-xs text-slate-600 dark:text-slate-400">Yes. Teachers can edit transcripts, notes, and announcements before publishing.</p>
            </div>
          </section>
        </main>
        <footer className="border-t border-slate-200 dark:border-slate-800 py-4 text-center text-xs text-slate-500 space-x-4">
          {mode === "register" && (
            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                required
                checked={acceptedLegal}
                onChange={(e) => setAcceptedLegal(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I accept the{" "}
                <button type="button" onClick={() => setLegalPage("privacy")} className="underline">Privacy Policy</button>{" "}
                and{" "}
                <button type="button" onClick={() => setLegalPage("terms")} className="underline">Terms and Conditions</button>.
              </span>
            </label>
          )}

          <button type="button" onClick={() => setLegalPage("privacy")} className="hover:underline">Privacy Policy</button>
          {mode === "register" && (
            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                required
                checked={acceptedLegal}
                onChange={(e) => setAcceptedLegal(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I accept the{" "}
                <button type="button" onClick={() => setLegalPage("privacy")} className="underline">Privacy Policy</button>{" "}
                and{" "}
                <button type="button" onClick={() => setLegalPage("terms")} className="underline">Terms and Conditions</button>.
              </span>
            </label>
          )}

          <button type="button" onClick={() => setLegalPage("terms")} className="hover:underline">Terms and Conditions</button>
        </footer>
      </div>
    );
  }

  return (
    <main className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-5">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold tracking-tight">Classmate AI</h1>
          <p className="text-sm text-slate-500">
            {mode === "login" ? "Sign in to your account" : "Create a new account"}
          </p>
        </div>

        <div className="grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-sm font-medium">
          {mode === "register" && (
            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                required
                checked={acceptedLegal}
                onChange={(e) => setAcceptedLegal(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I accept the{" "}
                <button type="button" onClick={() => setLegalPage("privacy")} className="underline">Privacy Policy</button>{" "}
                and{" "}
                <button type="button" onClick={() => setLegalPage("terms")} className="underline">Terms and Conditions</button>.
              </span>
            </label>
          )}

          <button
            type="button"
            onClick={() => setMode("login")}
            className={`rounded-md py-1.5 ${mode === "login" ? "bg-white shadow-sm" : "text-slate-600"}`}
          >
            Login
          </button>
          {mode === "register" && (
            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                required
                checked={acceptedLegal}
                onChange={(e) => setAcceptedLegal(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I accept the{" "}
                <button type="button" onClick={() => setLegalPage("privacy")} className="underline">Privacy Policy</button>{" "}
                and{" "}
                <button type="button" onClick={() => setLegalPage("terms")} className="underline">Terms and Conditions</button>.
              </span>
            </label>
          )}

          <button
            type="button"
            onClick={() => setMode("register")}
            className={`rounded-md py-1.5 ${mode === "register" ? "bg-white shadow-sm" : "text-slate-600"}`}
          >
            Register
          </button>
        </div>

        {error && (
          <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 border border-red-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "register" && (
            <>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Full name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-slate-900"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Role</label>
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value as "student" | "teacher")}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-slate-900"
                >
                  <option value="student">Student</option>
                  <option value="teacher">Teacher</option>
                </select>
              </div>
            </>
          )}

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-slate-900"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Password</label>
            <div className="relative">
              <input
                type={showPassword ? "text" : "password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 pr-14 text-sm focus:outline-none focus:ring-2 focus:ring-slate-900"
              />
              {mode === "register" && (
            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                required
                checked={acceptedLegal}
                onChange={(e) => setAcceptedLegal(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I accept the{" "}
                <button type="button" onClick={() => setLegalPage("privacy")} className="underline">Privacy Policy</button>{" "}
                and{" "}
                <button type="button" onClick={() => setLegalPage("terms")} className="underline">Terms and Conditions</button>.
              </span>
            </label>
          )}

          <button
                type="button"
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((v) => !v)}
                className="absolute right-2 top-1/2 -translate-y-1/2 text-xs text-slate-600 hover:text-slate-900 px-1.5 py-0.5"
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          {mode === "register" && (
            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                required
                checked={acceptedLegal}
                onChange={(e) => setAcceptedLegal(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I accept the{" "}
                <button type="button" onClick={() => setLegalPage("privacy")} className="underline">Privacy Policy</button>{" "}
                and{" "}
                <button type="button" onClick={() => setLegalPage("terms")} className="underline">Terms and Conditions</button>.
              </span>
            </label>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {loading ? "Please wait..." : mode === "login" ? "Sign in" : "Create account"}
          </button>
        </form>
      </div>
    </main>
  );
}
