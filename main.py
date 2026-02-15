from __future__ import annotations

import os
import queue
import re
import shutil
import subprocess
import threading
import time
import webbrowser
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import customtkinter as ctk
import numpy as np
import requests
import sounddevice as sd
from faster_whisper import WhisperModel
try:
    import speech_recognition as sr
except Exception:  # pragma: no cover
    sr = None

try:
    import pyttsx3
except Exception:  # pragma: no cover
    pyttsx3 = None

try:
    from rapidfuzz import fuzz, process
except Exception:  # pragma: no cover
    fuzz = None
    process = None


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")


APP_BG = "#0B0F1A"
CARD_BG = "#111A2B"
CARD_BORDER = "#2A4469"
TEXT_PRIMARY = "#E9F1FF"
TEXT_MUTED = "#8DA5C7"
ACCENT_BLUE = "#39B4FF"
ACCENT_GLOW = "#70D4FF"
LISTEN_RED = "#FF5A66"


@dataclass(slots=True)
class VoiceConfig:
    model_size: str = os.getenv("JARVIS_WHISPER_MODEL", "small")
    device: str = os.getenv("JARVIS_WHISPER_DEVICE", "cpu")
    compute_type: str = os.getenv("JARVIS_WHISPER_COMPUTE_TYPE", "int8")
    language: str = os.getenv("JARVIS_LANGUAGE", "en")
    chunk_size: int = 1024
    speech_threshold_multiplier: float = 1.16
    silence_timeout_seconds: float = 1.5
    no_speech_timeout_seconds: float = 9.0
    partial_interval_seconds: float = 0.7
    max_record_seconds: float = 20.0
    input_device_index: int | None = (
        int(os.getenv("JARVIS_INPUT_DEVICE_INDEX"))
        if os.getenv("JARVIS_INPUT_DEVICE_INDEX", "").strip()
        else None
    )


class TTSWorker:
    def __init__(self) -> None:
        self._queue: queue.Queue[str] = queue.Queue(maxsize=30)
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def speak(self, text: str) -> None:
        text = text.strip()
        if not text:
            return
        try:
            self._queue.put_nowait(text)
        except queue.Full:
            pass

    def shutdown(self) -> None:
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join(timeout=1.0)

    def _run(self) -> None:
        if pyttsx3 is None:
            return
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 178)
            engine.setProperty("volume", 0.96)
        except Exception:
            return

        while not self._stop_event.is_set():
            try:
                text = self._queue.get(timeout=0.15)
            except queue.Empty:
                continue
            for sentence in self._split_sentences(text):
                try:
                    engine.say(sentence)
                    engine.runAndWait()
                except Exception:
                    break
                time.sleep(0.08)

    @staticmethod
    def _split_sentences(text: str) -> list[str]:
        parts = [item.strip() for item in re.split(r"(?<=[,.!?;:])\s+", text) if item.strip()]
        return parts or [text]


class JarvisApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("JARVIS AI")
        self.geometry("420x680")
        self.resizable(False, False)
        self.configure(fg_color=APP_BG)

        self.voice_cfg = VoiceConfig()
        self.tts = TTSWorker()
        self.ui_queue: queue.Queue[tuple[str, Any]] = queue.Queue()

        self.listening = False
        self.model: WhisperModel | None = None
        self.model_ready = False
        self._loader_started = False
        self._pending_listen = False
        self._orb_phase = 0.0
        self._orb_strength = 0.16
        self._message_rows = 0

        self.status_var = ctk.StringVar(value="Tap to Listen")
        self.live_text_var = ctk.StringVar(value="")

        self._build_ui()
        self._start_model_loader()
        self._animate_orb()
        self._drain_ui_queue()

        self.add_message("assistant", "System online. I am listening when you are ready.")

    # ------------------------- UI -------------------------
    def _build_ui(self) -> None:
        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=14, pady=14)

        header = ctk.CTkFrame(container, fg_color="transparent")
        header.pack(fill="x", pady=(4, 8))

        title = ctk.CTkLabel(
            header,
            text="JARVIS",
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=35, weight="bold"),
        )
        title.pack(pady=(10, 0))

        subtitle = ctk.CTkLabel(
            header,
            text="Personal AI Assistant",
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(size=13),
        )
        subtitle.pack(pady=(1, 4))

        self.glass_card = ctk.CTkFrame(
            container,
            width=390,
            height=360,
            corner_radius=30,
            fg_color=CARD_BG,
            border_color=CARD_BORDER,
            border_width=1.2,
        )
        self.glass_card.pack(pady=(8, 10))
        self.glass_card.pack_propagate(False)

        self.orb_canvas = ctk.CTkCanvas(
            self.glass_card,
            width=240,
            height=190,
            bg=CARD_BG,
            highlightthickness=0,
            bd=0,
        )
        self.orb_canvas.pack(pady=(20, 10))

        self.live_text_label = ctk.CTkLabel(
            self.glass_card,
            textvariable=self.live_text_var,
            text_color="#CCDEFA",
            wraplength=320,
            justify="center",
            font=ctk.CTkFont(size=14, weight="normal"),
        )
        self.live_text_label.pack(pady=(8, 6))

        self.status_label = ctk.CTkLabel(
            container,
            textvariable=self.status_var,
            text_color="#A9C5EA",
            font=ctk.CTkFont(size=15, weight="bold"),
        )
        self.status_label.pack(pady=(2, 8))

        self.mic_button = ctk.CTkButton(
            container,
            text="🎤",
            width=74,
            height=74,
            corner_radius=37,
            fg_color=ACCENT_BLUE,
            hover_color="#1591EA",
            text_color="#071221",
            font=ctk.CTkFont(size=26, weight="bold"),
            command=self.toggle_listening,
        )
        self.mic_button.pack(pady=(2, 10))

        history_card = ctk.CTkFrame(
            container,
            fg_color="#0F182A",
            corner_radius=22,
            border_color="#304E77",
            border_width=1.2,
        )
        history_card.pack(fill="both", expand=True, pady=(6, 0))
        history_card.pack_propagate(False)

        self.history_frame = ctk.CTkScrollableFrame(
            history_card,
            fg_color="transparent",
            corner_radius=16,
            width=370,
            height=235,
            scrollbar_button_color="#244671",
            scrollbar_button_hover_color="#2F5E98",
        )
        self.history_frame.pack(fill="both", expand=True, padx=10, pady=10)
        self.history_frame.grid_columnconfigure(0, weight=1)

    def _draw_orb(self) -> None:
        self.orb_canvas.delete("all")
        cx, cy = 120, 95
        base = 34

        pulse = (np.sin(self._orb_phase) + 1) * 0.5
        dynamic = self._orb_strength * 24 + pulse * (6 if self.listening else 2)
        glow_radius = int(base + dynamic + 42)

        # Multi-layer glow for liquid-glass effect.
        for i, alpha in enumerate((0.10, 0.14, 0.18, 0.24), start=1):
            r = glow_radius - i * 8
            color = _blend_hex("#50A8FF", CARD_BG, alpha)
            self.orb_canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=color, outline="")

        ring_radius = int(base + dynamic + 7)
        ring_color = "#67CFFF" if self.listening else "#4FA7FF"
        self.orb_canvas.create_oval(
            cx - ring_radius,
            cy - ring_radius,
            cx + ring_radius,
            cy + ring_radius,
            outline=ring_color,
            width=2,
        )

        core_radius = int(base + dynamic * 0.35)
        self.orb_canvas.create_oval(
            cx - core_radius,
            cy - core_radius,
            cx + core_radius,
            cy + core_radius,
            fill="#39C5F7",
            outline="",
        )
        self.orb_canvas.create_oval(
            cx - core_radius + 8,
            cy - core_radius + 8,
            cx + core_radius - 8,
            cy + core_radius - 8,
            fill="#7A8DFF",
            outline="",
        )
        self.orb_canvas.create_oval(
            cx - 13,
            cy - 13,
            cx + 13,
            cy + 13,
            fill="#A8ECFF",
            outline="",
        )

    def _animate_orb(self) -> None:
        self._orb_phase += 0.13
        if not self.listening:
            self._orb_strength = max(0.14, self._orb_strength * 0.93)
        self._draw_orb()
        self.after(28, self._animate_orb)

    def add_message(self, role: str, text: str) -> None:
        bubble = ctk.CTkFrame(
            self.history_frame,
            corner_radius=16,
            fg_color="#2A3E63" if role == "user" else "#1D3858",
            border_width=1,
            border_color="#6AA3DE" if role == "user" else "#4F88C7",
        )
        label = ctk.CTkLabel(
            bubble,
            text=text,
            text_color=TEXT_PRIMARY,
            wraplength=250,
            justify="left",
            font=ctk.CTkFont(size=14),
        )
        label.pack(padx=12, pady=9)

        side = "e" if role == "user" else "w"
        pad = (80, 8) if role == "user" else (8, 80)
        bubble.grid(row=self._message_rows, column=0, sticky=side, padx=pad, pady=6)
        self._message_rows += 1

    # ------------------------- Voice -------------------------
    def _start_model_loader(self) -> None:
        if self._loader_started:
            return
        self._loader_started = True
        threading.Thread(target=self._load_model, daemon=True).start()

    def _load_model(self) -> None:
        try:
            self.ui_queue.put(("status", "Initializing voice engine..."))
            self.model = WhisperModel(
                self.voice_cfg.model_size,
                device=self.voice_cfg.device,
                compute_type=self.voice_cfg.compute_type,
            )
            self.model_ready = True
            self.ui_queue.put(("status", "Tap to Listen"))
            if self._pending_listen:
                self.ui_queue.put(("start_listening", None))
        except Exception as exc:
            self.ui_queue.put(("error", f"Voice model failed: {exc}"))

    def toggle_listening(self) -> None:
        if self.listening:
            self.listening = False
            self._set_idle_ui(clear_live=True)
            return

        if not self.model_ready:
            self._pending_listen = True
            self._start_model_loader()
            self.status_var.set("Loading voice engine...")
            self.live_text_var.set("Preparing microphone...")
            return

        self._pending_listen = False
        self.listening = True
        self.status_var.set("Listening...")
        self.live_text_var.set("Speak now...")
        self.mic_button.configure(fg_color=LISTEN_RED, hover_color="#D63A49")
        threading.Thread(target=self._listen_once, daemon=True).start()

    def _set_idle_ui(self, clear_live: bool = False) -> None:
        self.status_var.set("Tap to Listen")
        self.mic_button.configure(fg_color=ACCENT_BLUE, hover_color="#1591EA")
        if clear_live:
            self.live_text_var.set("")

    def _listen_once(self) -> None:
        if not self.model and sr is None:
            self.ui_queue.put(("error", "Voice engine not ready yet."))
            return

        audio_queue: queue.Queue[np.ndarray] = queue.Queue(maxsize=256)
        calibrate = []
        collected: list[np.ndarray] = []
        lead_in: deque[np.ndarray] = deque(maxlen=8)
        latest_partial = ""
        noise_floor = 0.008
        speech_started = False
        start_time = time.time()
        last_voice = time.time()
        last_partial = 0.0
        idle_since = time.time()

        device_index, sample_rate = self._resolve_stream_config()

        def callback(indata, frames, stream_time, status) -> None:
            if status:
                return
            try:
                audio_queue.put_nowait(np.copy(indata).reshape(-1))
            except queue.Full:
                pass

        try:
            with sd.InputStream(
                samplerate=sample_rate,
                channels=1,
                dtype="float32",
                blocksize=self.voice_cfg.chunk_size,
                device=device_index,
                callback=callback,
            ):
                while self.listening:
                    if time.time() - start_time > self.voice_cfg.max_record_seconds:
                        break
                    try:
                        chunk = audio_queue.get(timeout=0.12)
                    except queue.Empty:
                        if speech_started and (time.time() - last_voice) > self.voice_cfg.silence_timeout_seconds:
                            break
                        if (not speech_started) and (time.time() - idle_since) > self.voice_cfg.no_speech_timeout_seconds:
                            self.ui_queue.put(("not_hearing", None))
                            self.listening = False
                            return
                        continue

                    rms = float(np.sqrt(np.mean(np.square(chunk)))) if chunk.size else 0.0
                    self.ui_queue.put(("mic_level", min(1.0, rms * 10)))
                    lead_in.append(chunk)

                    if len(calibrate) < 16:
                        calibrate.append(chunk)
                        merged = np.concatenate(calibrate)
                        noise_floor = max(0.004, float(np.sqrt(np.mean(np.square(merged)))))
                        continue

                    threshold = noise_floor * self.voice_cfg.speech_threshold_multiplier
                    is_voice = rms > threshold

                    if is_voice:
                        last_voice = time.time()
                        idle_since = time.time()
                        if not speech_started:
                            speech_started = True
                            collected = list(lead_in)
                        collected.append(chunk)
                    elif speech_started:
                        collected.append(chunk)

                    if speech_started and (time.time() - last_partial) >= self.voice_cfg.partial_interval_seconds:
                        preview = np.concatenate(collected[-26:]) if collected else np.array([], dtype=np.float32)
                        partial = self._transcribe_audio(preview, sample_rate)
                        if partial:
                            latest_partial = partial
                            self.ui_queue.put(("partial", partial))
                        last_partial = time.time()

                    if speech_started and (time.time() - last_voice) > self.voice_cfg.silence_timeout_seconds:
                        break
        except Exception as exc:
            self.ui_queue.put(("error", f"Microphone error: {exc}"))
            self.listening = False
            return

        self.listening = False
        if not collected:
            self.ui_queue.put(("not_hearing", None))
            return

        merged = np.concatenate(collected).astype(np.float32)
        final_text = self._transcribe_audio(merged, sample_rate).strip() or latest_partial.strip()
        if latest_partial and self._is_actionable_text(latest_partial) and not self._is_actionable_text(final_text):
            final_text = latest_partial.strip()
        if not final_text:
            self.ui_queue.put(("not_hearing", None))
            return
        self.ui_queue.put(("final", final_text))

    def _resolve_stream_config(self) -> tuple[int | None, int]:
        device_index = self.voice_cfg.input_device_index
        sample_rate = 16_000
        try:
            devices = sd.query_devices()
            default_device = sd.default.device[0] if sd.default.device else None
            if device_index is None and isinstance(default_device, int) and default_device >= 0:
                device_index = default_device
            if device_index is not None and 0 <= device_index < len(devices):
                sample_rate = int(float(devices[device_index]["default_samplerate"]))
            return device_index, max(sample_rate, 16_000)
        except Exception:
            return device_index, 16_000

    def _transcribe_audio(self, audio: np.ndarray, source_rate: int) -> str:
        if audio.size == 0:
            return ""
        prepared = self._resample_to_16k(audio, source_rate)
        whisper_text = self._transcribe_with_whisper(prepared)
        if self._is_actionable_text(whisper_text):
            return whisper_text

        google_text = self._transcribe_with_google(prepared)
        if google_text:
            if not whisper_text:
                return google_text
            if self._is_actionable_text(google_text):
                return google_text
            if len(google_text) > len(whisper_text):
                return google_text
        return whisper_text

    def _transcribe_with_whisper(self, prepared_16k: np.ndarray) -> str:
        if self.model is None:
            return ""
        try:
            segments, _ = self.model.transcribe(
                audio=prepared_16k,
                language=self.voice_cfg.language,
                beam_size=2,
                best_of=2,
                temperature=0.0,
                vad_filter=True,
                condition_on_previous_text=False,
                without_timestamps=True,
            )
            return " ".join(segment.text.strip() for segment in segments if segment.text.strip()).strip()
        except Exception:
            return ""

    def _transcribe_with_google(self, prepared_16k: np.ndarray) -> str:
        if sr is None:
            return ""
        try:
            pcm = np.clip(prepared_16k, -1.0, 1.0)
            pcm16 = (pcm * 32767).astype(np.int16).tobytes()
            recognizer = sr.Recognizer()
            audio = sr.AudioData(pcm16, sample_rate=16_000, sample_width=2)
            text = recognizer.recognize_google(audio, language="en-IN")
            return text.strip()
        except Exception:
            return ""

    @staticmethod
    def _is_actionable_text(text: str) -> bool:
        if not text:
            return False
        value = text.lower().strip()
        keywords = (
            "open",
            "start",
            "launch",
            "weather",
            "temperature",
            "forecast",
            "youtube",
            "music",
            "spotify",
            "apple music",
            "browser",
            "downloads",
            "documents",
            "desktop",
            "folder",
        )
        return any(word in value for word in keywords)

    @staticmethod
    def _resample_to_16k(audio: np.ndarray, source_rate: int) -> np.ndarray:
        clipped = np.clip(audio, -1.0, 1.0).astype(np.float32)
        if source_rate == 16_000:
            return clipped
        duration = len(clipped) / float(source_rate)
        if duration <= 0:
            return clipped
        src_t = np.linspace(0.0, duration, num=len(clipped), endpoint=False)
        tgt_len = max(1, int(duration * 16_000))
        tgt_t = np.linspace(0.0, duration, num=tgt_len, endpoint=False)
        resampled = np.interp(tgt_t, src_t, clipped).astype(np.float32)
        return np.clip(resampled, -1.0, 1.0)

    # ------------------------- Command Handling -------------------------
    def _process_command(self, query: str) -> None:
        response = self._handle_query(query)
        self.ui_queue.put(("assistant", response))

    def _handle_query(self, query: str) -> str:
        text = self._normalize_query(query)
        if not text:
            return "I did not catch that clearly. Please say it again."

        if text in {"thanks", "thank you", "ok thank you"}:
            return "You're welcome."

        weather_city = self._extract_weather_city(text)
        if weather_city:
            return self._get_weather(weather_city)

        if "youtube" in text and any(token in text for token in ("open", "start", "launch", "play", "youtube")):
            webbrowser.open("https://www.youtube.com")
            return "Opening YouTube now."

        if any(token in text for token in ("apple music", "itunes")):
            if self._open_apple_music():
                return "Opening Apple Music now."
            webbrowser.open("https://music.apple.com/")
            return "Apple Music app is unavailable. Opening Apple Music in your browser."

        if any(token in text for token in ("open music", "start music", "open spotify", "play music", "music app")):
            if self._open_apple_music() or self._open_spotify():
                return "Opening music now."
            webbrowser.open("https://open.spotify.com")
            return "Music app is unavailable. Opening Spotify in your browser."

        if any(token in text for token in ("open", "start", "launch", "run")):
            return self._handle_open_query(text)

        return (
            "I can open apps, files, folders, websites, and weather updates. "
            "Try saying open Apple Music, open YouTube, or weather in Jaipur."
        )

    @staticmethod
    def _normalize_query(query: str) -> str:
        text = query.lower().strip()
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        text = re.sub(r"\b(?:jarvis|hey jarvis|hi jarvis|please)\b", " ", text)
        return " ".join(text.split())

    @staticmethod
    def _extract_weather_city(text: str) -> str | None:
        weather_words = ("weather", "temperature", "forecast", "climate")
        if not any(word in text for word in weather_words):
            return None

        match = re.search(r"\b(?:in|for|of|at)\s+([a-z ]{2,})$", text)
        if match:
            city = " ".join(match.group(1).split())
            return city if city else "jaipur"

        parts = text.split()
        if parts and parts[-1] not in weather_words:
            return parts[-1]
        return "jaipur"

    def _handle_open_query(self, text: str) -> str:
        target = self._extract_open_target(text)
        if not target:
            return "Tell me what you want to open."

        if target in {"apple music", "music"}:
            if self._open_apple_music() or self._open_spotify():
                return "Opening music now."
            webbrowser.open("https://music.apple.com/")
            return "Music app is unavailable. Opening Apple Music in your browser."

        folder_map = {
            "downloads": Path.home() / "Downloads",
            "documents": Path.home() / "Documents",
            "desktop": Path.home() / "Desktop",
            "music": Path.home() / "Music",
            "pictures": Path.home() / "Pictures",
            "videos": Path.home() / "Videos",
        }
        if target in folder_map:
            folder = folder_map[target]
            if folder.exists():
                os.startfile(str(folder))  # type: ignore[attr-defined]
                return f"Opening {target} folder."

        web_aliases = {
            "youtube": "https://www.youtube.com/new",
            "google": "https://www.google.com",
            "gmail": "https://mail.google.com",
            "wikipedia": "https://www.wikipedia.org",
        }
        if target in web_aliases:
            webbrowser.open(web_aliases[target])
            return f"Opening {target} now."

        if self._open_app(target):
            return f"Opening {target} now."

        file_hit = self._find_file(target)
        if file_hit:
            try:
                os.startfile(str(file_hit))  # type: ignore[attr-defined]
                return f"Opening {file_hit.name}."
            except Exception:
                return f"I found {file_hit.name} but failed to open it."

        return "That app or file is not installed yet."

    @staticmethod
    def _extract_open_target(text: str) -> str:
        match = re.search(r"\b(?:open|start|launch|run)\b(.+)", text)
        if not match:
            return ""
        target = match.group(1).strip()
        target = re.sub(
            r"\b(?:please|for me|the|my|app|application|browser|website|site|now)\b",
            " ",
            target,
        )
        target = re.sub(r"\s+", " ", target).strip()
        return target

    def _open_app(self, target: str) -> bool:
        app_aliases = {
            "chrome": ["chrome", "google chrome"],
            "edge": ["edge", "microsoft edge"],
            "firefox": ["firefox", "mozilla"],
            "notepad": ["notepad", "notes"],
            "calculator": ["calculator", "calc"],
            "paint": ["paint", "mspaint"],
            "cmd": ["cmd", "command prompt", "terminal"],
            "explorer": ["file explorer", "explorer", "files"],
            "vscode": ["vs code", "visual studio code", "code"],
            "spotify": ["spotify", "music"],
            "apple_music": ["apple music", "music app", "itunes", "apple songs"],
        }
        launch_map: dict[str, list[str]] = {
            "chrome": ["chrome.exe", "chrome"],
            "edge": ["msedge.exe", "msedge"],
            "firefox": ["firefox.exe", "firefox"],
            "notepad": ["notepad.exe", "notepad"],
            "calculator": ["calc.exe", "calc"],
            "paint": ["mspaint.exe"],
            "cmd": ["cmd.exe", "cmd"],
            "explorer": ["explorer.exe", "explorer"],
            "vscode": [
                "code.exe",
                "code",
                str(Path.home() / "AppData/Local/Programs/Microsoft VS Code/Code.exe"),
            ],
            "spotify": [
                str(Path.home() / "AppData/Roaming/Spotify/Spotify.exe"),
                "spotify.exe",
                "spotify",
            ],
            "apple_music": [
                "shell:AppsFolder\\AppleInc.AppleMusicWin_nzyj5cx40ttqa!App",
                str(Path.home() / "AppData/Local/Microsoft/WindowsApps/AppleMusic.exe"),
                "AppleMusic.exe",
                "music",
                "shell:AppsFolder\\AppleInc.iTunes_nzyj5cx40ttqa!App",
                "C:/Program Files/iTunes/iTunes.exe",
            ],
        }

        canonical = self._best_alias_match(target, app_aliases)
        if not canonical:
            return False
        for candidate in launch_map.get(canonical, []):
            if self._launch_candidate(candidate):
                return True
        return False

    def _open_apple_music(self) -> bool:
        for candidate in (
            "shell:AppsFolder\\AppleInc.AppleMusicWin_nzyj5cx40ttqa!App",
            str(Path.home() / "AppData/Local/Microsoft/WindowsApps/AppleMusic.exe"),
            str(Path.home() / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Apple Music.lnk"),
            "C:/ProgramData/Microsoft/Windows/Start Menu/Programs/Apple Music.lnk",
            "AppleMusic.exe",
            "shell:AppsFolder\\AppleInc.iTunes_nzyj5cx40ttqa!App",
            "C:/Program Files/iTunes/iTunes.exe",
        ):
            if self._launch_candidate(candidate):
                return True
        return False

    def _open_spotify(self) -> bool:
        for candidate in (
            str(Path.home() / "AppData/Roaming/Spotify/Spotify.exe"),
            "spotify.exe",
            "spotify",
        ):
            if self._launch_candidate(candidate):
                return True
        return False

    @staticmethod
    def _launch_candidate(candidate: str) -> bool:
        if candidate.lower().startswith("shell:"):
            try:
                subprocess.Popen(["explorer.exe", candidate], shell=False)
                return True
            except Exception:
                return False
        if candidate.lower().startswith(("http://", "https://")):
            webbrowser.open(candidate)
            return True
        path = Path(os.path.expandvars(candidate)).expanduser()
        if path.exists():
            try:
                os.startfile(str(path))  # type: ignore[attr-defined]
                return True
            except Exception:
                return False
        resolved = shutil.which(candidate)
        if resolved:
            try:
                subprocess.Popen([resolved], shell=False)
                return True
            except Exception:
                return False
        return False

    def _find_file(self, query: str) -> Path | None:
        roots = [Path.home() / "Desktop", Path.home() / "Documents", Path.home() / "Downloads"]
        files: list[Path] = []
        for root in roots:
            if not root.exists():
                continue
            for base, _, names in os.walk(root):
                for name in names:
                    files.append(Path(base) / name)
                    if len(files) > 12000:
                        break
                if len(files) > 12000:
                    break
        if not files:
            return None

        choices = [f.name.lower() for f in files]
        if process is not None and fuzz is not None:
            hit = process.extractOne(query.lower(), choices, scorer=fuzz.WRatio)
            if hit and hit[1] >= 77:
                idx = choices.index(hit[0])
                return files[idx]
            return None

        best = None
        best_score = 0
        for idx, choice in enumerate(choices):
            score = _simple_ratio(query.lower(), choice)
            if score > best_score:
                best = files[idx]
                best_score = score
        return best if best_score >= 77 else None

    def _get_weather(self, city: str) -> str:
        try:
            response = requests.get(f"https://wttr.in/{city}?format=j1", timeout=8)
            response.raise_for_status()
            data = response.json()
            current = data["current_condition"][0]
            temp = current["temp_C"]
            feels = current["FeelsLikeC"]
            desc = current["weatherDesc"][0]["value"]
            humidity = current["humidity"]
            return (
                f"Weather in {city.title()}: {temp} degree Celsius, {desc}. "
                f"Feels like {feels} degree and humidity is {humidity} percent."
            )
        except Exception:
            return f"I could not fetch weather for {city.title()} right now."

    @staticmethod
    def _extract_city(text: str) -> str:
        match = re.search(r"\b(?:in|of|for)\s+([a-zA-Z ]+)$", text)
        if match:
            return " ".join(match.group(1).split())
        words = text.split()
        if words and words[-1] not in {"weather", "temperature", "climate"}:
            return words[-1]
        return "jaipur"

    @staticmethod
    def _best_alias_match(target: str, aliases: dict[str, list[str]]) -> str | None:
        target = target.strip().lower()
        if not target:
            return None

        if process is not None and fuzz is not None:
            options = []
            reverse = {}
            for key, values in aliases.items():
                options.append(key)
                reverse[key] = key
                for value in values:
                    options.append(value)
                    reverse[value] = key
            hit = process.extractOne(target, options, scorer=fuzz.WRatio)
            if hit and hit[1] >= 66:
                return reverse[hit[0]]
            return None

        best = None
        best_score = 0
        for key, values in aliases.items():
            for value in [key] + values:
                score = _simple_ratio(target, value)
                if score > best_score:
                    best = key
                    best_score = score
        return best if best_score >= 66 else None

    # ------------------------- UI event queue -------------------------
    def _drain_ui_queue(self) -> None:
        while not self.ui_queue.empty():
            kind, payload = self.ui_queue.get_nowait()
            if kind == "status":
                self.status_var.set(str(payload))
            elif kind == "partial":
                self.live_text_var.set(str(payload))
            elif kind == "final":
                transcript = str(payload).strip()
                self.live_text_var.set(transcript)
                self.status_var.set("Processing...")
                self._orb_strength = 0.58
                self.add_message("user", transcript)
                threading.Thread(target=self._process_command, args=(transcript,), daemon=True).start()
                self._set_idle_ui(clear_live=False)
            elif kind == "assistant":
                text = str(payload)
                self.add_message("assistant", text)
                self.tts.speak(text)
                self.status_var.set("Tap to Listen")
            elif kind == "mic_level":
                self._orb_strength = 0.20 + float(payload) * 0.88
            elif kind == "not_hearing":
                self.live_text_var.set("Not hearing you clearly.")
                self.status_var.set("Not hearing you")
                self.add_message("assistant", "Not hearing you clearly. Please try again.")
                self.tts.speak("Not hearing you clearly. Please try again.")
                self._set_idle_ui(clear_live=False)
            elif kind == "error":
                self.add_message("assistant", str(payload))
                self.tts.speak("I encountered an error.")
                self.status_var.set("Error")
                self._set_idle_ui(clear_live=False)
            elif kind == "start_listening":
                if not self.listening:
                    self.toggle_listening()
        self.after(50, self._drain_ui_queue)

    def on_close(self) -> None:
        self.listening = False
        self.tts.shutdown()
        self.destroy()


def _simple_ratio(a: str, b: str) -> int:
    if not a or not b:
        return 0
    a_tokens = set(a.split())
    b_tokens = set(b.split())
    overlap = len(a_tokens & b_tokens)
    if overlap == 0:
        return 0
    score = int((2 * overlap / (len(a_tokens) + len(b_tokens))) * 100)
    return max(score, 0)


def _blend_hex(foreground: str, background: str, alpha: float) -> str:
    fg = foreground.lstrip("#")
    bg = background.lstrip("#")
    fr, fg_, fb = int(fg[0:2], 16), int(fg[2:4], 16), int(fg[4:6], 16)
    br, bg_, bb = int(bg[0:2], 16), int(bg[2:4], 16), int(bg[4:6], 16)
    a = max(0.0, min(1.0, alpha))
    rr = int(fr * a + br * (1.0 - a))
    rg = int(fg_ * a + bg_ * (1.0 - a))
    rb = int(fb * a + bb * (1.0 - a))
    return f"#{rr:02x}{rg:02x}{rb:02x}"


if __name__ == "__main__":
    app = JarvisApp()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()
