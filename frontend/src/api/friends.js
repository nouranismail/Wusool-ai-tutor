// _____ BACKEND (Friends + Presence): قائمة الأصدقاء، الطلبات، مين أونلاين، والدعوة.
import { USE_MOCK, request, openSocket } from "./client";

// GET /friends  →  [{ id, name, username, online: boolean }]
export async function getFriends() {
  if (USE_MOCK)
    return [
      { id: 2, name: "سارة", username: "sara_speaks", online: true },
      { id: 3, name: "عمر", username: "omar_ict", online: false },
      { id: 4, name: "مريم", username: "maryam_star", online: true },
    ];
  return request("/friends");
}

// GET /friends/requests  →  [{ id, userId, name, username }]   (الطلبات الواردة اللي مستنية الموافقة)
export async function getFriendRequests() {
  if (USE_MOCK) return [{ id: 9, name: "Nour Khaled", username: "nour_reader", from: "Favourite Animals" }];
  return request("/friends/requests");
}

// POST /friends/requests/:id/accept   body: { parentPassword }   ← القبول لازم موافقة ولي الأمر
// POST /friends/requests/:id/decline                              ← الرفض من غير كلمة مرور
export async function respondToRequest(id, accept, parentPassword) {
  if (USE_MOCK) return { ok: true };
  return request(`/friends/requests/${id}/${accept ? "accept" : "decline"}`, {
    method: "POST",
    body: accept ? { parentPassword } : undefined,
  });
}

// POST /friends/requests  body: { username }   (إضافة صديق جديد باسم المستخدم)
export async function sendFriendRequest(username) {
  if (USE_MOCK) return { ok: true };
  return request("/friends/requests", { method: "POST", body: { username } });
}

// POST /sessions/:sessionId/invitations  body: { friendId }
// _____ الباك يتأكد: الصديق أونلاين + ولي الأمر سامح + الجلسة فيها مكان، وبعدين يبعتله إشعار realtime.
export async function inviteFriendToSession(sessionId, friendId) {
  if (USE_MOCK) return { ok: true };
  return request(`/sessions/${sessionId}/invitations`, { method: "POST", body: { friendId } });
}

// _____ Presence (مين أونلاين دلوقتي) — WebSocket  /ws/presence
// events من الباك:
//   { type: "presence", userId, online: true|false }
//   { type: "invitation", sessionId, sessionTitle, from: { name, username } }   ← دعوة وصلتلي
//   { type: "friend_request", from: { name, username } }
export function subscribePresence(onEvent) {
  return openSocket("/presence", { onEvent });
}
