# Classmate AI — User Guide

## Teachers
1. **Register / Sign in** as a `teacher`.
2. **Create a Classroom** and share the generated 8-character **Join Code** with students.
3. **Record or Upload Audio** (`.mp3`, `.wav`, `.m4a`, `.webm`), confirm consent, and select the lecture language (`en`, `ur`, `ur-Latn`, `ur-en`).
4. **Generate & Edit Notes**: Once transcription completes, click **Generate Notes**, review/edit points or the cleaned transcript, and click **Approve & Publish**.
5. **Download PDF**: Export notebook-style PDFs (with RTL Urdu support).

## Students
1. **Register / Sign in** as a `student` and **Join** a classroom using the teacher's code.
2. **Study Published Lectures**: Read notes, announcements, and transcripts; click any timestamp (`▶ Seg #id`) to jump to that moment in the audio.
3. **AI Study Tools**: Use **Ask Lecture** (transcript-only Q&A), **Generate MCQs & Flashcards**, **Search**, and **Download PDF**.

## Running Locally (Windows)
- Double-click `start.bat` to launch backend + frontend and open `http://localhost:5173`.
- Double-click `stop.bat` to close both.
- Create a Desktop shortcut (PowerShell):
  ```powershell
  $s=(New-Object -COM WScript.Shell).CreateShortcut("$env:USERPROFILE\Desktop\Classmate AI.lnk"); $s.TargetPath="d:\Projects\classmate-ai\start.bat"; $s.Save()
  ```
