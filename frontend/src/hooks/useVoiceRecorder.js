// تسجيل صوت من الميكروفون (MediaRecorder) وإرجاعه كـ Blob جاهز للإرسال للباك (src/api/voice.js)
import { useRef, useState } from "react";

export function useVoiceRecorder() {
  const [recording, setRecording] = useState(false);
  const recorder = useRef(null);
  const chunks = useRef([]);

  const start = async () => {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const rec = new MediaRecorder(stream);
    chunks.current = [];
    rec.ondataavailable = (e) => chunks.current.push(e.data);
    rec.start();
    recorder.current = rec;
    setRecording(true);
  };

  // بترجع Promise<Blob>
  const stop = () =>
    new Promise((resolve) => {
      const rec = recorder.current;
      if (!rec) return resolve(null);
      rec.onstop = () => {
        rec.stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        resolve(new Blob(chunks.current, { type: "audio/webm" }));
      };
      rec.stop();
    });

  return { recording, start, stop };
}
