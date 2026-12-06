# Frontend API integration

The frontend uses the live backend for all account, curriculum, chat, progress, and social data. In development, Vite proxies `/api` and `/ws` to the backend at `127.0.0.1:8000`. When deploying separately, set `VITE_API_URL` and `VITE_WS_URL` before building and configure the backend's CORS origins.

| Area | Endpoints and behavior |
|---|---|
| Profiles | `POST /api/auth/login` accepts a parent email or child username with the parent password. An email selects the oldest child profile. `GET /api/children` lists sibling profiles; `POST /api/children` and `POST /api/auth/children/{id}/select` require `parentPassword`. |
| Settings | `PATCH /api/me/settings` saves language and accessibility for the active child. `PATCH /api/parent/settings` updates the parent name with password confirmation. |
| Friends | `GET /api/friends/requests/all` lists sent and received requests. `POST /api/friends/requests` takes `username` and `parentPassword`, and `POST /api/friends/requests/{id}/accept` also requires `parentPassword`. Use `DELETE /api/friends/requests/{id}` to cancel and `DELETE /api/friends/{id}` to remove. |
| Learning | `GET /api/study/catalog` lists textbook lessons for the child's grade. `/api/study/explain` saves a lesson explanation, which provides context to `/api/chat/messages` and `/api/study/exercises`. `GET /api/chat/history?lessonId=…&includeThread=true` restores the reply history and conversation ID. |
| Progress | `POST /api/progress/activities` takes `activityId: "lesson:<catalog-id>"` and `activeSeconds` when a child marks an explained lesson complete. `POST /api/exercises/{id}/check` records each answered question once. `GET /api/progress` reports completion totals and elapsed learning time (estimated from the visible lesson/question). |
| English sessions | `POST /api/sessions/private` takes exactly one approved, online friend's username. Only the two invited children can join. `/ws/presence` delivers online status and invitations; `/ws/sessions/{id}` receives `{type:"message", text}` and broadcasts participant lists, text replies, AI typing, and errors. |

## Voice integration

`GET /api/voice/capabilities` reports `stt`, `tts`, `chat`, and `sessionVoice`. Until a provider is connected, they report `false` and the following endpoints return `501` with `code: "voice_unavailable"`:

- `POST /api/voice/stt`: multipart `audio` and `lang`; returns `{ text }` when enabled.
- `POST /api/voice/tts`: JSON `{ text, lang }`; returns `audio/mpeg` when enabled.
- `POST /api/voice/chat`: multipart `audio`, `lang`, optional `lessonId`, `conversationId`, and `subject`; returns `{ transcript, reply, conversationId, audioUrl? }`.
- `POST /api/sessions/{id}/voice`: multipart `audio` in a joined room. The future provider should feed the resulting text into the same turn pipeline used by the session WebSocket.

Chat and English sessions work with written messages today. The lesson **Listen** control uses the browser's read-aloud feature.
