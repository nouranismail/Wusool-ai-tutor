// ___BACKEND (AI Chat + RAG): شات المساعد داخل صفحة التعلّم (وصول).
import { USE_MOCK, request } from "./client";

// POST /chat/messages
// body: { message, lessonId, lang: "ar"|"en", conversationId? }
// ___ RAG: الباك هو اللي يعمل retrieval من محتوى الدرس / الملفات المرفوعة (vector DB)
//        ويبعت السياق للـ LLM. الفرونت يبعت lessonId بس.
// →  { reply, conversationId, sources?: [{ title, snippet }] }
export async function sendChatMessage({ message, lessonId, lang, conversationId }) {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 500));
    return {
      reply:
        lang === "ar"
          ? "سؤال جميل! تخيّلي الإنترنت مثل شبكة طرق، والمعلومات سيارات صغيرة تصل إلى المكان الصحيح."
          : "Great question! Imagine the internet as roads, with information traveling like tiny cars to the right place.",
      conversationId: conversationId || "mock",
    };
  }
  return request("/chat/messages", { method: "POST", body: { message, lessonId, lang, conversationId } });
}

// GET /chat/history?lessonId=..  →  [{ from: "user"|"ai", text }]
export async function getChatHistory(lessonId) {
  if (USE_MOCK) return [];
  return request(`/chat/history?lessonId=${lessonId}`);
}

// POST /rag/documents  (multipart: file, lessonId?)  →  { id, status }
// ____RAG: رفع ملف (PDF/Word) يتقسّم ويتخزن في الـ vector store ويتاخد في الاعتبار في الشات.
export async function uploadKnowledgeFile(file, lessonId) {
  if (USE_MOCK) return { id: "mock", status: "indexed" };
  const form = new FormData();
  form.append("file", file);
  if (lessonId) form.append("lessonId", lessonId);
  return request("/rag/documents", { method: "POST", form });
}
