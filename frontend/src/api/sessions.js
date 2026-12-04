import { request, openSocket } from "./client";
export const listSessions = () => request("/sessions");
export const joinSession = (id) => request(`/sessions/${id}/join`, { method: "POST" });
export const createPrivateSession = (username, title) =>
  request("/sessions/private", { method: "POST", body: { usernames: [username], title } });
export const leaveSession = (id) => request(`/sessions/${id}/leave`, { method: "POST" });
export const connectSessionRoom = (id, handlers) => openSocket(`/sessions/${id}`, handlers);
export const sendSessionVoice = (id, audio) => {
  const form = new FormData();
  form.append("audio", audio, "speech.webm");
  return request(`/sessions/${id}/voice`, { method: "POST", form });
};
