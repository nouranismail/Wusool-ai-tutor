import { request } from "./client";
export const sendChatMessage = (body) => request("/chat/messages", { method: "POST", body });
export const getChatHistory = ({ lessonId, subject }) =>
  request(`/chat/history?${new URLSearchParams({ lessonId, subject, includeThread: true })}`);
