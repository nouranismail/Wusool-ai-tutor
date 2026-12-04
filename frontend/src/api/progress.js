// _____ BACKEND (Lessons + Progress): محتوى الدرس، التمارين، التقدّم، وتقرير ولي الأمر.
import { USE_MOCK, request } from "./client";

// GET /lessons/:id?lang=ar|en  →  { id, title, sentences: [...], example, exercises: [{ id, question, options: [{id,label}] }] }
// _____ الدروس دلوقتي مكتوبة جوه Learning في App.jsx؛ لما الباك يجهز اجلبيها من هنا.
export async function getLesson(id, lang) {
  if (USE_MOCK) return null; // null = استخدمي المحتوى المحلي
  return request(`/lessons/${id}?lang=${lang}`);
}

// POST /exercises/:id/check  body: { answerId }  →  { correct: boolean, feedback }
// _____ يفضّل إن التصحيح والـ feedback (ممكن من الـ AI) يبقى في الباك.
export async function checkExercise(exerciseId, answerId) {
  if (USE_MOCK) return null; // null = استخدمي التصحيح المحلي
  return request(`/exercises/${exerciseId}/check`, { method: "POST", body: { answerId } });
}

// GET /progress  →  { activities: ["ict-1", ...], lessons, exercises, hours, streak, badges }
export async function getProgress() {
  if (USE_MOCK) return null; // null = استخدمي localStorage
  return request("/progress");
}

// POST /progress/activities  body: { activityId }
// _____ الباك يسجّل النشاط، وبعد ما الطفل يخلص يبعت تقرير تقدّم لحساب ولي الأمر.
export async function completeActivityOnServer(activityId) {
  if (USE_MOCK) return null;
  return request("/progress/activities", { method: "POST", body: { activityId } });
}
