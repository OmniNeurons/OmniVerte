# Omni Verte

A Windows desktop voice assistant. Press a hotkey, speak, and your words are
transcribed and pasted into whatever window you were working in — optionally
grammar-corrected, translated, or rewritten by an LLM along the way.

It lives in the system tray, transcribes locally (faster-whisper) or via the
cloud (OpenAI / Groq / Gemini), and has a small Qt/Fluent main window for
reviewing and re-processing what you dictated.

> **Platform:** Windows 10/11 only. It leans on Win32 APIs (global keyboard
> hooks, foreground-window focus, taskbar overlay, Credential Manager, mica
> backdrop). It will not run as-is on macOS/Linux.

---

<p align="center">
  <a href="https://github.com/OmniNeurons/OmniVerte/releases/latest">
    <img src="https://img.shields.io/github/v/release/OmniNeurons/OmniVerte?style=for-the-badge&logo=windows&label=Download%20for%20Windows&color=2ea043" alt="Download the latest release">
  </a>
</p>

<p align="center">
  <b><a href="https://github.com/OmniNeurons/OmniVerte/releases/latest/download/OmniVerte-Setup.exe">⬇️ Download the latest installer</a></b>
  &nbsp;·&nbsp;
  <a href="#download--install">install notes</a>
  &nbsp;·&nbsp;
  <a href="#usage">how to use</a>
</p>

<p align="center">
  <sub>Windows 10/11 · per-user install, no admin rights · no Python needed</sub>
</p>

---

<p align="center">
  <img src="docs/assets/demo.gif" alt="OmniVerte — speak, press F9, get formatted text" width="900">
</p>

---

## Features

- **Hotkey dictation with per-action keys.** Three independent global hotkeys,
  each captures speech and then applies a different transform:
  - `F9` — **Quick dictation**: the text is pasted the moment you stop
    talking, starting with a capital letter and with filler sounds ("um",
    "uh") removed. Optionally an AI pass fixes grammar and typos
    (Settings → Transcription → *Correct text with AI*, off by default —
    most useful with local Whisper).
  - `F10` — **Translate**: force-translate into your secondary language.
  - `F11` — **Custom style**: rewrite using the style you picked (casual,
    professional, or your own saved prompt).

  **Live recognition.** With a Gemini key, all three keys stream your speech
  to **Gemini 3.5 Transcribe Live** *while* you talk, so the text is ready
  about half a second after you stop (in a blind comparison on real
  dictations it made about three times fewer errors than ElevenLabs Scribe).
  Without a Gemini key, an ElevenLabs key streams through **Scribe v2
  Realtime** instead; with neither, the take goes through the backend chain
  below. If a live session fails, the recorded audio is replayed through the
  backend chain — a failure costs time, never your words.

  The transform is decided by the key that **stops** the take, not the one
  that starts it — so you can begin dictating with `F9`, decide mid-sentence
  you'd rather have the result in your secondary language, and just press
  `F10` to finish.

  Keys are rebindable, and any action can be left without a key (clear its
  field) — an unused action then intercepts nothing. Catching a key that
  another action already holds moves it: the other action is left unbound.
  By default keys are *hard-captured* (swallowed so the
  focused app never sees the keypress); this can be switched to pass-through.
  A **mouse-button** activation mode is also available.

