// _____ BACKEND (English Sessions): الغرف + الانضمام + إنشاء مجموعة خاصة + غرفة الجلسة الحية.
import { USE_MOCK, request, openSocket } from "./client";

// GET /sessions  →  [{ id, title, level, people, max, time, participants: [{ name }] }]
export async function listSessions() {
  if (USE_MOCK)
    return [
      { id: "space", title: "Space Adventure", titleAr: "مغامرة في الفضاء", level: "beginner", people: 3, max: 6, time: "4:30" },
      { id: "animals", title: "Favourite Animals", titleAr: "الحيوانات المفضلة", level: "intermediate", people: 5, max: 8, time: "5:15" },
      { id: "daily", title: "Daily Talk Challenge", titleAr: "تحدّي المحادثة اليومية", level: "beginner", people: 2, max: 5, time: "6:00" },
    ];
  return request("/sessions");
}

// POST /sessions/:id/join  →  { roomId, wsToken? }
export async function joinSession(id) {
  if (USE_MOCK) return { roomId: id };
  return request(`/sessions/${id}/join`, { method: "POST" });
}

// POST /sessions/private  body: { title?, usernames: ["sara_speaks", ...] }  →  { id, title }
// _____ الباك يبعت دعوات للأسماء دي ويفتح غرفة فيها AI tutor.
export async function createPrivateSession({ title, usernames }) {
  if (USE_MOCK) return { id: `private-${Date.now()}`, title: title || "Private group" };
  return request("/sessions/private", { method: "POST", body: { title, usernames } });
}

// POST /sessions/:id/leave
export async function leaveSession(id) {
  if (USE_MOCK) return null;
  return request(`/sessions/${id}/leave`, { method: "POST" });
}

// _____ غرفة الجلسة الحية (الأهم) — WebSocket  /ws/sessions/:id
// الباك بيدير الغرفة ومعاها AI tutor بيتكلم إنجليزي مع الأطفال.
//
// events من الباك → الفرونت:
//   { type: "participants", list: [{ id, name, username, isAI?: boolean }] }
//   { type: "joined" | "left", user: { id, name } }
//   { type: "message", from: { id, name, isAI }, text, audioUrl? }   ← رسالة طفل أو رد الـ AI (audioUrl اختياري = TTS)
//   { type: "ai_typing", value: true|false }
//
// events من الفرونت → الباك:
//   { type: "message", text }               ← رسالة مكتوبة
//   { type: "voice", audio: <base64> }      ← أو ابعتي الصوت بـ POST /sessions/:id/voice لو أسهل
export function connectSessionRoom(sessionId, onEvent) {
  return openSocket(`/sessions/${sessionId}`, { onEvent });
}

// POST /sessions/:id/voice  (multipart: audio)  →  204   (الرد بييجي عبر الـ WebSocket)
export async function sendSessionVoice(sessionId, blob) {
  if (USE_MOCK) return null;
  const form = new FormData();
  form.append("audio", blob, "speech.webm");
  return request(`/sessions/${sessionId}/voice`, { method: "POST", form });
}
