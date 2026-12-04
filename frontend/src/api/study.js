// _____ BACKEND (Study Flow + RAG): مسار "ابدئي التعلّم" في الصفحة الرئيسية
// المسار: مادة (english | ict) -> اسم الدرس -> شرح أو تمارين -> تسجيل في التقدّم
import { USE_MOCK, request } from "./client";

// POST /study/lesson   body: { subject, query, lang }
// _____ RAG: الباك يدوّر في محتوى المادة (vector store) على الدرس اللي الطفل قاله (نص أو صوت).
// →  { found: true, lesson: { id, title } }
//    { found: false, suggestions: [{ id, title }] }      ← لو مالقاش، يقترح دروس قريبة
export async function findLesson({ subject, query, lang }) {
  if (USE_MOCK) {
    const id = query.trim().replace(/\s+/g, "_");
    return { found: true, lesson: { id, title: query.trim() } };
  }
  return request("/study/lesson", { method: "POST", body: { subject, query, lang } });
}

// POST /study/explain   body: { lessonId, subject, lang }
// _____ RAG: الشرح يتولّد من محتوى الدرس نفسه ومبسّط لأطفال عسر القراءة (جمل قصيرة).
// →  { title, sections: [{ heading, text }] }
export async function getExplanation({ lessonId, subject, lang }) {
  if (USE_MOCK) {
    const ar = lang === "ar";
    return {
      title: lessonId.replace(/_/g, " "),
      sections: [
        {
          heading: ar ? "الفكرة الأساسية" : "The big idea",
          text: ar
            ? "هذا شرح تجريبي. عند ربط الباك سيظهر هنا شرح الدرس من الـ RAG بجمل قصيرة وواضحة."
            : "This is a sample explanation. Once the backend is connected, the RAG will return the lesson explanation here in short, clear sentences.",
        },
        {
          heading: ar ? "مثال" : "Example",
          text: ar ? "مثال بسيط من حياتك اليومية يوضّح الفكرة." : "A simple example from your daily life that shows the idea.",
        },
      ],
    };
  }
  return request("/study/explain", { method: "POST", body: { lessonId, subject, lang } });
}

// POST /study/exercises   body: { lessonId, subject, lang, count?: 3 }
// _____ RAG: الأسئلة تتولّد/تتختار من محتوى الدرس.
// →  { questions: [{ id, question, options: [{ id, label }] }] }
//    ⚠️ الباك ما يبعتش الإجابة الصح. التصحيح بيتم في POST /exercises/:id/check (src/api/progress.js)
export async function getExercises({ lessonId, subject, lang, count = 3 }) {
  if (USE_MOCK) {
    const ar = lang === "ar";
    return {
      questions: [1, 2, 3].map((n) => ({
        id: `mock-${n}`,
        question: ar ? `سؤال تجريبي ${n}: اختاري الإجابة الصحيحة` : `Sample question ${n}: choose the right answer`,
        options: [
          { id: "a", label: ar ? "الإجابة الصحيحة" : "The right answer" },
          { id: "b", label: ar ? "إجابة خاطئة ١" : "Wrong answer 1" },
          { id: "c", label: ar ? "إجابة خاطئة ٢" : "Wrong answer 2" },
        ],
        correctId: "a", // وضع التجربة فقط
      })),
    };
  }
  return request("/study/exercises", { method: "POST", body: { lessonId, subject, lang, count } });
}