- **Four transcription backends.** Configure a priority order (default
  **OpenAI → Groq → Gemini → Local**); the first one with valid credentials
  becomes active at launch — so with no API keys the app runs fully offline on
  Local, and the moment you add a cloud key that backend takes over:
  - **Local** — [faster-whisper](https://github.com/SYSTRAN/faster-whisper) on
    CPU or CUDA (`tiny` … `large-v3`). Fully offline.
  - **OpenAI** — `gpt-transcribe` (default), `gpt-4o-mini-transcribe`,
    `gpt-4o-transcribe` (OpenAI retires both on 2027-02-26), `whisper-1`.
  - **Groq** — `whisper-large-v3-turbo`, `whisper-large-v3`, `distil-whisper-large-v3-en`.
  - **Gemini** — `gemini-3.5-transcribe` (Google's dedicated ASR model with
    first-class custom-vocabulary biasing; the corporate glossary rides it
    natively).

  Cloud backends have a per-request timeout and **sticky failover**: if the
  active cloud provider stalls, it transparently switches to the next one for
  the rest of the session.

- **AI text operations** (via OpenAI `gpt-4o-mini`), from the main window:
  - **Translate** — auto-detects direction between your two configured languages
    (a one-click **Swap** on the Languages settings page flips the pair).
  - **Fix grammar**, **Casual**, **Professional**, and a **Custom** rewrite style.

  Each call has a per-attempt wall-clock watchdog with retries on top of the
  SDK timeout — a hung socket can't freeze the UI; the abandoned call is
  dropped and the next attempt fires immediately. The deadline scales with the
  input length, so a long passage that legitimately takes many seconds isn't
  mistaken for a hang.

- **Main window** (Qt + Fluent, light/dark theme): side-by-side *Latest
  transcription* and *AI result* cards, a translate pill, the rewrite buttons,
  and an **Activity Feed** of the latest 20 results. Its search button opens
  the full history: text search, type and period filters, and a per-day
  volume chart (Pro; on Free the window shows the current session with the
  filters locked).

- **Multilingual UI.** The whole interface — main window, settings, onboarding,
  *and* the (non-Qt) tray menu — is translated into all **8 supported
  languages**: English, Русский, Español, Français, Deutsch, Italiano, 简体中文,
  and 日本語. Switch it live from **Settings → General** with no restart; by
  default it follows your Windows display language. (This is independent of your
  *transcription* language pair — you can run a Russian UI while dictating in
  English.)

- **Status everywhere** — a tray icon dot and a Windows taskbar overlay reflect
  *idle / recording / processing*, and a floating on-screen **pill** shows a live
  equalizer of your microphone level while recording. If the mic goes silent (a
  dead or switched-away device), the pill flips to a red **"No signal"** state —
  so a mute mic can no longer masquerade as a hang.

- **Quality-of-life** — known-hallucination filtering on silence/noise, a
  double-tap gesture to pop the main window, a 10-minute recording safety
  auto-stop, and single-instance enforcement via a Windows mutex.

- **Microphone prep** — pick the input device in **Settings → Transcription**,
  and optional **Light** audio enhance (on by default): a gentle high-pass and
  level boost before the ASR model hears the clip. Turn enhance **Off** to send
  raw capture.

![Omni Verte main window](docs/assets/main_screenshot.jpg)

---

## Requirements

- **Windows 10/11** and **Python 3.10–3.13** (3.14 is not supported yet — see
  [Install from source](#install-from-source)).
- A microphone.
- *(Optional)* An **OpenAI** API key — required for any AI text operation
  (grammar/translate/rewrite) and for the OpenAI transcription backend.
- *(Optional)* A **Groq** API key — only for the Groq transcription backend.
- *(Optional, recommended)* A **Gemini** API key ([Google AI Studio](https://aistudio.google.com/apikey)) —
  for live recognition on the dictation, translate and custom-style keys, and
  for the Gemini transcription backend.
- *(Optional)* An **ElevenLabs** API key ([ElevenLabs](https://elevenlabs.io/app/settings/api-keys)) —
  live recognition when there is no Gemini key. The app calls a
  single endpoint (`/v1/speech-to-text/realtime`), so create a **restricted**
  key with only **Speech to Text** enabled and every other permission (Text to
  Speech, Voices, Models, History, Dubbing, Agents, User/Workspace, …) off. An
  optional monthly limit on the key caps spend. A key missing Speech to Text
  fails with an auth error: the app shows a key toast and still transcribes the
  take through the normal backend chain.
- *(Optional)* An NVIDIA GPU with CUDA for fast local transcription. CUDA is
  detected via CTranslate2 (faster-whisper's backend); **torch is not required**.
- Some setups need the app to run **as administrator** for global keyboard
  hooks to work reliably.

---

## Download & install

The easiest way — no Python, no building:

1. Go to the [**Releases**](https://github.com/OmniNeurons/OmniVerte/releases/latest) page.
2. Download `OmniVerte-Setup-<version>.exe`.
3. Run it. It installs per-user (no admin rights needed) and offers to start
   Omni Verte on sign-in.

Prefer no installer? Each release also ships a `…-portable.zip` — unzip it
anywhere and run `OmniVerte.exe`.

> **SmartScreen warning.** The installer isn't code-signed (an EV certificate
> costs money), so Windows may show *"Windows protected your PC"* on first run.
> Click **More info → Run anyway**. This is expected for free, open-source apps.

## Install from source

Use **Python 3.10–3.13**. The pinned dependencies (e.g. `scipy`) have no
prebuilt wheels for Python 3.14, so on 3.14 `pip` tries to compile them from
source and fails with `Unknown compiler(s)`. Check what you have with `py -0`;
if 3.14 is your only Python, add 3.13 with `py install 3.13` (or
`winget install Python.Python.3.13`).

```powershell
git clone https://github.com/OmniNeurons/OmniVerte.git
cd OmniVerte

py -3.13 -m venv env        # any installed 3.10–3.13
env\Scripts\activate

pip install -r requirements.txt
python OmniVerte.py
```

If PowerShell refuses to activate the environment with *"running scripts is
disabled on this system"*, allow scripts for your user once and retry:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

**Contributing?** Install the dev tools and enable the git hooks — a
[gitleaks](https://github.com/gitleaks/gitleaks) pre-commit hook blocks any
commit that contains a secret (the same scan runs in CI over the full history):

```bash
pip install -r requirements-dev.txt
pre-commit install
pytest
```

On **first launch** an onboarding window walks you through choosing a
transcription backend, entering API keys (if any), and picking your hotkeys and
language pair. It opens straight on the **Transcription** page with the API-key
fields highlighted, and nudges you toward the **Languages** tab to confirm your
language pair. All four keys (OpenAI, Groq, Gemini, ElevenLabs) sit in one
**API keys** card; each has a line saying what it is for, and the two that do
live recognition (Gemini, ElevenLabs) are marked ⚡. Leaving the keys empty is
fine — the app simply runs on the offline Local backend. After setup it starts
straight into the tray.

---

## Configuration & data

- **Settings** are stored in `%APPDATA%\OmniVerte\config.env` and edited
  from the in-app **Settings** window (tray → *Settings…* or the main-window
  gear). No app restart needed — changes apply live.
- **API keys are secrets** and are stored in the **Windows Credential Manager**
  (via [`keyring`](https://github.com/jaraco/keyring), DPAPI-protected) under
  the service name `OmniVerte` — **never** written to a file in the repo.
- **Logs** go to `%APPDATA%\OmniVerte\OmniVerte.log`.
- **History** (Pro) is stored in `%APPDATA%\OmniVerte\history.db`, each
  entry's text encrypted with AES-GCM; the key lives in the Credential
  Manager. It never leaves your machine. Retention and "Clear history" are
  in **Settings → History**; on Free history stays in memory.
- **Audio** is buffered to short-lived WAV files in your OS temp directory while
  transcribing, then overwritten on the next take. With a cloud backend, that
  audio is sent to OpenAI/Groq/Gemini for transcription; with the local backend
  it never leaves your machine. With a Gemini (or ElevenLabs) key, the
  dictation, translate and custom-style keys stream audio to Gemini (or
  ElevenLabs) while you speak.

---

## Corporate glossary

Teach the app your company-specific vocabulary — own names, counterparties,
services/terms, and an explicit *heard → canonical* fix-up map — so words like
`MasterDrive` or `Z-tuning` are recognised and written the way you want. It's
**off by default**; with an empty or disabled glossary the app behaves exactly
as before.

It works on three independently-toggleable layers, all fed from one list:

1. **ASR bias** — nudges the speech recogniser toward your terms (cloud `prompt`,
   local `hotwords`, Gemini's native `custom_vocabulary` — live recognition
   takes up to 100 terms on Gemini, 50 terms of up to 20 characters on
   ElevenLabs; the Glossary page warns about the ones left out).
2. **LLM correction** — adds your terms to the prompt of dictation's AI
   correction, and (separately toggleable) to translate/rewrite.
3. **Fuzzy replace** — deterministically snaps near-miss words to the canonical
   form in dictation.

Edit it in **Settings → Glossary**. One-click **profession packs** (Legal,
Medical, Finance, Sales — in every UI language) seed domain vocabulary into
the editors, where they become ordinary lines you can trim or extend. CJK terms
(Chinese/Japanese) are matched correctly, without spurious word boundaries.

The lists are stored in `%APPDATA%\OmniVerte\glossary.json`; you can also
hand-edit that file and validate/preview it from the CLI:

```bash
python -m services.glossary --check                  # validate the file
python -m services.glossary --preview "зет тюнинг"   # dry-run the replacements
```

> **Privacy:** `glossary.json` is plain, unencrypted text. When the ASR-bias or
> LLM layers are enabled, your terms are sent to the cloud provider
> (OpenAI/Groq/Gemini) as part of the request. On the local Whisper backend they
> never leave your machine.

---

## Free vs Pro

Omni Verte runs **free, fully offline, with nothing to activate** — the core
dictate → transcribe → paste loop, all four backends, live recognition, the AI text operations,
and the multilingual UI are all in the Free tier. A few power features are gated
to **Pro**:

- The **corporate glossary** and its profession packs (Free gets a 5-term taste).
- **Authoring** custom rewrite styles (Free uses the bundled templates).
- **Unlimited** saved style presets.
- **History kept between sessions** — encrypted on your computer, 30 days by
  default, up to a year — with search and filters. Free keeps the last 15
  entries of the current session only.
- Signed updates and priority support.

Entitlement is **capability-based and fail-closed**: the app reads it once at
startup with *no network call*, so it always launches — offline or unactivated
it simply defaults to Free and never crashes. Activate Pro by pasting your
license key on **Settings → License**; the app exchanges it for a signed token
(stored in the Windows Credential Manager, never in a file), unlocks the gated
features immediately without a restart, and re-validates it quietly in the
background. Losing network keeps your cached entitlement; only an explicit
server revocation drops you back to Free.

> Checkout is external for now — the License page's "Get a license" link opens
> the landing page. Testers can force Pro locally with `OMNIVERTE_DEV_TIER=pro`.

---

## Usage

1. **Dictate** — press any action hotkey (`F9`/`F10`/`F11` by default) to
   start. Press *any* of them again to stop; the key you press to stop decides
   how the text is processed (e.g. start with `F9`, finish with `F10` to get
   the translation instead of plain dictation). The result is pasted into
   the window that had focus when you started.
2. **Translate / rewrite** — open the main window (double-tap the hotkey, or
   tray → *Show window*), then use the Translate pill or the
   Fix/Casual/Professional/Custom buttons on the latest transcription.
3. **Change settings** — tray → *Settings…* for backends, models, hotkeys,
   languages, and the custom rewrite prompt. Quick toggles also live directly
   in the tray menu.

---

## Building a standalone executable

```bash
pip install pyinstaller
pyinstaller OmniVerte.spec
# → dist/OmniVerte/OmniVerte.exe   (onedir bundle)
```

To build the full installer locally you also need
[Inno Setup 6](https://jrsoftware.org/isdl.php), then:

```powershell
pwsh scripts\build.ps1
# → dist\installer\OmniVerte-Setup-<version>.exe
```

### Autostart on Windows

The installer offers a "Start automatically when I sign in" option. Manually,
create a shortcut to `OmniVerte.exe` and drop it into the Startup folder
(`Win+R` → `shell:startup`).

## Releasing (maintainers)

Builds are published to [GitHub Releases](https://github.com/OmniNeurons/OmniVerte/releases)
by CI — binaries are never committed to git.

1. Bump the version in the `VERSION` file (and `CHANGELOG.md`).
2. Commit: `git commit -am "chore: bump version to X.Y.Z"`.
3. Tag and push: `git tag vX.Y.Z && git push origin main vX.Y.Z`.

The [`release` workflow](.github/workflows/release.yml) runs on the tag: it
verifies the tag matches `VERSION`, builds the executable and installer on a
Windows runner, and attaches them to a new Release.

---

## Project layout

```
OmniVerte.py              # entry point: mutex, logging, Qt loop, wiring
services/
  audio_writer.py         # recording, streaming transcription, backends, hotkeys, paste
  gemini_live.py          # live recognition: Gemini 3.5 Transcribe Live (WebSocket)
  elevenlabs_realtime.py  # live recognition: ElevenLabs Scribe v2 Realtime (WebSocket)
  gemini_transcribe.py    # Gemini batch transcription backend
  glossary.py             # corporate glossary: ASR bias, LLM block, fuzzy replace
  history_store.py        # encrypted SQLite history (Pro), no Qt
  audio_prep.py           # light audio prep + input-device helpers
  api_errors.py           # provider errors -> user-facing toasts
  config_store.py         # settings (config.env) + secrets (keyring) + migrations
  text_operations.py      # OpenAI translate / fix / rewrite helpers
  transcription_models.py # model-name constants (import-light)
  ui_bridge.py            # Qt signal bus between worker threads and the GUI
  win_utils.py            # small Win32 helpers
tray_preparing/
  tray_placing.py         # system tray icon + dynamic menu
ui/
  main_window.py          # Fluent main window
  settings_window.py      # settings / onboarding window
  settings_pages/         # individual settings pages (General, Transcription,
                          #   Languages, Glossary, Custom style, History,
                          #   License, About)
  history_manager.py      # history facade: Free in memory, Pro on disk
  history_dialog.py       # history window: search, filters, volume chart
  rec_indicator.py        # floating live-mic pill / status indicator
  taskbar_overlay.py      # Win32 taskbar overlay icon
  style.py                # theme palettes + QSS
  icons.py                # custom header glyphs (add-term)
i18n/                     # UI string catalog, one module per language (8 locales)
licensing/                # capability-based Free/Pro gating + online activation
```

---

## License

Omni Verte is **source-available** (not OSI "open source") under the
[Elastic License 2.0](LICENSE).

Copyright (c) 2026 OmniNeurons (Arsenii Bandurin). See [NOTICE](NOTICE).

In plain words — this is an informal summary; the [LICENSE](LICENSE) text is
what actually governs your use:

- ✅ You can use, copy, modify, and redistribute it, including for your own work
  and inside your organisation.
- 🚫 You may **not** offer it to third parties as a hosted or managed service.
- 🚫 You may **not** move, disable, or circumvent the license-key functionality.
- 🚫 You may **not** remove the licensing, copyright, or other notices.

Bundled third-party components keep their own licenses (PySide6 is LGPL-3.0,
faster-whisper is MIT, etc.) — see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Stay updated & contact

- **New versions** — every release is published on the
  [Releases](https://github.com/OmniNeurons/OmniVerte/releases) page. To be
  notified automatically, click **Watch → Custom → Releases** at the top of the
  repository (or just **Star** it to bookmark the project).
- **Check your version** — open the app's **Settings → About** page; it shows the
  installed version. Compare it against
  [the latest release](https://github.com/OmniNeurons/OmniVerte/releases/latest).
- **Questions, bugs, or suggestions** — open a
  [GitHub issue](https://github.com/OmniNeurons/OmniVerte/issues). This is the
  best way to reach the author.
