import { useEffect, useRef, useState } from "react";
// _____ BACKEND: كل الاتصال بالباك بيعدّي من ملفات src/api/* (شوفي BACKEND_INTEGRATION.md)
import { USE_MOCK } from "./api/client";
import { getMe, hasSession, logout, checkUsername, createChild, saveSettings } from "./api/auth";
import AuthScreen from "./AuthScreen";
import { sendChatMessage } from "./api/chat";
import { voiceChat, playAudioUrl, transcribeAudio } from "./api/voice";
import { findLesson, getExplanation, getExercises } from "./api/study";
import { getFriends, getFriendRequests, respondToRequest, inviteFriendToSession, subscribePresence } from "./api/friends";
import {
  listSessions,
  joinSession,
  createPrivateSession,
  leaveSession,
  connectSessionRoom,
  sendSessionVoice,
} from "./api/sessions";
import { checkExercise, getProgress, completeActivityOnServer } from "./api/progress";
import { useVoiceRecorder } from "./hooks/useVoiceRecorder";
const copy = {
  ar: {
    home: "الرئيسية",
    learning: "تعلّمي",
    progress: "تقدّمي",
    sessions: "جلسات الإنجليزية",
    friends: "أصدقائي",
    settings: "الإعدادات",
    welcome: "مرحباً يا ليان!",
    subtitle: "مستعدة لرحلة تعلّم جديدة اليوم؟",
    continue: "تابعي من حيث توقفتِ",
    ict: "أساسيات تكنولوجيا المعلومات",
    lesson: "الدرس ٣: كيف يعمل الإنترنت؟",
    completed: "مكتمل",
    continueLesson: "متابعة الدرس",
    today: "هدف اليوم",
    minutes: "دقيقة تعلّم",
    quick: "ماذا تحبين أن تفعلي؟",
    startLesson: "ابدئي درساً",
    practice: "تدرّبي مع وصول",
    joinSession: "انضمي لجلسة إنجليزية",
    weekly: "تقدّمك هذا الأسبوع",
    great: "عمل رائع!",
    activities: "أنشطة مكتملة",
    streak: "أيام متتالية",
    badges: "شارات جديدة",
    assistant: "وصول معك دائماً",
    ask: "اسأليني أي شيء أو قولي «هيا بنا»",
    listen: "اضغطي للتحدث",
    listening: "أنا أستمع إليكِ...",
    processing: "لحظة، أفكر...",
    hello: "مرحباً بكِ في وصول! أنا سعيدة إننا هنتعلم مع بعض النهارده.",
    navLabel: "التنقل الرئيسي",
    language: "English",
    profile: "ملف ليان",
  },
  en: {
    home: "Home",
    learning: "My Learning",
    progress: "My Progress",
    sessions: "English Sessions",
    friends: "Friends",
    settings: "Settings",
    welcome: "Welcome back, Layan!",
    subtitle: "Ready for a new learning adventure today?",
    continue: "Continue where you left off",
    ict: "ICT Basics",
    lesson: "Lesson 3: How does the internet work?",
    completed: "complete",
    continueLesson: "Continue lesson",
    today: "Today's goal",
    minutes: "learning minutes",
    quick: "What would you like to do?",
    startLesson: "Start a lesson",
    practice: "Practice with Wusool",
    joinSession: "Join an English session",
    weekly: "Your progress this week",
    great: "Great work!",
    activities: "activities complete",
    streak: "day streak",
    badges: "new badges",
    assistant: "Wusool is always with you",
    ask: "Ask me anything or say “Let’s go”",
    listen: "Tap to speak",
    listening: "I'm listening...",
    processing: "One moment, thinking...",
    hello: "Welcome to Wusool! I'm happy we're learning together today.",
    navLabel: "Main navigation",
    language: "العربية",
    profile: "Layan's profile",
  },
};
const icons = {
  home: (
    <>
      <path d="M3 10.8 12 3l9 7.8" />
      <path d="M5 9.5V21h14V9.5M9 21v-7h6v7" />
    </>
  ),
  book: (
    <>
      <path d="M4 5.5A3.5 3.5 0 0 1 7.5 2H11v17H7.5A3.5 3.5 0 0 0 4 22V5.5Z" />
      <path d="M20 5.5A3.5 3.5 0 0 0 16.5 2H13v17h3.5a3.5 3.5 0 0 1 3.5 3V5.5Z" />
    </>
  ),
  chart: (
    <>
      <path d="M4 20V10M10 20V4M16 20v-7M22 20H2" />
    </>
  ),
  users: (
    <>
      <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z" />
      <path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" />
    </>
  ),
  friend: (
    <>
      <circle cx="9" cy="8" r="4" />
      <path d="M2 21a7 7 0 0 1 14 0M19 8v6M16 11h6" />
    </>
  ),
  settings: (
    <>
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.83 2.83-.06-.06a1.7 1.7 0 0 0-1.88-.34 1.7 1.7 0 0 0-1.03 1.56V21h-4v-.08A1.7 1.7 0 0 0 9 19.37a1.7 1.7 0 0 0-1.88.34l-.06.06-2.83-2.83.06-.06A1.7 1.7 0 0 0 4.63 15a1.7 1.7 0 0 0-1.55-1H3v-4h.08A1.7 1.7 0 0 0 4.63 9a1.7 1.7 0 0 0-.34-1.88l-.06-.06 2.83-2.83.06.06A1.7 1.7 0 0 0 9 4.63h.03A1.7 1.7 0 0 0 10 3.08V3h4v.08A1.7 1.7 0 0 0 15 4.63a1.7 1.7 0 0 0 1.88-.34l.06-.06 2.83 2.83-.06.06A1.7 1.7 0 0 0 19.37 9v.03A1.7 1.7 0 0 0 20.92 10H21v4h-.08A1.7 1.7 0 0 0 19.4 15Z" />
    </>
  ),
  bell: (
    <>
      <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" />
    </>
  ),
  mic: (
    <>
      <rect x="8" y="2" width="8" height="13" rx="4" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v4M8 22h8" />
    </>
  ),
  play: <path d="m8 5 11 7-11 7V5Z" />,
  check: <path d="m5 12 4 4L19 6" />,
  arrow: <path d="m15 18-6-6 6-6" />,
  star: <path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8-6.2-3.2L5.8 21 7 14.2l-5-4.9 6.9-1L12 2Z" />,
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </>
  ),
  shield: (
    <>
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
      <path d="m9 12 2 2 4-4" />
    </>
  ),
  volume: (
    <>
      <path d="M11 5 6 9H2v6h4l5 4V5ZM15 9a5 5 0 0 1 0 6M18 6a9 9 0 0 1 0 12" />
    </>
  ),
  stop: <rect x="5" y="5" width="14" height="14" rx="2" />,
  send: (
    <>
      <path d="m22 2-7 20-4-9-9-4 20-7Z" />
      <path d="M22 2 11 13" />
    </>
  ),
  spark: (
    <>
      <path d="m12 3 1.5 4.5L18 9l-4.5 1.5L12 15l-1.5-4.5L6 9l4.5-1.5L12 3ZM5 16l.8 2.2L8 19l-2.2.8L5 22l-.8-2.2L2 19l2.2-.8L5 16Z" />
    </>
  ),
  eye: (
    <>
      <path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z" />
      <circle cx="12" cy="12" r="3" />
    </>
  ),
  plus: <path d="M12 5v14M5 12h14" />,
  lock: (
    <>
      <rect x="4" y="10" width="16" height="11" rx="2" />
      <path d="M8 10V7a4 4 0 0 1 8 0v3" />
    </>
  ),
  user: (
    <>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21a8 8 0 0 1 16 0" />
    </>
  ),
  globe: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18" />
    </>
  ),
  headphones: (
    <>
      <path d="M4 14v-2a8 8 0 0 1 16 0v2" />
      <path d="M4 14h3v7H5a2 2 0 0 1-2-2v-3a2 2 0 0 1 1-2ZM20 14h-3v7h2a2 2 0 0 0 2-2v-3a2 2 0 0 0-1-2Z" />
    </>
  ),
};
function Icon({ name, size = 22 }) {
  return (
    <svg
      className={`icon-${name}`}
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {icons[name]}
    </svg>
  );
}
function ProgressRing({ value, size = 112 }) {
  const r = 43,
    c = 2 * Math.PI * r;
  return (
    <div className="progress-ring" style={{ width: size, height: size }}>
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle className="ring-bg" cx="50" cy="50" r={r} />
        <circle
          className="ring-value"
          cx="50"
          cy="50"
          r={r}
          strokeDasharray={c}
          strokeDashoffset={c * (1 - value / 100)}
        />
      </svg>
      <strong>{value}%</strong>
    </div>
  );
}
const navItems = [
  { id: "home", icon: "home" },
  { id: "learning", icon: "book" },
  { id: "progress", icon: "chart" },
  { id: "sessions", icon: "users" },
  { id: "friends", icon: "friend" },
  { id: "settings", icon: "settings" },
];
function MainApp({ me, onSignOut }) {
  const childName = me?.name || "";
  const firstName = childName.trim().split(" ")[0];
  const [page, setPage] = useState("home");
  const [lang, setLang] = useState(() => localStorage.getItem("wusool-lang") || "ar");
  const [contrast, setContrast] = useState(false);
  // احتياج الوصول اللي ولي الأمر اختاره وقت التسجيل يفعّل خط عسر القراءة تلقائياً
  const [dyslexia, setDyslexia] = useState(me?.accessibility === "dyslexia" || me?.accessibility === "both");
  const [listening, setListening] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [announcement, setAnnouncement] = useState("");
  const [profileOpen, setProfileOpen] = useState(false);
  const [room, setRoom] = useState(null); // الجلسة المفتوحة حالياً { id, title }
  const [presence, setPresence] = useState({}); // { [userId]: true|false } أونلاين/أوفلاين لحظياً
  const [invite, setInvite] = useState(null); // دعوة وصلتلي من صديق
  const recorder = useVoiceRecorder();
  const [activities, setActivities] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(`wusool-progress-${me?.id}`) || '["ict-1","vocab"]');
    } catch {
      return ["ict-1", "vocab"];
    }
  });
  const isAr = lang === "ar";
  const t = {
    ...copy[lang],
    welcome: isAr ? `مرحباً يا ${firstName}!` : `Welcome back, ${firstName}!`,
    profile: isAr ? `ملف ${firstName}` : `${firstName}'s profile`,
  };
  const initial = (childName.trim()[0] || "?").toUpperCase();
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = isAr ? "rtl" : "ltr";
    localStorage.setItem("wusool-lang", lang);
  }, [lang, isAr]);
  useEffect(() => {
    localStorage.setItem(`wusool-progress-${me?.id}`, JSON.stringify(activities));
  }, [activities, me?.id]);
  // _____ BACKEND (Progress): تحميل الأنشطة المكتملة من السيرفر بدل localStorage
  useEffect(() => {
    getProgress()
      .then((p) => p?.activities && setActivities(p.activities))
      .catch(() => {});
  }, []);
  // _____ BACKEND (Realtime): اتصال presence واحد طول الجلسة -> مين أونلاين + الدعوات الواردة
  useEffect(() => {
    const sock = subscribePresence((ev) => {
      if (ev.type === "presence") setPresence((p) => ({ ...p, [ev.userId]: ev.online }));
      if (ev.type === "invitation") setInvite(ev); // { sessionId, sessionTitle, from }
    });
    return () => sock.close();
  }, []);
  // _____ BACKEND (Settings): حفظ لغة/إعدادات سهولة الوصول على حساب الطفل
  useEffect(() => {
    saveSettings({ lang, highContrast: contrast, dyslexiaFont: dyslexia }).catch(() => {});
  }, [lang, contrast, dyslexia]);
  const speak = (text) => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const speech = new SpeechSynthesisUtterance(text);
    speech.lang = isAr ? "ar-EG" : "en-US";
    speech.rate = 0.88;
    setAnnouncement(text);
    window.speechSynthesis.speak(speech);
  };
  // _____ BACKEND (Voice): المايك العام (الدوك اللي تحت)
  // الوضع الحقيقي: بنسجّل صوت -> POST /voice/chat -> { transcript, reply, audioUrl } ونشغّل audioUrl.
  // وضع التجربة (VITE_USE_MOCK=true): بنستخدم Web Speech API الموجود في المتصفح.
  const toggleMic = async () => {
    if (!USE_MOCK) {
      try {
        if (!recorder.recording) {
          setTranscript("");
          setAnnouncement(t.listening);
          await recorder.start();
          setListening(true);
          return;
        }
        setListening(false);
        setProcessing(true);
        const blob = await recorder.stop();
        const res = await voiceChat(blob, { lang });
        setTranscript(res.transcript);
        if (res.audioUrl) playAudioUrl(res.audioUrl);
        else speak(res.reply);
      } catch {
        setAnnouncement(
          isAr
            ? "تعذر تشغيل الميكروفون. يمكنك الكتابة بدلاً منه."
            : "The microphone is unavailable. You can type instead.",
        );
      } finally {
        setProcessing(false);
      }
      return;
    }
    // ---- وضع التجربة (Web Speech API) ----
    if (listening) {
      setListening(false);
      return;
    }
    setListening(true);
    setTranscript("");
    setAnnouncement(t.listening);
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      const recognition = new SpeechRecognition();
      recognition.lang = isAr ? "ar-EG" : "en-US";
      recognition.interimResults = true;
      recognition.onresult = (e) => {
        setTranscript(Array.from(e.results).map((r) => r[0].transcript).join(" "));
      };
      recognition.onend = () => {
        setListening(false);
        setProcessing(true);
        setTimeout(() => {
          setProcessing(false);
          speak(
            isAr
              ? `رائع يا ${firstName}! سمعتك. هل تحبين أن نبدأ بشرح الدرس أم نحل تمارين؟`
              : `Great, ${firstName}! I heard you. Would you like an explanation or some exercises?`,
          );
        }, 850);
      };
      recognition.onerror = () => {
        setListening(false);
        setAnnouncement(
          isAr
            ? "تعذر تشغيل الميكروفون. يمكنك الكتابة بدلاً منه."
            : "The microphone is unavailable. You can type instead.",
        );
      };
      recognition.start();
    } else {
      setTimeout(() => {
        setTranscript(isAr ? "هيا بنا" : "Let's go");
        setListening(false);
        speak(t.hello);
      }, 1200);
    }
  };
  const toggleLanguage = () => setLang(isAr ? "en" : "ar");
  // _____ BACKEND (Progress): تسجيل نشاط مكتمل -> POST /progress/activities (والباك يبعت التقرير لولي الأمر)
  const completeActivity = (id) => {
    setActivities((prev) => (prev.includes(id) ? prev : [...prev, id]));
    completeActivityOnServer(id).catch(() => {});
  };
  return (
    <div className={`app-shell ${contrast ? "high-contrast" : ""} ${dyslexia ? "dyslexia" : ""}`}>
      <a href="#main-content" className="skip-link">
        {isAr ? "انتقل إلى المحتوى" : "Skip to content"}
      </a>
      <aside className="sidebar" aria-label={t.navLabel}>
        <button
          className="brand"
          onClick={() => setPage("home")}
          aria-label={isAr ? "وصول، الرئيسية" : "Wusool, home"}
        >
          <span className="brand-mark">
            <span></span>
            <span></span>
            <span></span>
          </span>
          <span className="brand-copy">
            <b>وصول</b>
            <small>WUSOOL</small>
          </span>
        </button>
        <nav>
          {navItems.map((item) => (
            <button
              key={item.id}
              className={page === item.id ? "active" : ""}
              onClick={() => setPage(item.id)}
              aria-current={page === item.id ? "page" : undefined}
            >
              <Icon name={item.icon} />
              <span>{t[item.id]}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button className="profile-mini" onClick={() => setProfileOpen(true)}>
            <span className="avatar" aria-hidden="true">
              {initial}
            </span>
            <span>
              <b>{childName}</b>
              <small>@{me?.username}</small>
            </span>
            <Icon name="arrow" size={17} />
          </button>
          <button className="secondary-btn sidebar-signout" onClick={onSignOut}>
            {isAr ? "تسجيل الخروج" : "Sign out"}
          </button>
        </div>
      </aside>

      <div className="main-wrap">
        <header className="topbar">
          <button className="mobile-brand" onClick={() => setPage("home")} aria-label="Wusool">
            <span className="brand-mark">
              <span></span>
              <span></span>
              <span></span>
            </span>
            <b>وصول</b>
          </button>
          <div className="top-actions">
            <button className="utility-btn" onClick={toggleLanguage}>
              <Icon name="globe" size={19} />
              <span>{t.language}</span>
            </button>
            <button
              className="icon-btn"
              onClick={() => setContrast(!contrast)}
              aria-pressed={contrast}
              aria-label={isAr ? "تبديل التباين العالي" : "Toggle high contrast"}
            >
              <Icon name="eye" size={20} />
            </button>
            <button
              className="icon-btn notification"
              onClick={() =>
                setAnnouncement(isAr ? "ليس لديك إشعارات جديدة" : "You have no new notifications")
              }
              aria-label={isAr ? "الإشعارات" : "Notifications"}
            >
              <Icon name="bell" size={20} />
              <i />
            </button>
            <button className="header-profile" onClick={() => setProfileOpen(true)}>
              <span className="avatar">{initial}</span>
              <span>{firstName}</span>
            </button>
          </div>
        </header>

        <main id="main-content" tabIndex={-1}>
          {page === "home" && (
            <Home
              t={t}
              isAr={isAr}
              setPage={setPage}
              activities={activities}
              lang={lang}
              speak={speak}
              complete={completeActivity}
            />
          )}
          {page === "learning" && (
            <Learning isAr={isAr} speak={speak} complete={completeActivity} lang={lang} name={firstName} grade={me?.grade} />
          )}
          {page === "progress" && <ProgressPage isAr={isAr} activities={activities} />}
          {page === "sessions" && (
            <Sessions isAr={isAr} announce={setAnnouncement} room={room} setRoom={setRoom} presence={presence} name={firstName} />
          )}
          {page === "friends" && (
            <Friends
              isAr={isAr}
              announce={setAnnouncement}
              presence={presence}
              openRoom={(r) => {
                setRoom(r);
                setPage("sessions");
              }}
            />
          )}
          {page === "settings" && (
            <Settings
              isAr={isAr}
              dyslexia={dyslexia}
              setDyslexia={setDyslexia}
              contrast={contrast}
              setContrast={setContrast}
              speak={speak}
              name={firstName}
              grade={me?.grade}
            />
          )}
        </main>
      </div>

      {page !== "learning" && (
        <div className="assistant-dock">
          <div className="assistant-bubble">
            <span className="assistant-orb">
              <Icon name="spark" size={21} />
            </span>
            <span>
              <b>{t.assistant}</b>
              <small>{processing ? t.processing : transcript || t.ask}</small>
            </span>
          </div>
          <button
            className={`mic-button ${listening ? "listening" : ""}`}
            onClick={toggleMic}
            aria-label={listening ? (isAr ? "إيقاف الاستماع" : "Stop listening") : t.listen}
            aria-pressed={listening}
          >
            <Icon name={listening ? "stop" : "mic"} size={26} />
            <span className="pulse" />
          </button>
        </div>
      )}

      <div className="sr-only" aria-live="polite">
        {announcement}
      </div>
      {invite && (
        <div className="invite-toast" role="alert">
          <Icon name="users" />
          <span>
            <b>{isAr ? `${invite.from?.name} يدعوكِ لجلسة` : `${invite.from?.name} invited you`}</b>
            <small>{invite.sessionTitle}</small>
          </span>
          <button
            className="primary-btn"
            onClick={async () => {
              // _____ BACKEND: قبول الدعوة = الانضمام للجلسة
              await joinSession(invite.sessionId).catch(() => {});
              setRoom({ id: invite.sessionId, title: invite.sessionTitle });
              setPage("sessions");
              setInvite(null);
            }}
          >
            {isAr ? "انضمي" : "Join"}
          </button>
          <button className="icon-btn" onClick={() => setInvite(null)} aria-label={isAr ? "تجاهل" : "Dismiss"}>
            ×
          </button>
        </div>
      )}
      <MobileNav page={page} setPage={setPage} t={t} />
      {profileOpen && (
        <ProfileModal
          isAr={isAr}
          me={me}
          close={() => setProfileOpen(false)}
          announce={setAnnouncement}
          onSignOut={onSignOut}
        />
      )}
    </div>
  );
}
function Home({ t, isAr, setPage, activities, lang, speak, complete }) {
  const progress = Math.min(88, 38 + activities.length * 9);
  return (
    <div className="page home-page">
      <section className="welcome-row">
        <div>
          <span className="eyebrow">{isAr ? "الأربعاء، ٢١ مايو" : "Wednesday, May 21"}</span>
          <h1>{t.welcome}</h1>
          <p>{t.subtitle}</p>
        </div>
        <div
          className="weather-pill"
          aria-label={isAr ? "الجو مشمس، ٢٧ درجة" : "Sunny, 27 degrees"}
        >
          <span className="sun-icon" />
          <span>
            <b>27°</b>
            <small>{isAr ? "يوم جميل للتعلّم" : "A lovely day to learn"}</small>
          </span>
        </div>
      </section>

      <StudyFlow isAr={isAr} lang={lang} speak={speak} complete={complete} setPage={setPage} />

      <section className="continue-card" aria-labelledby="continue-title">
        <div className="course-visual" aria-hidden="true">
          <div className="planet planet-one" />
          <div className="planet planet-two" />
          <div className="laptop">
            <div className="laptop-screen">
              <span>&lt;/&gt;</span>
              <i />
              <i />
              <i />
            </div>
            <div className="laptop-base" />
          </div>
          <span className="float-star s1">✦</span>
          <span className="float-star s2">✦</span>
        </div>
        <div className="continue-content">
          <span className="section-kicker" id="continue-title">
            <Icon name="book" size={18} />
            {t.continue}
          </span>
          <h2>{t.ict}</h2>
          <p>{t.lesson}</p>
          <div className="lesson-progress">
            <div>
              <span style={{ width: `${progress}%` }} />
            </div>
            <b>
              {progress}% {t.completed}
            </b>
          </div>
          <button className="primary-btn" onClick={() => setPage("learning")}>
            {t.continueLesson}
            <Icon name="arrow" size={18} />
          </button>
        </div>
        <div className="goal-card">
          <div className="goal-icon">
            <Icon name="star" />
          </div>
          <span>
            <small>{t.today}</small>
            <b>15 / 20</b>
            <small>{t.minutes}</small>
          </span>
        </div>
      </section>

      <section className="quick-section">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{isAr ? "اختيارات سريعة" : "QUICK CHOICES"}</span>
            <h2>{t.quick}</h2>
          </div>
        </div>
        <div className="quick-grid">
          <button className="quick-card blue" onClick={() => setPage("learning")}>
            <span className="quick-icon">
              <Icon name="play" />
            </span>
            <span>
              <b>{t.startLesson}</b>
              <small>{isAr ? "اختاري مادة وابدئي الآن" : "Choose a subject and begin"}</small>
            </span>
            <Icon name="arrow" size={19} />
          </button>
          <button className="quick-card yellow" onClick={() => setPage("learning")}>
            <span className="quick-icon">
              <Icon name="spark" />
            </span>
            <span>
              <b>{t.practice}</b>
              <small>{isAr ? "تمارين تناسب طريقتك" : "Exercises made for you"}</small>
            </span>
            <Icon name="arrow" size={19} />
          </button>
          <button className="quick-card green" onClick={() => setPage("sessions")}>
            <span className="quick-icon">
              <Icon name="users" />
            </span>
            <span>
              <b>{t.joinSession}</b>
              <small>{isAr ? "تعلّمي وتحدثي مع أصدقاء" : "Learn and talk with friends"}</small>
            </span>
            <Icon name="arrow" size={19} />
          </button>
        </div>
      </section>

      <section className="week-card">
        <div className="week-intro">
          <span className="eyebrow">{isAr ? "ملخص الأسبوع" : "WEEKLY SUMMARY"}</span>
          <h2>{t.weekly}</h2>
          <p>
            {t.great} {isAr ? "تعلّمتِ أكثر من الأسبوع الماضي." : "You learned more than last week."}
          </p>
          <button className="text-link" onClick={() => setPage("progress")}>
            {isAr ? "شاهدي كل التقدّم" : "View all progress"}
            <Icon name="arrow" size={17} />
          </button>
        </div>
        <div className="week-ring">
          <ProgressRing value={72} />
          <span>{isAr ? "ممتاز!" : "Excellent!"}</span>
        </div>
        <div className="stat-list">
          <div>
            <span className="stat-icon blue">
              <Icon name="check" />
            </span>
            <span>
              <b>{activities.length + 2}</b>
              <small>{t.activities}</small>
            </span>
          </div>
          <div>
            <span className="stat-icon orange">
              <Icon name="star" />
            </span>
            <span>
              <b>4</b>
              <small>{t.streak}</small>
            </span>
          </div>
          <div>
            <span className="stat-icon purple">
              <Icon name="shield" />
            </span>
            <span>
              <b>2</b>
              <small>{t.badges}</small>
            </span>
          </div>
        </div>
      </section>
    </div>
  );
}
// مسار البداية في الصفحة الرئيسية: مادة -> درس -> (شرح | تمارين) -> تسجيل في التقدّم
function StudyFlow({ isAr, lang, speak, complete, setPage }) {
  const [step, setStep] = useState("subject"); // subject | lesson | mode | explain | exercises | done
  const [subject, setSubject] = useState(null);
  const [query, setQuery] = useState("");
  const [lesson, setLesson] = useState(null);
  const [suggestions, setSuggestions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [explanation, setExplanation] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [qi, setQi] = useState(0);
  const [picked, setPicked] = useState(null);
  const [result, setResult] = useState(null); // { correct, feedback }
  const [score, setScore] = useState(0);
  const [doneMode, setDoneMode] = useState("explain");
  const [listening, setListening] = useState(false);
  const recorder = useVoiceRecorder();
  const subjectName = subject === "english" ? "English" : "ICT";

  const reset = () => {
    setStep("subject");
    setSubject(null);
    setQuery("");
    setLesson(null);
    setSuggestions([]);
    setExplanation(null);
    setQuestions([]);
    setQi(0);
    setPicked(null);
    setResult(null);
    setScore(0);
    setError("");
  };

  const chooseSubject = (s) => {
    setSubject(s);
    setStep("lesson");
  };

  // _____ BACKEND: تحديد الدرس -> POST /study/lesson (الباك/الـ RAG يطابق كلام الطفل مع دروس المادة)
  const submitLesson = async (text = query) => {
    if (!text.trim()) return;
    setLoading(true);
    setError("");
    try {
      const res = await findLesson({ subject, query: text, lang });
      if (res.found) {
        setLesson(res.lesson);
        setSuggestions([]);
        setStep("mode");
      } else {
        setSuggestions(res.suggestions || []);
        setError(isAr ? "لم أجد هذا الدرس. هل تقصدين أحد هذه؟" : "I couldn't find that lesson. Did you mean one of these?");
      }
    } catch {
      setError(isAr ? "حدثت مشكلة، حاولي مرة أخرى." : "Something went wrong, please try again.");
    } finally {
      setLoading(false);
    }
  };

  // _____ BACKEND (Voice): الإجابة بالصوت. وضع حقيقي: تسجيل -> POST /voice/stt. وضع تجربة: Web Speech API.
  const toggleMic = async () => {
    if (USE_MOCK) {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) return;
      const rec = new SR();
      rec.lang = lang === "ar" ? "ar-EG" : "en-US";
      rec.onresult = (e) => {
        const text = e.results[0][0].transcript;
        setQuery(text);
        submitLesson(text);
      };
      rec.onend = () => setListening(false);
      setListening(true);
      rec.start();
      return;
    }
    try {
      if (!recorder.recording) {
        setListening(true);
        return await recorder.start();
      }
      const blob = await recorder.stop();
      setListening(false);
      const { text } = await transcribeAudio(blob, lang);
      setQuery(text);
      submitLesson(text);
    } catch {
      setListening(false);
    }
  };

  const chooseSuggestion = (s) => {
    setLesson(s);
    setSuggestions([]);
    setError("");
    setStep("mode");
  };

  // _____ BACKEND (RAG): شرح -> POST /study/explain
  const startExplain = async () => {
    setStep("explain");
    setLoading(true);
    try {
      setExplanation(await getExplanation({ lessonId: lesson.id, subject, lang }));
    } finally {
      setLoading(false);
    }
  };
  // _____ BACKEND (RAG): أسئلة التمارين -> POST /study/exercises
  const startExercises = async () => {
    setStep("exercises");
    setLoading(true);
    setQi(0);
    setScore(0);
    setPicked(null);
    setResult(null);
    try {
      const res = await getExercises({ lessonId: lesson.id, subject, lang });
      setQuestions(res.questions);
    } finally {
      setLoading(false);
    }
  };
  // _____ BACKEND: تصحيح الإجابة -> POST /exercises/:id/check (وفي وضع التجربة بنصحّح محلياً)
  const checkAnswer = async () => {
    const q = questions[qi];
    let res = null;
    try {
      res = await checkExercise(q.id, picked);
    } catch {
      /* نكمّل محلياً */
    }
    const correct = res ? res.correct : picked === q.correctId;
    if (correct) setScore((s) => s + 1);
    setResult({
      correct,
      feedback:
        res?.feedback ||
        (correct ? (isAr ? "إجابة رائعة!" : "Great answer!") : isAr ? "قريبة! حاولي في السؤال التالي." : "Close! Try the next one."),
    });
  };
  // _____ BACKEND (Progress): لما تخلص شرح أو تمارين -> تتسجل في التقدّم (POST /progress/activities عبر complete)
  const finish = (mode) => {
    complete(`flow:${subject}:${lesson.id}:${mode}`);
    setDoneMode(mode);
    setStep("done");
  };
  const nextQuestion = () => {
    if (qi + 1 >= questions.length) return finish("exercises");
    setQi(qi + 1);
    setPicked(null);
    setResult(null);
  };

  const listenExplanation = () => explanation && speak(explanation.sections.map((s) => `${s.heading}. ${s.text}`).join(" "));

  const prompts = {
    subject: isAr ? "هل نبدأ بـ English أم ICT؟" : "Shall we start with English or ICT?",
    lesson: isAr ? `نبدأ في أي درس من ${subjectName}؟` : `Which ${subjectName} lesson shall we start with?`,
    mode: isAr ? "هل تريدين شرحاً أم تمارين؟" : "Would you like an explanation or exercises?",
  };

  return (
    <section className="study-flow" aria-live="polite">
      <div className="study-head">
        <span className="eyebrow">{isAr ? "هيا نتعلّم" : "LET'S LEARN"}</span>
        {step !== "subject" && (
          <button className="secondary-btn" onClick={reset}>
            {isAr ? "البداية من جديد" : "Start over"}
          </button>
        )}
      </div>

      {["subject", "lesson", "mode"].includes(step) && (
        <h2>
          {prompts[step]}
          <button className="listen-btn" onClick={() => speak(prompts[step])} aria-label={isAr ? "استمعي للسؤال" : "Listen to the question"}>
            <Icon name="headphones" size={20} />
          </button>
        </h2>
      )}

      {step === "subject" && (
        <div className="study-cards">
          <button className="study-card english" onClick={() => chooseSubject("english")}>
            <span className="quick-icon"><Icon name="globe" /></span>
            <b>English</b>
            <small>{isAr ? "اللغة الإنجليزية" : "English language"}</small>
          </button>
          <button className="study-card ict" onClick={() => chooseSubject("ict")}>
            <span className="quick-icon"><Icon name="book" /></span>
            <b>ICT</b>
            <small>{isAr ? "تكنولوجيا المعلومات" : "Information technology"}</small>
          </button>
        </div>
      )}

      {step === "lesson" && (
        <div className="study-lesson">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitLesson();
            }}
          >
            <button type="button" onClick={toggleMic} className={`mic-btn ${listening ? "mic-active" : ""}`} aria-label={isAr ? "تحدثي" : "Speak"}>
              <Icon name={listening ? "stop" : "mic"} />
            </button>
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={isAr ? "اكتبي أو قولي اسم الدرس..." : "Type or say the lesson name..."}
              aria-label={isAr ? "اسم الدرس" : "Lesson name"}
            />
            <button className="primary-btn" type="submit" disabled={loading || !query.trim()}>
              {loading ? "…" : isAr ? "ابدئي" : "Go"}
              <Icon name="arrow" size={18} />
            </button>
          </form>
          {error && <p className="study-error">{error}</p>}
          {suggestions.length > 0 && (
            <div className="suggestions">
              {suggestions.map((s) => (
                <button key={s.id} className="secondary-btn" onClick={() => chooseSuggestion(s)}>
                  {s.title}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {step === "mode" && (
        <>
          <p className="study-lesson-name">
            <Icon name="book" size={18} /> {subjectName} — {lesson.title}
          </p>
          <div className="study-cards">
            <button className="study-card explain" onClick={startExplain}>
              <span className="quick-icon"><Icon name="play" /></span>
              <b>{isAr ? "شرح" : "Explanation"}</b>
              <small>{isAr ? "أشرح لكِ الدرس خطوة بخطوة" : "I'll explain the lesson step by step"}</small>
            </button>
            <button className="study-card exercises" onClick={startExercises}>
              <span className="quick-icon"><Icon name="spark" /></span>
              <b>{isAr ? "تمارين" : "Exercises"}</b>
              <small>{isAr ? "أسئلة لتجربي ما تعلمتِه" : "Questions to try what you learned"}</small>
            </button>
          </div>
        </>
      )}

      {step === "explain" && (
        <div className="study-panel">
          {loading || !explanation ? (
            <p>{isAr ? "جارٍ تجهيز الشرح…" : "Preparing the explanation…"}</p>
          ) : (
            <>
              <h3>{explanation.title}</h3>
              {explanation.sections.map((s, i) => (
                <div key={i} className="explain-section">
                  <b>{s.heading}</b>
                  <p>{s.text}</p>
                </div>
              ))}
              <div className="study-actions">
                <button className="secondary-btn" onClick={listenExplanation}>
                  <Icon name="headphones" size={18} />
                  {isAr ? "استمعي للشرح" : "Listen"}
                </button>
                <button className="primary-btn" onClick={() => finish("explain")}>
                  <Icon name="check" size={18} />
                  {isAr ? "أنهيت الشرح" : "I finished"}
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {step === "exercises" && (
        <div className="study-panel">
          {loading || !questions.length ? (
            <p>{isAr ? "جارٍ تجهيز الأسئلة…" : "Preparing the questions…"}</p>
          ) : (
            <>
              <span className="study-counter">
                {qi + 1} / {questions.length}
              </span>
              <h3>
                {questions[qi].question}
                <button className="listen-btn" onClick={() => speak(questions[qi].question)} aria-label={isAr ? "استمعي للسؤال" : "Listen to the question"}>
                  <Icon name="headphones" size={20} />
                </button>
              </h3>
              <div className="study-options">
                {questions[qi].options.map((o) => (
                  <button
                    key={o.id}
                    className={picked === o.id ? "selected" : ""}
                    disabled={!!result}
                    onClick={() => setPicked(o.id)}
                  >
                    {o.label}
                  </button>
                ))}
              </div>
              {result && (
                <div className={`feedback ${result.correct ? "correct" : ""}`} role="status">
                  <Icon name={result.correct ? "check" : "spark"} />
                  <span>{result.feedback}</span>
                </div>
              )}
              <div className="study-actions">
                {!result ? (
                  <button className="primary-btn" disabled={!picked} onClick={checkAnswer}>
                    {isAr ? "تحقّقي" : "Check"}
                  </button>
                ) : (
                  <button className="primary-btn" onClick={nextQuestion}>
                    {qi + 1 >= questions.length ? (isAr ? "إنهاء" : "Finish") : isAr ? "التالي" : "Next"}
                    <Icon name="arrow" size={18} />
                  </button>
                )}
              </div>
            </>
          )}
        </div>
      )}

      {step === "done" && (
        <div className="study-panel study-done">
          <span className="done-icon"><Icon name="star" size={34} /></span>
          <h3>{isAr ? "أحسنتِ! تم تسجيل تقدّمك" : "Well done! Your progress is saved"}</h3>
          {doneMode === "exercises" && (
            <p>
              {isAr ? `أجبتِ صحيحاً على ${score} من ${questions.length}` : `You got ${score} of ${questions.length} right`}
            </p>
          )}
          <div className="study-actions">
            <button className="secondary-btn" onClick={() => (doneMode === "explain" ? startExercises() : startExplain())}>
              {doneMode === "explain" ? (isAr ? "تمارين على نفس الدرس" : "Exercises on this lesson") : isAr ? "شرح الدرس" : "Explain this lesson"}
            </button>
            <button className="secondary-btn" onClick={() => setPage("progress")}>
              {isAr ? "شاهدي تقدّمي" : "See my progress"}
            </button>
            <button className="primary-btn" onClick={reset}>
              {isAr ? "درس جديد" : "New lesson"}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
function Learning({ isAr, speak, complete, lang, name, grade }) {
  const [conversationId, setConversationId] = useState(null);
  const [aiBusy, setAiBusy] = useState(false);
  const chatRecorder = useVoiceRecorder();
  const [mode, setMode] = useState("explain");
  const [activeSentence, setActiveSentence] = useState(-1);
  const [answer, setAnswer] = useState("");
  const [feedback, setFeedback] = useState("");
  const [correct, setCorrect] = useState(false);
  const [messages, setMessages] = useState([
    {
      from: "ai",
      text: isAr
        ? `أهلاً يا ${name}! أنا هنا لمساعدتك. ما الذي تريدين أن نراجعه؟`
        : `Hi ${name}! I'm here to help. What should we review?`,
    },
  ]);
  const [input, setInput] = useState("");
  const sentences = isAr
    ? [
        "الإنترنت شبكة كبيرة تربط أجهزة الكمبيوتر حول العالم.",
        "عندما نفتح موقعاً، يرسل جهازنا طلباً إلى جهاز آخر يُسمى الخادم.",
        "يرسل الخادم المعلومات إلينا في أجزاء صغيرة وسريعة.",
      ]
    : [
        "The internet is a large network connecting computers around the world.",
        "When we open a website, our device sends a request to another computer called a server.",
        "The server sends the information back in small, fast pieces.",
      ];
  const timer = useRef(null);
  const readLesson = () => {
    let i = 0;
    setActiveSentence(0);
    speak(sentences.join(" "));
    timer.current = window.setInterval(() => {
      i++;
      if (i >= sentences.length) {
        if (timer.current) clearInterval(timer.current);
        setActiveSentence(-1);
      } else setActiveSentence(i);
    }, 4300);
  };
  useEffect(
    () => () => {
      if (timer.current) clearInterval(timer.current);
      window.speechSynthesis?.cancel();
    },
    [],
  );
  // _____ BACKEND (AI Chat + RAG): إرسال سؤال الطفل -> POST /chat/messages (src/api/chat.js)
  // الباك يعمل RAG على محتوى الدرس (lessonId) ويرجّع الرد.
  const askAI = async (q) => {
    setMessages((m) => [...m, { from: "user", text: q }]);
    setAiBusy(true);
    try {
      const res = await sendChatMessage({ message: q, lessonId: "ict-lesson-3", lang, conversationId });
      setConversationId(res.conversationId);
      setMessages((m) => [...m, { from: "ai", text: res.reply }]);
    } catch {
      setMessages((m) => [
        ...m,
        { from: "ai", text: isAr ? "حصلت مشكلة، جرّبي مرة تانية." : "Something went wrong, please try again." },
      ]);
    } finally {
      setAiBusy(false);
    }
  };
  const send = (e) => {
    e.preventDefault();
    if (!input.trim() || aiBusy) return;
    const q = input;
    setInput("");
    askAI(q);
  };
  // _____ BACKEND (Voice): مايك الشات -> POST /voice/chat (الصوت يتحوّل لنص + رد AI + صوت الرد)
  const toggleChatMic = async () => {
    if (USE_MOCK) {
      setInput(isAr ? "اشرح بطريقة أبسط" : "Explain more simply"); // محاكاة في وضع التجربة
      return;
    }
    if (!chatRecorder.recording) return chatRecorder.start().catch(() => {});
    const blob = await chatRecorder.stop();
    setAiBusy(true);
    try {
      const res = await voiceChat(blob, { lang, lessonId: "ict-lesson-3", conversationId });
      setConversationId(res.conversationId ?? conversationId);
      setMessages((m) => [...m, { from: "user", text: res.transcript }, { from: "ai", text: res.reply }]);
      if (res.audioUrl) playAudioUrl(res.audioUrl);
      else speak(res.reply);
    } finally {
      setAiBusy(false);
    }
  };
  // _____ BACKEND (Exercises): التصحيح. لو الباك جاهز بيرجّع { correct, feedback } وإلا بنصحّح محلياً.
  const check = async () => {
    let result = null;
    try {
      result = await checkExercise("ict-ex-1", answer);
    } catch {
      /* نكمّل بالتصحيح المحلي */
    }
    const good = result ? result.correct : answer === "server";
    setCorrect(good);
    setFeedback(
      result?.feedback ||
        (good
          ? isAr
            ? "إجابة رائعة! الخادم يحفظ ويرسل المعلومات."
            : "Great answer! A server stores and sends information."
          : isAr
            ? "قريبة! فكري في الجهاز الذي يرسل الموقع إلينا."
            : "Almost! Think of the computer that sends the website to us."),
    );
    if (good) complete("ict-exercise-2");
  };
  return (
    <div className="page learning-page">
      <div className="learning-head">
        <div>
          <span className="eyebrow">
            {isAr ? `تكنولوجيا المعلومات • الصف ${gradeNames[grade] || gradeNames[4]}` : `ICT • GRADE ${grade || 4}`}
          </span>
          <h1>{isAr ? "كيف يعمل الإنترنت؟" : "How does the internet work?"}</h1>
        </div>
        <div className="mode-switch">
          <button className={mode === "explain" ? "active" : ""} onClick={() => setMode("explain")}>
            <Icon name="book" size={18} />
            {isAr ? "شرح الدرس" : "Explanation"}
          </button>
          <button
            className={mode === "exercise" ? "active" : ""}
            onClick={() => setMode("exercise")}
          >
            <Icon name="star" size={18} />
            {isAr ? "تمارين" : "Exercises"}
          </button>
        </div>
      </div>
      <div className="workspace">
        <section className="lesson-panel">
          {mode === "explain" ? (
            <>
              <div className="lesson-toolbar">
                <span>{isAr ? "الجزء ٢ من ٤" : "Part 2 of 4"}</span>
                <button onClick={readLesson}>
                  <Icon name="volume" size={19} />
                  {isAr ? "استمعي للشرح" : "Listen"}
                </button>
              </div>
              <div
                className="network-illustration"
                aria-label={
                  isAr
                    ? "رسم يوضح أجهزة متصلة بالإنترنت"
                    : "Illustration of devices connected through the internet"
                }
              >
                <span className="device d1">
                  <Icon name="user" />
                </span>
                <span className="device d2">
                  <Icon name="book" />
                </span>
                <span className="device d3">
                  <Icon name="globe" />
                </span>
                <span className="device server">
                  <Icon name="settings" />
                </span>
                <i />
                <i />
                <i />
              </div>
              <article className="lesson-copy">
                <h2>{isAr ? "شبكة كبيرة من الأجهزة" : "A big network of devices"}</h2>
                {sentences.map((s, i) => (
                  <p key={s} className={activeSentence === i ? "speaking" : ""}>
                    {s}
                  </p>
                ))}
                <div className="simple-example">
                  <Icon name="spark" />
                  <p>
                    <b>{isAr ? "مثال بسيط:" : "Simple example:"}</b>{" "}
                    {isAr
                      ? "عندما ترسلين رسالة لصديقتك، تسافر الرسالة عبر الشبكة حتى تصل إلى جهازها."
                      : "When you message a friend, it travels through the network until it reaches their device."}
                  </p>
                </div>
              </article>
              <div className="lesson-actions">
                <button className="secondary-btn">
                  <Icon name="arrow" />
                  {isAr ? "السابق" : "Previous"}
                </button>
                <button
                  className="primary-btn"
                  onClick={() => {
                    complete("ict-lesson-3");
                    setMode("exercise");
                  }}
                >
                  {isAr ? "فهمت، هيا نتمرّن" : "Got it, let’s practice"}
                  <Icon name="arrow" />
                </button>
              </div>
            </>
          ) : (
            <div className="exercise-card">
              <span className="exercise-count">{isAr ? "سؤال ١ من ٣" : "Question 1 of 3"}</span>
              <h2>
                {isAr
                  ? "ما اسم الكمبيوتر الذي يحفظ معلومات الموقع ويرسلها إلينا؟"
                  : "What do we call the computer that stores a website and sends it to us?"}
              </h2>
              <div className="answer-grid">
                {[
                  ["phone", isAr ? "الهاتف" : "Phone"],
                  ["server", isAr ? "الخادم" : "Server"],
                  ["keyboard", isAr ? "لوحة المفاتيح" : "Keyboard"],
                ].map(([id, label]) => (
                  <button
                    key={id}
                    className={answer === id ? "selected" : ""}
                    onClick={() => setAnswer(id)}
                  >
                    <span>
                      {id === "server" ? (
                        <Icon name="settings" />
                      ) : id === "phone" ? (
                        <Icon name="globe" />
                      ) : (
                        <Icon name="book" />
                      )}
                    </span>
                    {label}
                  </button>
                ))}
              </div>
              <button className="primary-btn" disabled={!answer} onClick={check}>
                {isAr ? "تحققي من الإجابة" : "Check answer"}
              </button>
              {feedback && (
                <div className={`feedback ${correct ? "correct" : ""}`} role="status">
                  <Icon name={correct ? "check" : "spark"} />
                  <span>{feedback}</span>
                </div>
              )}
            </div>
          )}
        </section>
        <aside className="chat-panel" aria-label={isAr ? "مساعد وصول" : "Wusool assistant"}>
          <div className="chat-head">
            <span className="assistant-orb">
              <Icon name="spark" />
            </span>
            <span>
              <b>{isAr ? "مساعدة وصول" : "Wusool helper"}</b>
              <small>
                <i />
                {isAr ? "متصلة الآن" : "Online now"}
              </small>
            </span>
          </div>
          <div className="messages" aria-live="polite">
            {messages.map((m, i) => (
              <div key={i} className={`message ${m.from}`}>
                {m.text}
              </div>
            ))}
            {aiBusy && <div className="message ai typing">…</div>}
          </div>
          <div className="chat-suggestions">
            <button onClick={() => setInput(isAr ? "اشرح بطريقة أبسط" : "Explain more simply")}>
              {isAr ? "اشرح بطريقة أبسط" : "Explain more simply"}
            </button>
            <button onClick={() => setInput(isAr ? "أعطني مثالاً" : "Give me an example")}>
              {isAr ? "أعطني مثالاً" : "Give me an example"}
            </button>
          </div>
          <form className="chat-input" onSubmit={send}>
            <button
              type="button"
              onClick={toggleChatMic}
              className={chatRecorder.recording ? "mic-active" : ""}
              aria-label={isAr ? "تحدثي" : "Speak"}
            >
              <Icon name={chatRecorder.recording ? "stop" : "mic"} />
            </button>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={isAr ? "اكتبي سؤالك هنا..." : "Type your question..."}
              aria-label={isAr ? "رسالة إلى وصول" : "Message to Wusool"}
            />
            <button type="submit" aria-label={isAr ? "إرسال" : "Send"}>
              <Icon name="send" />
            </button>
          </form>
        </aside>
      </div>
    </div>
  );
}
function ProgressPage({ isAr, activities }) {
  const all = [
    ["ict-1", isAr ? "أكملتِ درس تكنولوجيا المعلومات ١" : "Completed ICT Lesson 1"],
    ["vocab", isAr ? "أنهيتِ تدريب المفردات" : "Finished Vocabulary Practice"],
    ["ict-lesson-3", isAr ? "أكملتِ درس كيف يعمل الإنترنت" : "Completed How the Internet Works"],
    ["ict-exercise-2", isAr ? "أكملتِ تمرين تكنولوجيا المعلومات ٢" : "Completed ICT Exercise 2"],
  ];
  // أنشطة مسار البداية (id بالشكل flow:subject:lessonId:mode) بتظهر هنا تلقائياً
  const flowItems = activities
    .filter((id) => id.startsWith("flow:"))
    .map((id) => {
      const [, subj, lessonId, mode] = id.split(":");
      const name = subj === "english" ? "English" : "ICT";
      const what = mode === "exercises" ? (isAr ? "تمارين" : "Exercises") : isAr ? "شرح" : "Explanation";
      return [id, `${what} — ${name}: ${lessonId.replace(/_/g, " ")}`];
    });
  const items = [...all, ...flowItems];
  const pct = Math.min(100, 45 + activities.length * 10);
  return (
    <div className="page standard-page">
      <div className="page-title">
        <span className="eyebrow">{isAr ? "رحلتي التعليمية" : "MY LEARNING JOURNEY"}</span>
        <h1>{isAr ? "تقدّمي" : "My Progress"}</h1>
        <p>
          {isAr
            ? "كل خطوة صغيرة تقرّبكِ من هدفكِ. استمري!"
            : "Every small step brings you closer to your goal. Keep going!"}
        </p>
      </div>
      <div className="progress-overview">
        <div className="big-ring">
          <ProgressRing value={pct} size={160} />
          <span>
            <b>{isAr ? "تقدّم رائع" : "Great progress"}</b>
            <small>{isAr ? "هذا الفصل" : "this term"}</small>
          </span>
        </div>
        <div className="progress-stat">
          <span className="stat-icon blue">
            <Icon name="book" />
          </span>
          <b>8</b>
          <small>{isAr ? "دروس مكتملة" : "Lessons completed"}</small>
        </div>
        <div className="progress-stat">
          <span className="stat-icon orange">
            <Icon name="star" />
          </span>
          <b>14</b>
          <small>{isAr ? "تمريناً مكتملًا" : "Exercises completed"}</small>
        </div>
        <div className="progress-stat">
          <span className="stat-icon purple">
            <Icon name="clock" />
          </span>
          <b>3.5</b>
          <small>{isAr ? "ساعات تعلّم" : "Learning hours"}</small>
        </div>
      </div>
      <div className="content-grid">
        <section className="panel">
          <div className="panel-head">
            <h2>{isAr ? "الأنشطة المكتملة" : "Completed activities"}</h2>
            <span>
              {activities.length} {isAr ? "أنشطة" : "activities"}
            </span>
          </div>
          <div className="check-list">
            {items.map(([id, label]) => (
              <div key={id} className={activities.includes(id) ? "done" : ""}>
                <span>
                  <Icon name={activities.includes(id) ? "check" : "clock"} />
                </span>
                <p>
                  <b>{label}</b>
                  <small>
                    {activities.includes(id)
                      ? isAr
                        ? "مكتمل"
                        : "Completed"
                      : isAr
                        ? "لم يكتمل بعد"
                        : "Not completed yet"}
                  </small>
                </p>
              </div>
            ))}
          </div>
        </section>
        <section className="panel achievements">
          <h2>{isAr ? "أحدث الإنجازات" : "Latest achievements"}</h2>
          <div className="badge-row">
            <span className="badge b1">
              <Icon name="star" />
            </span>
            <span>
              <b>{isAr ? "نجمة المثابرة" : "Persistence Star"}</b>
              <small>{isAr ? "تعلّمتِ ٤ أيام متتالية" : "Learned 4 days in a row"}</small>
            </span>
          </div>
          <div className="badge-row">
            <span className="badge b2">
              <Icon name="globe" />
            </span>
            <span>
              <b>{isAr ? "مستكشفة الإنترنت" : "Internet Explorer"}</b>
              <small>{isAr ? "أكملتِ أول درس ICT" : "Completed your first ICT lesson"}</small>
            </span>
          </div>
        </section>
      </div>
    </div>
  );
}
function Sessions({ isAr, announce, room, setRoom, presence, name }) {
  const [sessions, setSessions] = useState([]);
  const [showCreate, setShowCreate] = useState(false);
  const [usernames, setUsernames] = useState("");
  // _____ BACKEND (Sessions): قائمة الجلسات المتاحة الآن -> GET /sessions (src/api/sessions.js)
  useEffect(() => {
    listSessions().then(setSessions).catch(() => {});
  }, []);
  const levelLabel = (l) =>
    ({ beginner: isAr ? "مبتدئ" : "Beginner", intermediate: isAr ? "متوسط" : "Intermediate" })[l] || l;
  // _____ BACKEND: الانضمام -> POST /sessions/:id/join ثم فتح غرفة الجلسة (WebSocket)
  const join = async (s) => {
    try {
      await joinSession(s.id);
      setRoom({ id: s.id, title: isAr ? s.titleAr || s.title : s.title });
      announce(isAr ? "تم الانضمام للجلسة بنجاح" : "You joined the session successfully");
    } catch {
      announce(isAr ? "تعذر الانضمام للجلسة" : "Could not join the session");
    }
  };
  // _____ BACKEND: إنشاء مجموعة خاصة -> POST /sessions/private { usernames } (الباك يبعت الدعوات ويضيف الـ AI)
  const createGroup = async () => {
    const list = usernames
      .split(/[\s,،]+/)
      .map((u) => u.replace("@", ""))
      .filter(Boolean);
    try {
      const g = await createPrivateSession({ usernames: list });
      setShowCreate(false);
      setUsernames("");
      setRoom({ id: g.id, title: g.title });
      announce(isAr ? "تم إنشاء المجموعة الخاصة" : "Private group created");
    } catch {
      announce(isAr ? "تعذر إنشاء المجموعة" : "Could not create the group");
    }
  };
  if (room)
    return (
      <SessionRoom
        isAr={isAr}
        name={name}
        room={room}
        presence={presence}
        announce={announce}
        onLeave={() => {
          leaveSession(room.id).catch(() => {});
          setRoom(null);
        }}
      />
    );
  return (
    <div className="page standard-page">
      <div className="page-title page-title-actions">
        <div>
          <span className="eyebrow">{isAr ? "تعلّم اجتماعي آمن" : "SAFE SOCIAL LEARNING"}</span>
          <h1>{isAr ? "جلسات الإنجليزية" : "English Sessions"}</h1>
          <p>
            {isAr
              ? "تدرّبي على الإنجليزية مع أصدقاء في غرف آمنة وممتعة."
              : "Practice English with friends in safe, fun rooms."}
          </p>
        </div>
        <button className="primary-btn" onClick={() => setShowCreate(true)}>
          <Icon name="plus" />
          {isAr ? "أنشئي مجموعة خاصة" : "Create private group"}
        </button>
      </div>
      <div className="safety-note">
        <Icon name="shield" />
        <span>
          <b>{isAr ? "مكان آمن للتعلّم" : "A safe place to learn"}</b>
          <small>
            {isAr
              ? "كل الجلسات مراقبة، ويمكن لولي أمركِ التحكم بمن تنضمين إليه."
              : "All sessions are moderated, and your parent controls who you can join."}
          </small>
        </span>
      </div>
      <h2 className="subheading">
        {isAr ? "جلسات متاحة الآن" : "Available now"}
        <span className="live-dot">{isAr ? "مباشر" : "LIVE"}</span>
      </h2>
      <div className="session-grid">
        {sessions.map((s) => (
          <article className="session-card" key={s.id}>
            <div className={`session-cover ${s.id}`}>
              <Icon name={s.id === "space" ? "star" : s.id === "animals" ? "friend" : "users"} size={38} />
              <span>{levelLabel(s.level)}</span>
            </div>
            <div className="session-body">
              <h3>{isAr ? s.titleAr || s.title : s.title}</h3>
              <div className="session-meta">
                <span>
                  <Icon name="users" size={18} />
                  {s.people} / {s.max}
                </span>
                <span>
                  <Icon name="clock" size={18} />
                  {s.time}
                </span>
              </div>
              <button className="primary-btn" onClick={() => join(s)}>
                {isAr ? "انضمي الآن" : "Join now"}
                <Icon name="arrow" />
              </button>
            </div>
          </article>
        ))}
      </div>
      {showCreate && (
        <div className="modal-backdrop" role="presentation" onMouseDown={() => setShowCreate(false)}>
          <div
            className="modal-card small-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="group-title"
            onMouseDown={(e) => e.stopPropagation()}
          >
            <button className="modal-close" onClick={() => setShowCreate(false)} aria-label={isAr ? "إغلاق" : "Close"}>
              ×
            </button>
            <Icon name="users" size={32} />
            <h2 id="group-title">{isAr ? "مجموعة خاصة" : "Private group"}</h2>
            <p>
              {isAr
                ? "أضيفي أسماء أصدقائكِ (مفصولة بمسافة) لبدء جلسة خاصة وآمنة."
                : "Add your friends’ usernames (separated by spaces) to start a safe private session."}
            </p>
            <label>
              {isAr ? "أسماء المستخدمين" : "Friend usernames"}
              <input placeholder="@sara_speaks @maryam_star" value={usernames} onChange={(e) => setUsernames(e.target.value)} />
            </label>
            <button className="primary-btn" onClick={createGroup}>
              {isAr ? "أنشئي المجموعة" : "Create group"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
// غرفة الجلسة: أطفال + AI tutor بيتكلم إنجليزي معاهم + دعوة الأصدقاء الأونلاين
function SessionRoom({ isAr, room, presence, announce, onLeave, name }) {
  const [participants, setParticipants] = useState([]);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [aiTyping, setAiTyping] = useState(false);
  const [friends, setFriends] = useState([]);
  const socket = useRef(null);
  const recorder = useVoiceRecorder();
  const isOnline = (f) => presence[f.id] ?? f.online;

  useEffect(() => {
    getFriends().then(setFriends).catch(() => {});
    if (USE_MOCK) {
      setParticipants([
        { id: 1, name },
        { id: 0, name: "Wusool AI", isAI: true },
      ]);
      setMessages([{ from: "ai", name: "Wusool AI", text: "Hi everyone! Let's practice English together. What's your favourite animal?" }]);
    }
    // _____ BACKEND (Realtime): اتصال WebSocket بالغرفة -> /ws/sessions/:id  (الأحداث موصوفة في src/api/sessions.js)
    socket.current = connectSessionRoom(room.id, (ev) => {
      if (ev.type === "participants") setParticipants(ev.list);
      if (ev.type === "ai_typing") setAiTyping(ev.value);
      if (ev.type === "message") {
        setMessages((m) => [...m, { from: ev.from.isAI ? "ai" : "friend", name: ev.from.name, text: ev.text }]);
        // _____ رد الـ AI بصوت: الباك يبعت audioUrl (TTS إنجليزي). لو مفيش نقرأه بصوت المتصفح.
        if (ev.from.isAI) {
          if (ev.audioUrl) playAudioUrl(ev.audioUrl);
          else if ("speechSynthesis" in window) {
            const u = new SpeechSynthesisUtterance(ev.text);
            u.lang = "en-US";
            u.rate = 0.9;
            window.speechSynthesis.speak(u);
          }
        }
      }
    });
    return () => {
      socket.current?.close();
      window.speechSynthesis?.cancel();
    };
  }, [room.id]);

  // _____ BACKEND: رسالة الطفل -> WebSocket { type: "message", text } (الباك يوزّعها على الغرفة ويخلّي الـ AI يرد)
  const send = (e) => {
    e.preventDefault();
    const text = input.trim();
    if (!text) return;
    setMessages((m) => [...m, { from: "user", name, text }]);
    setInput("");
    socket.current?.send({ type: "message", text });
    if (USE_MOCK) {
      setAiTyping(true);
      setTimeout(() => {
        setAiTyping(false);
        setMessages((m) => [...m, { from: "ai", name: "Wusool AI", text: "Nice! Can you say it in a full sentence?" }]);
      }, 900);
    }
  };
  // _____ BACKEND (Voice): تسجيل صوت الطفل -> POST /sessions/:id/voice (الباك يحوّله نص ويرد عبر الـ WebSocket)
  const toggleMic = async () => {
    if (USE_MOCK) return announce(isAr ? "الميكروفون يعمل مع الباك فقط" : "Voice works once the backend is connected");
    if (!recorder.recording) return recorder.start().catch(() => announce(isAr ? "تعذر تشغيل الميكروفون" : "Microphone unavailable"));
    const blob = await recorder.stop();
    sendSessionVoice(room.id, blob).catch(() => {});
  };
  // _____ BACKEND (Invite): دعوة صديق أونلاين -> POST /sessions/:id/invitations { friendId }
  const invite = async (f) => {
    try {
      await inviteFriendToSession(room.id, f.id);
      announce(isAr ? `تمت دعوة ${f.name}` : `${f.name} was invited`);
    } catch {
      announce(isAr ? "تعذرت الدعوة" : "Invitation failed");
    }
  };
  return (
    <div className="page standard-page">
      <div className="page-title page-title-actions">
        <div>
          <span className="eyebrow">{isAr ? "جلسة مباشرة" : "LIVE SESSION"}</span>
          <h1>{room.title}</h1>
        </div>
        <button className="secondary-btn" onClick={onLeave}>
          {isAr ? "مغادرة الجلسة" : "Leave session"}
        </button>
      </div>
      <div className="room-layout">
        <aside className="chat-panel room-chat" aria-label={isAr ? "محادثة الجلسة" : "Session chat"}>
          <div className="participants">
            {participants.map((p) => (
              <span key={p.id} className={`chip ${p.isAI ? "ai" : ""}`}>
                {p.isAI && <Icon name="spark" size={14} />}
                {p.name}
              </span>
            ))}
          </div>
          <div className="messages" aria-live="polite">
            {messages.map((m, i) => (
              <div key={i} className={`message ${m.from === "user" ? "user" : "ai"}`}>
                {m.from !== "user" && <small className="who">{m.name}</small>}
                {m.text}
              </div>
            ))}
            {aiTyping && <div className="message ai typing">…</div>}
          </div>
          <form className="chat-input" onSubmit={send}>
            <button type="button" onClick={toggleMic} className={recorder.recording ? "mic-active" : ""} aria-label={isAr ? "تحدثي" : "Speak"}>
              <Icon name={recorder.recording ? "stop" : "mic"} />
            </button>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type in English..."
              dir="ltr"
              aria-label={isAr ? "رسالة للجلسة" : "Session message"}
            />
            <button type="submit" aria-label={isAr ? "إرسال" : "Send"}>
              <Icon name="send" />
            </button>
          </form>
        </aside>
        <section className="panel invite-panel">
          <div className="panel-head">
            <h2>{isAr ? "ادعي صديقاً" : "Invite a friend"}</h2>
          </div>
          {friends.map((f) => (
            <div className="invite-row" key={f.id}>
              <span className="avatar">{f.name[0]}</span>
              <span>
                <b>{f.name}</b>
                <small>{isOnline(f) ? (isAr ? "أونلاين" : "Online") : isAr ? "غير متصل" : "Offline"}</small>
              </span>
              <i className={`online ${isOnline(f) ? "" : "off"}`} />
              <button className="secondary-btn" disabled={!isOnline(f)} onClick={() => invite(f)}>
                <Icon name="send" />
                {isAr ? "دعوة" : "Invite"}
              </button>
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}
function Friends({ isAr, announce, presence, openRoom }) {
  const [pending, setPending] = useState([]);
  const [friends, setFriends] = useState([]);
  const [approving, setApproving] = useState(null); // id الطلب اللي بيستنى كلمة مرور ولي الأمر
  const [parentPw, setParentPw] = useState("");
  const [reqError, setReqError] = useState("");
  // _____ BACKEND (Friends): GET /friends و GET /friends/requests (src/api/friends.js)
  useEffect(() => {
    getFriends().then(setFriends).catch(() => {});
    getFriendRequests().then(setPending).catch(() => {});
  }, []);
  const isOnline = (f) => presence[f.id] ?? f.online; // حالة الأونلاين اللحظية من WebSocket /ws/presence
  // _____ BACKEND: قبول/رفض -> POST /friends/requests/:id/accept|decline
  // القبول لازم كلمة مرور ولي الأمر (قاعدة في الباك)، والرفض مش محتاج.
  const respond = async (req, accept, password) => {
    try {
      await respondToRequest(req.id, accept, password);
    } catch (err) {
      setReqError(
        err?.status === 401
          ? isAr
            ? "كلمة مرور ولي الأمر غير صحيحة"
            : "Incorrect parent password"
          : isAr
            ? "تعذّر تنفيذ الطلب، حاولي مرة أخرى"
            : "Could not complete the request, please try again",
      );
      return;
    }
    setReqError("");
    setApproving(null);
    setParentPw("");
    setPending((p) => p.filter((r) => r.id !== req.id));
    if (accept) {
      if (USE_MOCK) setFriends((f) => [...f, { id: req.id, name: req.name, username: req.username, online: false }]);
      else getFriends().then(setFriends).catch(() => {});
      announce(isAr ? `تم قبول ${req.name} كصديقة` : `${req.name} was added as a friend`);
    }
  };
  // _____ BACKEND: دعوة صديق لجلسة إنجليزية -> POST /sessions/private { usernames: [username] }
  // (الباك ينشئ غرفة فيها الـ AI ويبعت الدعوة للصديق لو أونلاين، وبعدين نفتح الغرفة)
  const inviteToSession = async (f) => {
    try {
      const g = await createPrivateSession({ usernames: [f.username] });
      announce(isAr ? `تمت دعوة ${f.name} إلى جلسة إنجليزية` : `${f.name} was invited to an English session`);
      openRoom({ id: g.id, title: g.title });
    } catch {
      announce(isAr ? "تعذرت الدعوة" : "Invitation failed");
    }
  };
  return (
    <div className="page standard-page">
      <div className="page-title">
        <span className="eyebrow">{isAr ? "نتعلّم معاً" : "LEARN TOGETHER"}</span>
        <h1>{isAr ? "أصدقائي" : "My Friends"}</h1>
        <p>{isAr ? "أصدقاء التعلّم يجعلون التدريب أكثر متعة." : "Learning friends make practice more fun."}</p>
      </div>
      {pending.length > 0 && (
        <section className="panel request-panel">
          <div className="panel-head">
            <h2>{isAr ? "طلبات الصداقة" : "Friend requests"}</h2>
            <span>{pending.length}</span>
          </div>
          {pending.map((r) => (
            <div key={r.id}>
              <div className="request">
                <span className="avatar">{r.name[0]}</span>
                <span>
                  <b>{r.name}</b>
                  <small>@{r.username}</small>
                </span>
                <button
                  className="primary-btn"
                  onClick={() => (USE_MOCK ? respond(r, true) : setApproving(approving === r.id ? null : r.id))}
                >
                  <Icon name="check" />
                  {isAr ? "قبول" : "Accept"}
                </button>
                <button className="icon-btn" onClick={() => respond(r, false)} aria-label={isAr ? "رفض" : "Decline"}>
                  ×
                </button>
              </div>
              {approving === r.id && (
                <form
                  className="parent-approve"
                  onSubmit={(e) => {
                    e.preventDefault();
                    respond(r, true, parentPw);
                  }}
                >
                  <label>
                    {isAr ? "كلمة مرور ولي الأمر للموافقة" : "Parent password to approve"}
                    <input
                      type="password"
                      required
                      autoFocus
                      autoComplete="current-password"
                      value={parentPw}
                      onChange={(e) => setParentPw(e.target.value)}
                    />
                  </label>
                  <button className="primary-btn" type="submit">
                    {isAr ? "تأكيد" : "Confirm"}
                  </button>
                </form>
              )}
            </div>
          ))}
          {reqError && (
            <p className="error" role="alert">
              {reqError}
            </p>
          )}
        </section>
      )}
      <h2 className="subheading">
        {isAr ? "قائمة الأصدقاء" : "Friends list"} <span>{friends.length}</span>
      </h2>
      <div className="friends-grid">
        {friends.map((f, i) => (
          <article className="friend-card" key={f.id}>
            <span className={`avatar color-${i % 3}`}>{f.name[0]}</span>
            <span>
              <b>{f.name}</b>
              <small>
                @{f.username} • {isOnline(f) ? (isAr ? "أونلاين" : "Online") : isAr ? "غير متصل" : "Offline"}
              </small>
            </span>
            <i className={`online ${isOnline(f) ? "" : "off"}`} />
            <button className="secondary-btn" disabled={!isOnline(f)} onClick={() => inviteToSession(f)}>
              <Icon name="send" />
              {isAr ? "دعوة لجلسة" : "Invite"}
            </button>
          </article>
        ))}
      </div>
    </div>
  );
}
function Settings({ isAr, dyslexia, setDyslexia, contrast, setContrast, speak, name, grade }) {
  return (
    <div className="page standard-page">
      <div className="page-title">
        <span className="eyebrow">{isAr ? "تجربة تناسبكِ" : "MADE FOR YOU"}</span>
        <h1>{isAr ? "الإعدادات" : "Settings"}</h1>
        <p>
          {isAr
            ? "عدّلي وصول ليصبح التعلّم أسهل وأكثر راحة."
            : "Adjust Wusool to make learning easier and more comfortable."}
        </p>
      </div>
      <div className="settings-layout">
        <section className="panel">
          <h2>{isAr ? "إعدادات سهولة الوصول" : "Accessibility settings"}</h2>
          <Setting
            icon="book"
            title={isAr ? "خط مناسب لعسر القراءة" : "Dyslexia-friendly type"}
            text={isAr ? "مسافات أكبر وخط أكثر وضوحاً" : "More spacing and clearer letter shapes"}
            value={dyslexia}
            setValue={setDyslexia}
          />
          <Setting
            icon="eye"
            title={isAr ? "تباين عالٍ" : "High contrast"}
            text={isAr ? "ألوان واضحة للرؤية الضعيفة" : "Clear colors for low vision"}
            value={contrast}
            setValue={setContrast}
          />
          <Setting
            icon="volume"
            title={isAr ? "قراءة المحتوى بصوت" : "Read content aloud"}
            text={isAr ? "اختبري صوت مساعد وصول" : "Test Wusool’s voice assistant"}
            button={
              <button
                className="secondary-btn"
                onClick={() =>
                  speak(
                    isAr
                      ? `مرحباً يا ${name}. أنا وصول، وسأساعدكِ في رحلة التعلّم.`
                      : `Hello ${name}. I'm Wusool, and I'll help you on your learning journey.`,
                  )
                }
              >
                <Icon name="play" />
                {isAr ? "جرّبي الصوت" : "Test voice"}
              </button>
            }
          />
          <Setting
            icon="headphones"
            title={isAr ? "إشارات صوتية" : "Audio cues"}
            text={
              isAr
                ? "تشغيل صوت عند بدء الميكروفون وإيقافه"
                : "Play sounds when the microphone opens and closes"
            }
            value={true}
            setValue={() => {}}
          />
        </section>
        <section className="panel">
          <h2>{isAr ? "اللغة والتعلّم" : "Language & learning"}</h2>
          <div className="form-row">
            <label>{isAr ? "اللغة المفضلة" : "Preferred language"}</label>
            <select defaultValue={isAr ? "ar" : "en"}>
              <option value="ar">العربية</option>
              <option value="en">English</option>
            </select>
          </div>
          <div className="form-row">
            <label>{isAr ? "الصف الدراسي" : "School grade"}</label>
            <select defaultValue={String(grade || 4)}>
              <option value="4">{isAr ? "الصف الرابع" : "Grade 4"}</option>
              <option value="5">{isAr ? "الصف الخامس" : "Grade 5"}</option>
            </select>
          </div>
          <div className="parent-control">
            <Icon name="lock" />
            <span>
              <b>{isAr ? "إعدادات ولي الأمر" : "Parent controls"}</b>
              <small>
                {isAr
                  ? "إدارة الملف الشخصي والأصدقاء والخصوصية"
                  : "Manage profile, friends, and privacy"}
              </small>
            </span>
            <button className="text-link">
              {isAr ? "فتح" : "Open"}
              <Icon name="arrow" />
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
function Setting({ icon, title, text, value, setValue, button }) {
  return (
    <div className="setting-row">
      <span className="stat-icon blue">
        <Icon name={icon} />
      </span>
      <span>
        <b>{title}</b>
        <small>{text}</small>
      </span>
      {button || (
        <button
          className={`toggle ${value ? "on" : ""}`}
          role="switch"
          aria-checked={value}
          onClick={() => setValue?.(!value)}
        >
          <i />
        </button>
      )}
    </div>
  );
}
const gradeNames = { 4: "الرابع", 5: "الخامس" };
const accessLabels = {
  dyslexia: { ar: "عسر القراءة", en: "Dyslexia" },
  blind: { ar: "كف البصر", en: "Blind" },
  both: { ar: "عسر القراءة وكف البصر", en: "Dyslexia & blind" },
};
function ProfileModal({ isAr, me, close, announce, onSignOut }) {
  const [tab, setTab] = useState("children");
  const [adding, setAdding] = useState(false);
  const [username, setUsername] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [childName, setChildName] = useState("");
  const [grade, setGrade] = useState(4);
  const [access, setAccess] = useState("dyslexia");
  const [parentPassword, setParentPassword] = useState("");
  // _____ BACKEND (Profile): التحقق من إن اسم المستخدم فريد -> GET /users/check-username
  useEffect(() => {
    const u = username.replace("@", "").trim();
    if (!u) return setInvalid(false);
    const id = setTimeout(() => checkUsername(u).then((r) => setInvalid(!r.available)).catch(() => {}), 350);
    return () => clearTimeout(id);
  }, [username]);
  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={close}>
      <div
        className="modal-card profile-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="profile-title"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <button className="modal-close" onClick={close} aria-label={isAr ? "إغلاق" : "Close"}>
          ×
        </button>
        <div className="modal-tabs">
          <button className={tab === "children" ? "active" : ""} onClick={() => setTab("children")}>
            {isAr ? "ملفات الأطفال" : "Child profiles"}
          </button>
          <button className={tab === "parent" ? "active" : ""} onClick={() => setTab("parent")}>
            {isAr ? "حساب ولي الأمر" : "Parent account"}
          </button>
        </div>
        {tab === "children" ? (
          <>
            <h2 id="profile-title">{isAr ? "من سيتعلّم اليوم؟" : "Who is learning today?"}</h2>
            <div className="child-profile">
              <span className="avatar">{(me?.name?.trim()[0] || "?").toUpperCase()}</span>
              <span>
                <b>{me?.name}</b>
                <small>
                  @{me?.username} • {isAr ? `الصف ${gradeNames[me?.grade] || me?.grade}` : `Grade ${me?.grade}`} •{" "}
                  {accessLabels[me?.accessibility]?.[isAr ? "ar" : "en"]}
                </small>
              </span>
              <span className="active-label">
                <Icon name="check" />
                {isAr ? "نشط" : "Active"}
              </span>
            </div>
            {!adding ? (
              <button className="add-profile" onClick={() => setAdding(true)}>
                <Icon name="plus" />
                {isAr ? "إضافة ملف طفل" : "Add child profile"}
              </button>
            ) : (
              <form
                className="add-form"
                // _____ BACKEND: إنشاء ملف طفل جديد -> POST /children
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (invalid || !username) return;
                  try {
                    await createChild({
                      name: childName,
                      username: username.replace("@", ""),
                      grade,
                      accessibility: access,
                      parentPassword,
                    });
                    announce(isAr ? "تم إنشاء ملف الطفل" : "Child profile created");
                    setParentPassword("");
                    setAdding(false);
                  } catch (err) {
                    announce(
                      err?.status === 401
                        ? isAr
                          ? "كلمة مرور ولي الأمر غير صحيحة"
                          : "Incorrect parent password"
                        : isAr
                          ? "تعذر إنشاء الملف"
                          : "Could not create the profile",
                    );
                  }
                }}
              >
                <h3>{isAr ? "ملف طفل جديد" : "New child profile"}</h3>
                <div className="two-fields">
                  <label>
                    {isAr ? "اسم الطفل" : "Child name"}
                    <input required value={childName} onChange={(e) => setChildName(e.target.value)} />
                  </label>
                  <label>
                    {isAr ? "اسم مستخدم فريد" : "Unique username"}
                    <input
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      required
                      aria-invalid={invalid}
                    />
                    {invalid && (
                      <small className="error">
                        {isAr ? "هذا الاسم مستخدم، جرّبي اسماً آخر" : "This username is taken"}
                      </small>
                    )}
                  </label>
                </div>
                <div className="two-fields">
                  <label>
                    {isAr ? "الصف الدراسي" : "Grade"}
                    <select value={grade} onChange={(e) => setGrade(+e.target.value)}>
                      <option value={4}>{isAr ? "الصف الرابع" : "Grade 4"}</option>
                      <option value={5}>{isAr ? "الصف الخامس" : "Grade 5"}</option>
                    </select>
                  </label>
                  <label>
                    {isAr ? "احتياج الوصول" : "Accessibility preference"}
                    <select value={access} onChange={(e) => setAccess(e.target.value)}>
                      <option value="dyslexia">{isAr ? "عسر القراءة" : "Dyslexia"}</option>
                      <option value="blind">{isAr ? "كف البصر" : "Blind"}</option>
                      <option value="both">{isAr ? "كلاهما" : "Both"}</option>
                    </select>
                  </label>
                </div>
                <label>
                  {isAr ? "كلمة مرور ولي الأمر (للتأكيد)" : "Parent password (to confirm)"}
                  <input
                    type="password"
                    required
                    autoComplete="current-password"
                    value={parentPassword}
                    onChange={(e) => setParentPassword(e.target.value)}
                  />
                </label>
                <button className="primary-btn" type="submit">
                  {isAr ? "حفظ الملف" : "Save profile"}
                </button>
              </form>
            )}
          </>
        ) : (
          <div className="parent-pane">
            <span className="avatar">
              <Icon name="user" />
            </span>
            <h2>{me?.parent?.name}</h2>
            <p>{me?.parent?.email}</p>
            <div className="safety-note">
              <Icon name="shield" />
              <span>
                <b>{isAr ? "حساب ولي أمر محمي" : "Protected parent account"}</b>
                <small>
                  {isAr
                    ? "إعدادات الأطفال والجلسات تحت تحكمك"
                    : "Child and session settings are under your control"}
                </small>
              </span>
            </div>
            <button className="secondary-btn">
              <Icon name="settings" />
              {isAr ? "إدارة الحساب" : "Manage account"}
            </button>
          </div>
        )}
        <button className="secondary-btn signout-btn" onClick={onSignOut}>
          {isAr ? "تسجيل الخروج" : "Sign out"}
        </button>
      </div>
    </div>
  );
}
function MobileNav({ page, setPage, t }) {
  return (
    <nav className="mobile-nav" aria-label={t.navLabel}>
      {navItems.slice(0, 5).map((item) => (
        <button
          key={item.id}
          className={page === item.id ? "active" : ""}
          onClick={() => setPage(item.id)}
        >
          <Icon name={item.icon} />
          <span>{t[item.id]}</span>
        </button>
      ))}
    </nav>
  );
}
// بوابة الدخول: لو مفيش جلسة يظهر Sign in / Sign up، وبعد الدخول يظهر التطبيق
function App() {
  const [me, setMe] = useState(null);
  const [checking, setChecking] = useState(hasSession());
  useEffect(() => {
    if (!hasSession()) return;
    getMe()
      .then(setMe)
      .catch(() => {})
      .finally(() => setChecking(false));
  }, []);
  // التوكن انتهى (401 من أي طلب) -> نرجع لشاشة الدخول
  useEffect(() => {
    const out = () => setMe(null);
    window.addEventListener("wusool:unauthorized", out);
    return () => window.removeEventListener("wusool:unauthorized", out);
  }, []);
  const signOut = async () => {
    await logout();
    setMe(null);
  };
  if (checking) return <div className="auth-shell" aria-busy="true" />;
  if (!me) return <AuthScreen onAuthed={setMe} />;
  // key عشان لو اتبدل الحساب تتصفّر كل الحالات (التقدم، الجلسات...)
  return <MainApp key={me.id} me={me} onSignOut={signOut} />;
}
export default App;
