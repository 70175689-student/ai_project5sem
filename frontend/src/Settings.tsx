import { FormEvent, useState } from "react";
import { User } from "./api";

const SUPPORT_EMAIL = "70175689@gmail.com";
const SITE_URL = import.meta.env.VITE_SITE_URL || window.location.origin;

interface SettingsProps {
  user: User;
  token: string;
  onBack: () => void;
  onLogout: () => void;
  onUserUpdated: (u: User) => void;
}

export function applyTheme(theme: string) {
  localStorage.setItem("theme", theme);
  const dark =
    theme === "dark" ||
    (theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
}

export default function Settings({ user, token, onBack, onLogout, onUserUpdated }: SettingsProps) {
  const [fullName, setFullName] = useState(user.full_name);
  const [theme, setTheme] = useState(localStorage.getItem("theme") || "system");
  const [recLang, setRecLang] = useState("ur-Latn");
  const [notesLang, setNotesLang] = useState("en");
  const [curPw, setCurPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const API_BASE = import.meta.env.VITE_API_URL ?? "/api";

  async function saveProfile(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    setErr("");
    const res = await fetch(`${API_BASE}/auth/me`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({
        full_name: fullName,
        theme,
        default_recording_lang: recLang,
        default_notes_lang: notesLang,
      }),
    });
    if (!res.ok) return setErr("Failed to save settings");
    const updated = await res.json();
    applyTheme(theme);
    onUserUpdated(updated);
    setMsg("Settings saved");
  }

  async function handleChangePassword(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    setErr("");
    const res = await fetch(`${API_BASE}/auth/change-password`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ current_password: curPw, new_password: newPw }),
    });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      return setErr(data.detail || "Password change failed");
    }
    setCurPw("");
    setNewPw("");
    setMsg("Password updated");
  }

  async function handleDeleteAccount() {
    const typed = window.prompt(`Type your email (${user.email}) to permanently delete your account:`);
    if (typed !== user.email) return;
    const res = await fetch(`${API_BASE}/auth/me`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) onLogout();
  }

  function handleShare() {
    const text = `Try Classmate AI for lecture notes and study tools: ${SITE_URL}`;
    if (navigator.share) {
      navigator.share({ title: "Classmate AI", text, url: SITE_URL }).catch(() => {});
    } else {
      navigator.clipboard?.writeText(SITE_URL);
      setMsg("Link copied to clipboard");
    }
  }

  return (
    <div className="max-w-2xl mx-auto p-4 space-y-6">
      <button onClick={onBack} className="text-sm text-slate-600 dark:text-slate-300 hover:underline">
        ← Back to Dashboard
      </button>
      <h2 className="text-xl font-bold">Settings</h2>
      {msg && <div className="rounded-lg bg-emerald-50 dark:bg-emerald-950 px-3 py-2 text-xs text-emerald-800 dark:text-emerald-200">{msg}</div>}
      {err && <div role="alert" className="rounded-lg bg-red-50 dark:bg-red-950 px-3 py-2 text-xs text-red-700 dark:text-red-200">{err}</div>}

      <form onSubmit={saveProfile} className="rounded-xl bg-white dark:bg-slate-900 p-4 border border-slate-200 dark:border-slate-800 space-y-4">
        <h3 className="text-sm font-semibold">Account, Appearance &amp; Languages</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
          <div>
            <label className="block text-xs text-slate-500 mb-1">Full name</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-1.5" />
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Email ({user.role})</label>
            <input disabled value={user.email} className="w-full rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800 px-3 py-1.5 opacity-75" />
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Appearance</label>
            <select
              value={theme}
              onChange={(e) => {
                setTheme(e.target.value);
                applyTheme(e.target.value);
              }}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5"
            >
              <option value="system">System</option>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Default recording language</label>
            <select value={recLang} onChange={(e) => setRecLang(e.target.value)} className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5">
              <option value="en">English</option>
              <option value="ur">Urdu</option>
              <option value="ur-Latn">Roman Urdu / Mixed</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Default notes language</label>
            <select value={notesLang} onChange={(e) => setNotesLang(e.target.value)} className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5">
              <option value="en">English</option>
              <option value="ur">Urdu</option>
              <option value="ur-Latn">Roman Urdu / Mixed</option>
            </select>
          </div>
        </div>
        <button type="submit" className="rounded-lg bg-slate-900 dark:bg-slate-100 dark:text-slate-900 px-4 py-2 text-xs font-medium text-white">
          Save Preferences
        </button>
      </form>

      <form onSubmit={handleChangePassword} className="rounded-xl bg-white dark:bg-slate-900 p-4 border border-slate-200 dark:border-slate-800 space-y-3">
        <h3 className="text-sm font-semibold">Change Password</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
          <input type="password" required placeholder="Current password" value={curPw} onChange={(e) => setCurPw(e.target.value)} className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-1.5" />
          <input type="password" required placeholder="New password" value={newPw} onChange={(e) => setNewPw(e.target.value)} className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-1.5" />
        </div>
        <button type="submit" className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-1.5 text-xs font-medium">
          Update Password
        </button>
      </form>

      <div className="rounded-xl bg-white dark:bg-slate-900 p-4 border border-slate-200 dark:border-slate-800 flex flex-wrap gap-3 text-xs">
        <button type="button" onClick={handleShare} className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 font-medium">
          Share with a friend
        </button>
        <a href={`mailto:${SUPPORT_EMAIL}`} className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 font-medium">
          Contact support
        </a>
        <a href="/privacy" className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 font-medium">
          Privacy Policy
        </a>
        <a href="/terms" className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 font-medium">
          Terms and Conditions
        </a>
        <button type="button" onClick={onLogout} className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 font-medium">
          Sign out
        </button>
        <button type="button" onClick={handleDeleteAccount} className="rounded-lg text-red-600 border border-red-200 px-3 py-1.5 font-medium ml-auto">
          Delete my account
        </button>
      </div>
    </div>
  );
}
