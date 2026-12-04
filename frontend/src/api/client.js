// ___ BACKEND — الملف ده هو نقطة الربط الأساسية. كل ملفات src/api/* بتعدّي عليه.
// 1) غيّري VITE_API_URL / VITE_WS_URL في ملف .env
// 2) لما الباك يجهز خلّي VITE_USE_MOCK=false

export const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api";
export const WS_BASE = import.meta.env.VITE_WS_URL || "ws://localhost:8000/ws";
export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== "false";

// ___BACKEND (Auth): التوكن بيتخزن بعد تسجيل الدخول (JWT مثلاً). عدّلي المكان/الطريقة لو الباك بيستخدم cookies.
export const getToken = () => localStorage.getItem("wusool-token");
export const setToken = (t) => localStorage.setItem("wusool-token", t);
export const clearToken = () => localStorage.removeItem("wusool-token");

export async function request(path, { method = "GET", body, form, signal, raw } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body) headers["Content-Type"] = "application/json";
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: form || (body ? JSON.stringify(body) : undefined),
    signal,
  });
  if (!res.ok) {
    // التوكن منتهي أو غير صالح -> الفرونت يرجّع المستخدم لشاشة الدخول
    if (res.status === 401 && token) {
      clearToken();
      window.dispatchEvent(new Event("wusool:unauthorized"));
    }
    const err = new Error(`API ${res.status}`);
    err.status = res.status;
    err.data = await res.json().catch(() => null);
    throw err;
  }
  if (raw) return res; // للصوت (blob)
  return res.status === 204 ? null : res.json();
}

// ___BACKEND (Realtime): WebSocket عام. بنستخدمه للـ presence وغرفة الجلسة.
export function openSocket(path, handlers = {}) {
  if (USE_MOCK) return { send() {}, close() {} };
  const ws = new WebSocket(`${WS_BASE}${path}?token=${getToken() || ""}`);
  ws.onopen = () => handlers.onOpen?.();
  ws.onclose = () => handlers.onClose?.();
  ws.onerror = (e) => handlers.onError?.(e);
  ws.onmessage = (e) => {
    try {
      handlers.onEvent?.(JSON.parse(e.data));
    } catch {
      /* تجاهل رسائل مش JSON */
    }
  };
  return { send: (obj) => ws.readyState === 1 && ws.send(JSON.stringify(obj)), close: () => ws.close() };
}
