import os
import time
from typing import Dict, Optional
from ai_voice.pipeline import VoicePipeline


class VoiceOnboarding:
    """
    Hands-free voice onboarding flow for Wusool with echo guard,
    live transcript logging, keyboard fallback, and bounded retries.
    """

    def __init__(self, pipeline: Optional[VoicePipeline] = None):
        self.pipeline = pipeline or VoicePipeline()
        # Balanced mic sensitivity + faster timeout so it never hangs
        self.pipeline.recorder.silence_threshold = 0.020
        self.pipeline.recorder.max_duration = 6.0

    def _listen_clean(self, hint_lang: Optional[str]) -> dict:
        """Waits briefly after speaker playback ends, listens, and falls back to typing if silent."""
        time.sleep(0.6)
        res = self.pipeline.listen(hint_lang=hint_lang)
        print(f"   -> Heard [{res['language']}]: '{res['text']}'")
        if not res["text"]:
            typed = input("   [Mic silent - type answer or press Enter to retry]: ").strip()
            if typed:
                lang = self.pipeline.detect_language(typed)
                return {"text": typed, "language": lang}
        return res

    def _match_subject(self, text: str) -> Optional[str]:
        t = text.lower().strip()
        if not t:
            return None
        if any(k in t for k in ["إنجليزي", "انجليزي", "انجلش", "english", "لغة", "لغه"]):
            return "English"
        if any(k in t for k in ["علوم", "ساينس", "science", "العلوم"]):
            return "Science"
        if any(k in t for k in ["حاسب", "حاسبية", "حاسوبية", "اساسيات", "أساسيات", "كمبيوتر", "تكنولوجيا", "ict", "computer"]):
            return "ICT"
        return None

    def _match_grade(self, text: str) -> Optional[str]:
        t = text.lower().strip()
        if not t:
            return None
        if any(k in t for k in ["رابع", "رابعة", "رابعه", "اربعة", "أربعة", "4", "four", "fourth", "prim4"]):
            return "Prim4_TR1"
        if any(k in t for k in ["خامس", "خامسة", "خامسه", "خمسة", "5", "five", "fifth", "prim5"]):
            return "Prim5_TR1"
        return None

    def run(self, initial_lang: str = "ar") -> Dict[str, str]:
        # Step 1: Welcome & Subject selection
        welcome_path = f"ai_voice/assets/welcome_{initial_lang}.mp3"
        if os.path.exists(welcome_path):
            self.pipeline.play_audio(welcome_path)
        else:
            msg = (
                "أهلاً بِكَ يا بَطَل في تَطبيقِ وُصول! ماذا تُحِبُّ أن نَتَعَلَّمَ اليَوم؟ اللُّغَةَ الإنجليزِيَّة، أمِ العُلوم، أم أساسِيّاتِ الحاسِبِ الآلِي؟"
                if initial_lang == "ar"
                else "Welcome to Wusool! What would you like to learn today? English, Science, or ICT?"
            )
            self.pipeline.speak(msg, lang=initial_lang, output_filename="step1_welcome.mp3")

        subject = None
        detected_lang = initial_lang
        for attempt in range(3):
            res = self._listen_clean(hint_lang=detected_lang)
            if res["text"]:
                detected_lang = res["language"]
            subject = self._match_subject(res["text"])
            if subject:
                break
            if attempt < 2:
                retry_msg = (
                    "لَم أَفهَمِ المادَّةَ يا بَطَل، قُل: العُلوم، أَو الإنجليزِيَّة، أَو الحاسِب."
                    if detected_lang == "ar"
                    else "I didn't catch the subject. Please say English, Science, or ICT."
                )
                self.pipeline.speak(retry_msg, lang=detected_lang, output_filename="retry_subject.mp3")

        if not subject:
            subject = "Science"  # Safe default if mic failed after 3 tries

        # Step 2: Grade selection
        grade_prompt = (
            "مُمتاز! وفي أَيِّ صَفٍّ دِراسِيٍّ أَنتَ؟ الصَّفُّ الرّابِعُ أَمِ الصَّفُّ الخامِسُ الابتِدائِي؟"
            if detected_lang == "ar"
            else "Great choice! Which grade are you in? Primary 4 or Primary 5?"
        )
        self.pipeline.speak(grade_prompt, lang=detected_lang, output_filename="step2_grade.mp3")

        grade = None
        for attempt in range(3):
            res = self._listen_clean(hint_lang=detected_lang)
            grade = self._match_grade(res["text"])
            if grade:
                break
            if attempt < 2:
                retry_grade = (
                    "مِن فَضلِكَ قُل: الصَّفُّ الرّابِع، أَو الصَّفُّ الخامِس."
                    if detected_lang == "ar"
                    else "Please say Primary 4 or Primary 5."
                )
                self.pipeline.speak(retry_grade, lang=detected_lang, output_filename="retry_grade.mp3")

        if not grade:
            grade = "Prim4_TR1"  # Safe default

        # Step 3: Lesson / Topic query (allow English lesson names when subject is English)
        topic_prompt = (
            "رائِع! ما اسمُ الدَّرسِ أَوِ المَوضوعِ الَّذي تُريدُ أَن نَشرَحَهُ الآن؟"
            if detected_lang == "ar"
            else "Awesome! What is the name of the lesson or topic you want to learn now?"
        )
        self.pipeline.speak(topic_prompt, lang=detected_lang, output_filename="step3_topic.mp3")

        topic_hint = None if subject == "English" else detected_lang
        topic_res = self._listen_clean(hint_lang=topic_hint)
        lesson_query = topic_res["text"] or ("Lesson 1" if subject == "English" else "الدرس الأول")
        confirm_lang = topic_res["language"] if topic_res["text"] else detected_lang

        dataset_key = (
            f"English_{grade}"
            if subject == "English"
            else f"{subject}_ARABIC_{grade}"
        )

        confirm_msg = (
            f"حَسَناً يا بَطَل! سَنَبدَأُ الآنَ في {lesson_query}. استَعِد!"
            if confirm_lang == "ar"
            else f"Got it! Let's start learning about {lesson_query}. Get ready!"
        )
        self.pipeline.speak(confirm_msg, lang=confirm_lang, output_filename="step4_confirm.mp3")

        session_payload = {
            "language": confirm_lang,
            "subject": subject,
            "grade": grade,
            "dataset_folder": dataset_key,
            "lesson_query": lesson_query,
        }
        print("\n[Onboarding Complete] Payload for RAG/Backend:", session_payload)
        return session_payload


if __name__ == "__main__":
    onboarding = VoiceOnboarding()
    onboarding.run(initial_lang="ar")