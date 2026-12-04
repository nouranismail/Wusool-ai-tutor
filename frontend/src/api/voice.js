// _____ BACKEND (Voice): الميكروفون (فويس فيتشر) + قراءة الرد بصوت.
import { USE_MOCK, request } from "./client";

// POST /voice/stt  (multipart: audio, lang)  →  { text }
// _____ البديل: الباك ممكن يستقبل الصوت ويعمل STT + شات AI في طلب واحد (/voice/chat).
export async function transcribeAudio(blob, lang) {
  if (USE_MOCK) return { text: "" };
  const form = new FormData();
  form.append("audio", blob, "speech.webm");
  form.append("lang", lang);
  return request("/voice/stt", { method: "POST", form });
}

// POST /voice/chat  (multipart: audio, lang, lessonId?, conversationId?)
// →  { transcript, reply, audioUrl }   // audioUrl = رد الـ AI كصوت (TTS) جاهز للتشغيل
export async function voiceChat(blob, { lang, lessonId, conversationId }) {
  if (USE_MOCK) return null; // في وضع التجربة بنستخدم Web Speech API في الفرونت
  const form = new FormData();
  form.append("audio", blob, "speech.webm");
  form.append("lang", lang);
  if (lessonId) form.append("lessonId", lessonId);
  if (conversationId) form.append("conversationId", conversationId);
  return request("/voice/chat", { method: "POST", form });
}

// POST /voice/tts  body: { text, lang }  →  audio blob
// _____ لو الباك عنده TTS بصوت أحسن من صوت المتصفح (خصوصاً العربي) فعّلي ده بدل speechSynthesis.
export async function synthesizeSpeech(text, lang) {
  if (USE_MOCK) return null;
  const res = await request("/voice/tts", { method: "POST", body: { text, lang }, raw: true });
  return res.blob();
}

export function playAudioUrl(url) {
  const audio = new Audio(url);
  audio.play();
  return audio;
}
