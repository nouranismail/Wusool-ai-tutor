# ربط الباك بـ وصول (Wusool)

كل مكان ربط مكتوب في الكود بعلامة `_____ BACKEND`. ابحثي عنها (Ctrl+Shift+F).
الفرونت بيشتغل دلوقتي ببيانات تجريبية (`VITE_USE_MOCK=true`). لما الباك يجهز:
1. انسخي `.env.example` باسم `.env` وحطي `VITE_API_URL` و `VITE_WS_URL`
2. خلّي `VITE_USE_MOCK=false`

## الملفات (كلها في `src/api/`)
| الملف | بيعمل إيه | Endpoints |
|---|---|---|
| `client.js` | الـ base URL والتوكن و WebSocket | — |
| `auth.js` | **التسجيل / الدخول / الخروج**، الحساب، ملفات الأطفال، الإعدادات | `POST /auth/register` `POST /auth/login` `POST /auth/logout` `GET /me` `GET /users/check-username` `POST /children` `PATCH /me/settings` |
| `chat.js` | شات الـ AI + **RAG** | `POST /chat/messages` `GET /chat/history` `POST /rag/documents` |
| `voice.js` | **الفويس** (STT / TTS) | `POST /voice/chat` `POST /voice/stt` `POST /voice/tts` |
| `friends.js` | الأصدقاء، الطلبات، **أونلاين**، الدعوة | `GET /friends` `GET/POST /friends/requests` `POST /sessions/:id/invitations` + WS `/ws/presence` |
| `sessions.js` | جلسات الإنجليزي + غرفة الـ AI | `GET /sessions` `POST /sessions/:id/join` `POST /sessions/private` `POST /sessions/:id/voice` + WS `/ws/sessions/:id` |
| `study.js` | مسار البداية في الصفحة الرئيسية (مادة → درس → شرح/تمارين) + **RAG** | `POST /study/lesson` `POST /study/explain` `POST /study/exercises` |
| `progress.js` | الدروس، التمارين، التقدّم، تقرير ولي الأمر | `GET /lessons/:id` `POST /exercises/:id/check` `GET /progress` `POST /progress/activities` |

## مسار البداية (`StudyFlow` في الصفحة الرئيسية)
1. كارتين: **English** أو **ICT**
2. سؤال "نبدأ في أي درس؟" (كتابة أو صوت) ← `POST /study/lesson` (الـ RAG يطابق الدرس، ولو مالقاش يرجّع `suggestions`)
3. كارتين: **شرح** أو **تمارين**
4. شرح ← `POST /study/explain` • تمارين ← `POST /study/exercises` والتصحيح في `POST /exercises/:id/check`
5. بعد الانتهاء بيتسجل نشاط id بالشكل `flow:<subject>:<lessonId>:<explain|exercises>` عبر `POST /progress/activities` ويظهر في صفحة التقدّم.
   ملحوظة: صفحة التقدّم بتعرض اسم الدرس من الـ `lessonId`، فلو عايزة اسم أحلى خلّي الباك يرجّع `title` في `GET /progress`.

## أماكن الاستخدام في `src/App.jsx`
- **`StudyFlow`** (جديدة): كل خطوات المسار اللي فوق
- **`App`**: `getMe` (بيانات الطفل) • `getProgress` • اشتراك presence (مين أونلاين + الدعوات الواردة) • `toggleMic` (المايك العام → `/voice/chat`) • `completeActivity`
- **`Learning`**: `askAI` (شات الدرس + RAG) • `toggleChatMic` • `check` (تصحيح التمرين)
- **`Sessions`**: `listSessions` • `join` • `createGroup`
- **`SessionRoom`** (جديدة): WebSocket الغرفة • رسائل الأطفال والـ AI • صوت الطفل • صوت رد الـ AI • دعوة الأصدقاء الأونلاين
- **`Friends`**: `getFriends` • الطلبات • أونلاين لحظي • دعوة لجلسة
- **`ProfileModal`**: `checkUsername` • `createChild`

## أحداث الـ WebSocket
**`/ws/presence`** ← `{type:"presence", userId, online}` • `{type:"invitation", sessionId, sessionTitle, from:{name}}`

**`/ws/sessions/:id`**
- من الباك: `participants` • `message {from:{id,name,isAI}, text, audioUrl?}` • `ai_typing {value}`
- من الفرونت: `{type:"message", text}`

