import os
import time
import numpy as np
import sounddevice as sd
from scipy.io import wavfile
from ai_voice.audio_utils.noise_filter import NoiseFilter


class AutoAudioRecorder:
    """
    Hands-free voice activity recorder for children.
    Waits for speech to start, records automatically, and stops after silence.
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        silence_threshold: float = 0.015,
        silence_duration: float = 1.8,
        max_duration: float = 15.0,
    ):
        self.sample_rate = sample_rate
        self.silence_threshold = silence_threshold
        self.silence_duration = silence_duration
        self.max_duration = max_duration
        self.noise_filter = NoiseFilter(sample_rate=sample_rate)

    def record(self, output_path: str = "temp_input.wav", apply_noise_filter: bool = True) -> str:
        print("Listening... (Speak now)")
        chunk_duration = 0.1  # 100ms chunks
        chunk_samples = int(self.sample_rate * chunk_duration)

        recorded_chunks = []
        speech_started = False
        silent_chunks = 0
        max_silent_chunks = int(self.silence_duration / chunk_duration)
        max_total_chunks = int(self.max_duration / chunk_duration)

        with sd.InputStream(samplerate=self.sample_rate, channels=1, dtype="float32") as stream:
            for _ in range(max_total_chunks):
                chunk, _ = stream.read(chunk_samples)
                rms = float(np.sqrt(np.mean(chunk ** 2)))

                if rms > self.silence_threshold:
                    if not speech_started:
                        print("Speech detected, recording...")
                        speech_started = True
                    silent_chunks = 0
                    recorded_chunks.append(chunk.copy())
                elif speech_started:
                    recorded_chunks.append(chunk.copy())
                    silent_chunks += 1
                    if silent_chunks >= max_silent_chunks:
                        print("Silence detected, stopping recording.")
                        break

        if not recorded_chunks:
            print("No speech detected.")
            return ""

        full_audio = np.concatenate(recorded_chunks, axis=0).flatten()

        if apply_noise_filter:
            processed_audio = self.noise_filter.clean_audio(full_audio, self.sample_rate)
        else:
            processed_audio = (full_audio * 32767).astype(np.int16)

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        wavfile.write(output_path, self.sample_rate, processed_audio)
        return output_path


if __name__ == "__main__":
    recorder = AutoAudioRecorder()
    saved_file = recorder.record("test_mic.wav")
    if saved_file:
        print(f"Saved cleaned recording to: {saved_file}")