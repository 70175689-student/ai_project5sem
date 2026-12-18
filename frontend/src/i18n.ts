export const LABELS: Record<string, Record<string, string>> = {
  en: {
    notes: "Notes",
    important_announcements: "Important Announcements",
    mcqs: "MCQs",
    flashcards: "Flashcards",
    revision_questions: "Revision Questions",
    download_pdf: "Download PDF",
    generate_notes: "Generate Notes",
    save_edits: "Save Edits",
    approve_publish: "Approve & Publish",
  },
  ur: {
    notes: "نوٹس",
    important_announcements: "اہم اعلانات",
    mcqs: "کثیر الانتخابی سوالات",
    flashcards: "فلیش کارڈز",
    revision_questions: "دہرائی کے سوالات",
    download_pdf: "پی ڈی ایف ڈاؤن لوڈ کریں",
    generate_notes: "نوٹس بنائیں",
    save_edits: "تبدیلیاں محفوظ کریں",
    approve_publish: "منظور اور شائع کریں",
  },
  "ur-Latn": {
    notes: "Notes",
    important_announcements: "Ahem Elanaat",
    mcqs: "MCQs",
    flashcards: "Flashcards",
    revision_questions: "Dohrai ke Sawalaat",
    download_pdf: "PDF Download Karein",
    generate_notes: "Notes Banayein",
    save_edits: "Tabdeeliyaan Mehfooz Karein",
    approve_publish: "Manzoor aur Shaya Karein",
  },
};

export function getLabels(lang: string): Record<string, string> {
  if (lang === "ur-en") return LABELS["ur-Latn"];
  return LABELS[lang] ?? LABELS.en;
}
