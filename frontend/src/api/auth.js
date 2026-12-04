// ___BACKEND (Auth + Profile): إنشاء حساب ولي الأمر، تسجيل الدخول/الخروج، ملفات الأطفال.
import { USE_MOCK, request, setToken, getToken, clearToken } from "./client";

/* ───────────── Endpoints المطلوبة من الباك ─────────────
POST /auth/register   body: { parentName, email, password, childName, username, grade, accessibility }
                      →  { token, user }
POST /auth/login      body: { identifier, password }   (identifier = الإيميل أو اسم المستخدم)
                      →  { token, user }
POST /auth/logout     →  204
GET  /me              →  user
GET  /users/check-username?u=xxx  →  { available: boolean }
POST /children        body: { name, username, grade, accessibility, parentPassword }  →  child   (الصف 4 أو 5 فقط)
PATCH /me/settings    body: { dyslexiaFont, highContrast, readAloud, lang }

شكل الـ user:
{ id, name, username, grade, accessibility: "dyslexia" | "blind" | "both",
  parent: { name, email }, children: [...] }
─────────────────────────────────────────────────────── */

export const hasSession = () => !!getToken();

export async function signUp(form) {
  if (USE_MOCK) return mock.signUp(form);
  const data = await request("/auth/register", { method: "POST", body: form });
  setToken(data.token);
  return data;
}

export async function login({ identifier, password }) {
  if (USE_MOCK) return mock.login({ identifier, password });
  const data = await request("/auth/login", { method: "POST", body: { identifier, password } });
  setToken(data.token);
  return data;
}

export async function logout() {
  try {
    if (!USE_MOCK && getToken()) await request("/auth/logout", { method: "POST" });
  } catch {
    /* حتى لو فشل الطلب، بنمسح الجلسة من الجهاز */
  }
  clearToken();
  if (USE_MOCK) localStorage.removeItem(MOCK_SESSION);
}

export async function getMe() {
  if (USE_MOCK) return mock.me();
  return request("/me");
}

export async function checkUsername(username) {
  if (USE_MOCK) return mock.checkUsername(username);
  return request(`/users/check-username?u=${encodeURIComponent(username)}`);
}

export async function createChild(child) {
  if (USE_MOCK) return { id: Date.now(), ...child };
  return request("/children", { method: "POST", body: child });
}

// ___BACKEND: يحفظ إعدادات سهولة الوصول عشان تفضل بعد تسجيل الدخول من جهاز تاني.
export async function saveSettings(settings) {
  if (USE_MOCK) return settings;
  return request("/me/settings", { method: "PATCH", body: settings });
}

/* ───────────── وضع التجربة (VITE_USE_MOCK=true) ─────────────
   الحسابات بتتخزن في المتصفح بس عشان تجربي الشاشات من غير باك.
   كلمة السر بتتخزن كـ SHA-256 مش نص صريح، لكن ده مش بديل عن الباك الحقيقي. */
const MOCK_USERS = "wusool-mock-users";
const MOCK_SESSION = "wusool-mock-session";
const RESERVED = ["admin", "wusool", "support"];

const readUsers = () => {
  try {
    return JSON.parse(localStorage.getItem(MOCK_USERS) || "[]");
  } catch {
    return [];
  }
};
const hash = async (text) => {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, "0")).join("");
};
const publicUser = ({ passwordHash, ...user }) => user;
const fail = (status, code) => Object.assign(new Error(code), { status, data: { code } });

const mock = {
  async signUp(f) {
    const users = readUsers();
    const email = f.email.trim().toLowerCase();
    const username = f.username.replace("@", "").trim().toLowerCase();
    if (users.some((u) => u.parent.email === email)) throw fail(409, "email_taken");
    if (RESERVED.includes(username) || users.some((u) => u.username.toLowerCase() === username))
      throw fail(409, "username_taken");
    const user = {
      id: Date.now(),
      name: f.childName.trim(),
      username,
      grade: f.grade,
      accessibility: f.accessibility,
      parent: { name: f.parentName.trim(), email },
      children: [],
      passwordHash: await hash(f.password),
    };
    localStorage.setItem(MOCK_USERS, JSON.stringify([...users, user]));
    localStorage.setItem(MOCK_SESSION, String(user.id));
    setToken("mock");
    return { token: "mock", user: publicUser(user) };
  },
  async login({ identifier, password }) {
    const id = identifier.replace("@", "").trim().toLowerCase();
    const raw = identifier.trim().toLowerCase();
    const user = readUsers().find((u) => u.parent.email === raw || u.username.toLowerCase() === id);
    if (!user || user.passwordHash !== (await hash(password))) throw fail(401, "invalid_credentials");
    localStorage.setItem(MOCK_SESSION, String(user.id));
    setToken("mock");
    return { token: "mock", user: publicUser(user) };
  },
  async me() {
    const id = localStorage.getItem(MOCK_SESSION);
    const user = readUsers().find((u) => String(u.id) === id);
    if (!user) {
      clearToken();
      throw fail(401, "no_session");
    }
    return publicUser(user);
  },
  async checkUsername(username) {
    const u = username.replace("@", "").trim().toLowerCase();
    return { available: !RESERVED.includes(u) && !readUsers().some((x) => x.username.toLowerCase() === u) };
  },
};
