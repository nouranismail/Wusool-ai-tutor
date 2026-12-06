import { request } from "./client";
export const getVoiceCapabilities = () => request("/voice/capabilities");

function audioForm(audio, fields) {
  const form = new FormData();
  form.append("audio", audio, "speech.webm");
  for (const [key, value] of Object.entries(fields)) if (value) form.append(key, value);
  return form;
}
export const transcribeAudio = (audio, lang) =>
  request("/voice/stt", { method: "POST", form: audioForm(audio, { lang }) });
export const voiceChat = (audio, context) =>
  request("/voice/chat", { method: "POST", form: audioForm(audio, context) });
export const synthesizeSpeech = async (text, lang) =>
  (await request("/voice/tts", { method: "POST", body: { text, lang }, raw: true })).blob();