## ملاحظات للباك
- الباك **ما يبعتش** رسالة الطفل لنفس الطفل تاني (الفرونت بيعرضها فوراً).
- الـ AI في الغرفة لازم يتكلم **إنجليزي بس** ويبعت `audioUrl` (TTS) لو متاح.
- الدعوة: الباك يتأكد إن الصديق أونلاين وإن ولي الأمر سامح، وبعدين يبعتله حدث `invitation`.
- الـ RAG كله في الباك: الفرونت بيبعت `lessonId` والباك يجيب السياق من الـ vector store.

## الحساب (Sign up / Sign in / Sign out) — `src/AuthScreen.jsx` + `src/api/auth.js`
ولي الأمر هو اللي بيعمل الحساب، وبيدخل بيانات الطفل معاه في نفس الفورم.

**`POST /auth/register`**
```json
{ "parentName": "...", "email": "...", "password": "...(8+)", "childName": "...",
  "username": "layan_star", "grade": 4, "accessibility": "dyslexia | blind | both" }
```
← `{ token, user }`. الأخطاء: `409 {code:"email_taken"}` أو `409 {code:"username_taken"}`.

**`POST /auth/login`** body `{ identifier, password }` (identifier = الإيميل **أو** اسم المستخدم) ← `{ token, user }`. الخطأ: `401 {code:"invalid_credentials"}`.

**`POST /auth/logout`** ← `204` (الفرونت بيمسح التوكن من عنده في كل الأحوال).

**`GET /me`** ← `user`:
```json
{ "id": 1, "name": "Layan Ahmed", "username": "layan_star", "grade": 4,
  "accessibility": "dyslexia", "parent": { "name": "...", "email": "..." } }
```
- الـ `username` لازم يكون فريد (غير حساس لحروف كبيرة/صغيرة) و `email` فريد. الفرونت بيتحقق لحظياً من `GET /users/check-username`.
- كلمة المرور تتخزن مشفّرة (bcrypt/argon2) في الباك.
- لو أي endpoint رجّع `401` والتوكن موجود، الفرونت بيمسحه ويرجّع المستخدم لشاشة الدخول تلقائياً.
- `accessibility = dyslexia | both` بيفعّل خط عسر القراءة تلقائياً بعد الدخول.

**وضع التجربة** (`VITE_USE_MOCK=true`): الحسابات بتتخزن في المتصفح بس (localStorage) عشان تجربي الشاشات من غير باك.

## ما تم ضبطه بعد مراجعة الفرونت مع الباك (Wusool-ai-tutor)
- **الصفوف المدعومة: الرابع والخامس فقط** (الصف الثالث اتشال من التسجيل وملف الطفل والإعدادات). الباك بيرفض أي صف تاني بـ `400 { code: "unsupported_grade" }`.
- **الأخطاء** بترجع بالشكل `{ "code": "...", "detail": "..." }` (مثلاً `email_taken` و `username_taken` و `invalid_credentials` و `wrong_parent_password`).
- **`POST /auth/login`** و **`POST /auth/register`** بيرجّعوا `{ token, user }` وفيهم `token` بتاع الطفل مباشرة (الباك بيرجّع كمان `parentToken` و `children` لتبديل الملفات).
- **`accessibility`** في `user` نص: `dyslexia | blind | both` (الباك بيخزّنه كـ dyslexiaFont / readAloud).
- **`POST /children`** لازم `parentPassword` في الـ body (فيه خانة كلمة مرور ولي الأمر في فورم "إضافة ملف طفل").
- **`GET /friends/requests`** بيرجّع الطلبات الواردة: `[{ id, userId, name, username }]`.
- **`POST /friends/requests/:id/accept`** body `{ parentPassword }` (موافقة ولي الأمر) • **`/decline`** من غير body.
- **`POST /sessions/private`** body `{ title?, usernames: [...] }`، والجلسة فيها طفلين بحد أقصى (صديق واحد فقط).
- **`GET /chat/history?lessonId=...`** بيرجّع آخر محادثة للطفل في الدرس (أو `[]`).
- أسئلة التمارين فيها `id` (بيتبعت لـ `/exercises/:id/check`).
- لازم تعملي ملف `.env` وتخلّي `VITE_USE_MOCK=false` وإلا الفرونت مش هيكلّم الباك أصلاً.

