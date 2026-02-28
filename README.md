<div align="center">

# 🤖 IN.N.O.V8 — JARVIS AI Assistant

**A powerful, offline-first voice command assistant for your Windows PC**
*Inspired by JARVIS — Just A Rather Very Intelligent System*

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![License](https://img.shields.io/badge/License-Unlicensed-red)](LICENSE)
[![Status](https://img.shields.io/badge/Status-Active-brightgreen)]()

</div>

---

## 🌟 What is IN.N.O.V8?

**IN.N.O.V8** is a **local, offline-first voice command AI assistant** that runs directly on your Windows computer — no cloud dependency, no always-on internet required. It listens to your voice, understands your intent, and takes action — just like Google Assistant or Alexa, but entirely on your machine.

> 💡 Internet is **only needed** for fetching real-time weather updates. All other features work fully offline.

---

## ✨ Features

| Feature | Description |
|---|---|
| 🎙️ **Voice Recognition** | Dual-engine transcription using **Faster-Whisper** (local AI) + **Google Speech** fallback |
| 🔊 **Text-to-Speech** | Natural voice responses using `pyttsx3` |
| 🌤️ **Weather Updates** | Real-time weather: temperature, feels-like, humidity & description *(needs internet)* |
| 🚀 **App Launcher** | Open Chrome, Edge, Firefox, Notepad, Calculator, Paint, VS Code, Spotify, Apple Music & more |
| 📂 **Folder Navigation** | Instantly open Downloads, Documents, Desktop, Music, Pictures, Videos |
| 🌐 **Web Shortcuts** | Open YouTube, Google, Gmail, Wikipedia via voice |
| 🔍 **Smart File Finder** | Fuzzy-search and open files across Desktop, Documents & Downloads |
| 🎨 **Modern UI** | Animated glowing orb with dark blue glass-card design using `customtkinter` |
| ⚡ **Real-time Partial Transcription** | See live transcription as you speak |
| 🧠 **Noise-Calibrated Listening** | Auto-adjusts to your microphone's ambient noise floor |

---

## 🖥️ UI Preview

The assistant features a sleek **dark-themed GUI** with:
- An **animated pulsing orb** that glows and reacts to your voice in real-time
- A **live transcription label** showing what you're saying as you speak
- A **scrollable chat history** with styled user & assistant message bubbles
- A **mic toggle button** that turns red while listening

---

## 🛠️ Tech Stack

| Library | Purpose |
|---|---|
| `customtkinter` | Modern dark-themed GUI framework |
| `faster-whisper` | Local offline AI speech-to-text (Whisper model) |
| `speech_recognition` | Google Speech API fallback transcription |
| `pyttsx3` | Offline text-to-speech engine |
| `sounddevice` | Microphone audio stream capture |
| `numpy` | Audio processing & resampling |
| `requests` | Weather API fetching via `wttr.in` |
| `rapidfuzz` | Fuzzy matching for app/file name resolution |

---

## 📁 Project Structure

```
IN.N.O.V8/
│
├── main.py              # 🧠 Core application — UI, voice engine, command handler
├── config.py            # 🔑 API key configuration
├── api.test.py          # 🧪 API testing utilities
├── list_mics.py         # 🎤 Lists available microphone devices
├── debug_numpy.py       # 🐛 NumPy debug utility
├── untitled.py          # 📝 Experimental / scratch module
├── jarvis.bat           # ▶️ Quick launcher batch script
├── run.bat              # ▶️ Full environment run script
├── list_mics.bat        # 🎤 List microphones via batch
├── jarvis_assistant/    # 📦 Assistant module directory
├── .vscode/             # ⚙️ VS Code workspace settings
└── error.log            # 📋 Runtime error log
```

---

## ⚙️ Environment Variables (Optional Tuning)

You can customize the voice engine behavior using environment variables:

| Variable | Default | Description |
|---|---|---|
| `JARVIS_WHISPER_MODEL` | `small` | Whisper model size (`tiny`, `base`, `small`, `medium`) |
| `JARVIS_WHISPER_DEVICE` | `cpu` | Compute device (`cpu` or `cuda`) |
| `JARVIS_WHISPER_COMPUTE_TYPE` | `int8` | Compute precision (`int8`, `float16`, etc.) |
| `JARVIS_LANGUAGE` | `en` | Speech recognition language |
| `JARVIS_INPUT_DEVICE_INDEX` | *(auto)* | Specific microphone device index |

---

## 📥 Installation

### Prerequisites
- **Python 3.10+**
- **Windows OS** (uses `os.startfile` and Windows app paths)
- A working **microphone**

### Step-by-step

1. **Clone the repository**
   ```bash
   git clone https://github.com/Piyush3558/IN.N.O.V8.git
   cd IN.N.O.V8
   ```

2. **Create & activate a virtual environment** *(recommended)*
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install customtkinter faster-whisper sounddevice numpy requests pyttsx3 SpeechRecognition rapidfuzz
   ```

4. **Configure API Key** *(optional — for extended features)*

   Open `config.py` and add your API key:
   ```python
   apikey = "YOUR_API_KEY_HERE"
   ```

5. **Check your microphone** *(optional)*
   ```bash
   python list_mics.py
   ```
   Note your microphone's index and set `JARVIS_INPUT_DEVICE_INDEX` if needed.

---

## 🚀 Running the Assistant

### Option 1: Python directly
```bash
python main.py
```

### Option 2: Batch launcher
```bash
jarvis.bat
```

### Option 3: Full environment launcher
```bash
run.bat
```

---

## 🎙️ Voice Command Examples

| You Say | JARVIS Does |
|---|---|
| "Open YouTube" | Opens YouTube in your default browser |
| "Open Chrome" | Launches Google Chrome |
| "Open VS Code" | Launches Visual Studio Code |
| "Open Downloads" | Opens your Downloads folder |
| "Open Spotify" | Launches Spotify |
| "Open Apple Music" | Launches Apple Music / iTunes |
| "Weather in Mumbai" | Fetches live weather for Mumbai |
| "Weather in Jaipur" | Fetches live weather for Jaipur |
| "Open Google" | Opens Google in browser |
| "Open Gmail" | Opens Gmail in browser |
| "Open Calculator" | Launches Windows Calculator |
| "Thank you" | JARVIS responds politely 😄 |

---

## ⚠️ Notes & Limitations

- 🪟 **Windows Only** — Uses `os.startfile()` and Windows-specific app paths (e.g., `AppData`, `.exe`)
- 🌐 **Weather requires internet** — Uses the free [wttr.in](https://wttr.in) API
- 🤫 **First launch is slower** — The Whisper model downloads & loads on first use
- 🎤 **Microphone required** — Ensure your mic is connected and set as default input device
- 🔑 **API Key in config.py** — Do not share or commit your real API key publicly

---

## 🤝 Contributing

Contributions are welcome! Here's how to get started:

1. Fork this repository
2. Create a feature branch: `git checkout -b feature/your-feature-name`
3. Commit your changes: `git commit -m "Add: your feature description"`
4. Push to your branch: `git push origin feature/your-feature-name`
5. Open a **Pull Request**

---

## 📄 License

This project is currently **unlicensed**. All rights reserved by [@Piyush3558](https://github.com/Piyush3558).
For usage, collaboration, or commercial inquiries — please open an issue or reach out directly.

---

<div align="center">

Made with ❤️ by [Piyush3558](https://github.com/Piyush3558)

*"Sometimes you gotta run before you can walk."* — Tony Stark

</div>
