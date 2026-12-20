# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/), and the project follows
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.1.43] - 2026-12-20

### Fixed
- Clicking the OmniVerte button pinned to the taskbar (or the Start-menu
  shortcut) now opens the app window when the app is running in the tray.
  Before, the click did nothing after you closed the window, and you had to
  double-click the tray icon to get it back.

## [1.1.42] - 2026-12-15

### Fixed
- Dictation no longer freezes when you press the hotkey again while the
  previous text is still being pasted. The new recording used to lose its
  text and the indicator stayed on "processing" until the app was
  restarted. Now both takes are pasted, and you can dictate phrase after
  phrase without waiting.
- Pressing the hotkey right after stopping no longer throws away the text
  of the take that was still being finished — it is pasted as usual.
- If the internet drops in the middle of a dictation, the app no longer
  hangs waiting to send audio: after 5 seconds it gives up on the live
  connection and transcribes the recording the usual way.

## [1.1.41] - 2026-12-06

### Fixed
- Translating, fixing or rewriting a long text (over ~4,000 characters) timed
  out after 30 seconds and failed on every attempt. Each request now gets a
  time limit sized to the text, and the text is still sent in one piece so no
  context is lost.
- A long text no longer runs into the reply length limit and gets processed
  twice: the reply budget is sized to the text from the start.

### Added
- While a long text is being processed, the Result card says roughly how many
  seconds it will take, so a long wait doesn't look like a hang.

## [1.1.40] - 2026-12-01

### Fixed
- Dictation (F9) no longer drops the last word when you stop right as you
  finish speaking: it keeps listening for 0.3 s after the key press before
  it closes the take. You no longer have to pause before pressing stop.

### Changed
- Glossary: the IT profession pack is gone. The recogniser already writes
  development vocabulary correctly (commit, deploy, Kubernetes, merge
  request…), and a list of it only pulled similar-sounding words toward
  itself. The Russian packs also drop everyday words the recogniser knows
  on its own (МРТ, УЗИ, ИНН, НДС, CRM, KPI and others). Terms you already
  imported stay in your glossary — remove them in Settings → Glossary if
  they get in the way.
- The log now records, for every dictation, how long each step took
  (connecting, sending audio, the server's answer), so a slow take can be
  traced to the network or to the provider.

## [1.1.39] - 2026-11-18

### Added
- Settings → Transcription: a "Check" button next to every API key. It tells
  you whether the key is accepted and whether the account still has balance,
  before you find out in the middle of a dictation. It works on a key you
  have just typed, before saving.

### Fixed
- A wrong Gemini key is now reported as "key rejected" instead of
  "unexpected error".
- The Settings window opened shifted down and to the right of the main
  window, and at its smallest size. It now opens centred over the main
  window at full size, and never taller than the screen.

### Changed
- Settings → Transcription: all four API keys (OpenAI, Groq, Gemini,
  ElevenLabs) now sit in one "API keys" card, each with a line saying what it
  is for, and the two that do live recognition are marked ⚡. The separate
  "Live recognition" card, which named two engines but held only the
  ElevenLabs key, is gone.
- Recording now starts the moment you press the hotkey, not when you
  release it — the first word is less likely to be cut off on slower
  computers.
- The microphone is now prepared in advance (but not listening) between
  dictations, so recording begins about three times sooner after the hotkey.
  The Windows "microphone in use" indicator stays off until you actually
  record.
- The indicator switches to "recording" only once the microphone is really
  capturing, so it is an honest "speak now" signal.
- Provider problems (credits ran out, key rejected, no connection) are now
  shown in yellow in the floating indicator for 5 seconds instead of a
  Windows notification. The notification is still used when the indicator
  is hidden.
- When your main transcription provider fails and another one takes over,
  the indicator now says so, and keeps an expanded yellow "unavailable —
  using …" line while you record until the main provider is back.
- Quick dictation no longer retries a live engine whose credits ran out or
  whose key was rejected; it goes straight to the working one until you
  restart or save settings.

## [1.1.38] - 2026-11-16

### Changed
- History window: the per-day volume chart now has a scale on the left
  that follows your busiest day, and dates along the bottom (the 1st, 10th
  and 20th of each month).
- Clicking a day in the chart folds the chart away and shows that day's
  entries; "Show whole period" brings it back.
- The history window no longer repeats its title inside the window.

## [1.1.37] - 2026-11-15

### Added
- Pro: history is now saved between sessions, encrypted on your computer,
  for 30 days by default — up to a year (Settings → History). It stays on
  your machine: nothing is sent anywhere, and the encryption key is kept in
  Windows Credential Manager.
- A search button on the History block opens the full history: text
  search, filter by type and period, and a per-day volume chart. Click an
  entry to load it back into the window. On Free the window shows the
  current session with the search and filters locked.
- "Clear history" in Settings → History and in the history window deletes
  every entry and the encryption key, on any plan.

### Changed
- Free keeps the last 15 entries of the current session (up to 1,500
  characters). The main window shows the latest 20 entries.
- Results of the translate and custom-style hotkeys are now labelled as
  translations and rewrites in the history, not as transcriptions.
- "Get a license" and the Pro tags now open the purchase page on
  omniverte.ai in your interface language, with checkout ready.
- Glossary: inflected forms of a term are no longer "corrected" back to the
  dictionary form ("два коммита" stays as said), and a replaced word at the
  start of a sentence keeps its capital letter. The Russian IT pack drops
  "бэклог", which the recogniser already knows.

### Fixed
- Gemini Live: an unsupported-model error was reported as a rate limit.

## [1.1.36] - 2026-11-13

### Added
- Quick dictation, translate and custom style now recognize speech live
  through Gemini 3.5 Transcribe Live while you talk, so the text is ready
  about half a second after you stop. It uses your Gemini key; without one,
  ElevenLabs is used if its key is set, otherwise the regular backends. In
  a blind comparison on real dictations it made about three times fewer
  errors than ElevenLabs.
- Settings → Transcription → "Dictation text" → "Correct text with AI":
  an optional gpt-4o-mini pass over dictated text (grammar, typos, primary
  language). Off by default; most useful with local Whisper.

### Changed
- One dictation key: the separate "Transcribe + paste" action is gone, and
  quick dictation (`F9`) covers it. The mouse button starts dictation too.
  If you had a key of your own on the old action and dictation had none,
  dictation takes it over.
- Dictated text always starts with a capital letter, and filler sounds
  ("um", "uh", "äh", "euh") are removed whichever service recognized it.
- The Glossary page warns about the term limit of the live service you
  actually use (Gemini: 100 terms; ElevenLabs: 50 terms of up to 20
  characters).
- The default OpenAI transcription model is now `gpt-transcribe`; OpenAI
  retires the `gpt-4o-*-transcribe` models on 2027-02-26.
- A cleaner, lighter "Add term" icon in the window header.

## [1.1.35] - 2026-10-19

### Added
- Quick dictation can drop filler words and cut-off false starts
  ("um", "uh", half-spoken words). Settings → Transcription → Quick
  dictation → "Remove filler words"; on by default.

### Fixed
- Long dictations on the regular keys no longer repeat a word or phrase
  where two audio segments meet: the overlap check could be misled by a
  coincidental word match nearby and leave the duplicate in.

## [1.1.34] - 2026-10-19

### Added
- Quick dictation hotkey (`F9` by default): no AI pass, the raw transcript is
  pasted the moment you stop talking. With an ElevenLabs key (Settings →
  Transcription) speech streams live through Scribe v2 Realtime, so the text
  is ready almost instantly; without one, or if the live session fails, the
  take goes through the normal backend chain. A failed live session retries
  its connection once and, if the normal chain delivers, says so instead of
  reporting the speech as lost.
- Any hotkey action can now be left without a key — clear its field and that
  action intercepts nothing.
- The Glossary page warns when quick dictation would leave terms out
  (ElevenLabs takes at most 50 terms of up to 20 characters) and names them.

### Changed
- Default hotkeys: Transcribe moves to `F8`, quick dictation takes `F9`.
  Existing installs keep their keys; quick dictation gets a free key.
- Catching a key in Settings that another action already holds moves it to
  the new action instead of failing as a duplicate.
- Profession glossary packs (Legal, Medical, IT, Finance, Sales, all eight
  languages) now carry only vocabulary speech recognition gets wrong — jargon,
  rare terms, abbreviations, Latin tool names — not everyday words the
  recognizer already knows.
- Translate renders mixed text entirely in the other language of the pair,
  judged by its dominant language, instead of translating only the foreign
  words.

## [1.1.32] - 2026-09-25

### Added
- A header button between the license chip and the theme switch for adding a
  glossary term. Pro opens Settings on the Glossary term list, scrolled to the
  editor and ready to type. Without Pro the button explains that the shortcut
  and the larger glossary come with a license; the five Free terms stay
  available under Settings → Glossary.
- Google Gemini 3.5 Transcribe as a cloud transcription backend in the priority
  chain. Glossary terms go out as the API's own vocabulary list.

## [1.1.31] - 2026-08-26

### Added
- Rich text pasted into the main window (from a browser, Word, Slack, …) now
  keeps its formatting — bold, italic, headings, lists, tables, links —
  through Translate, Fix, and all rewrite styles. The result renders formatted
  in the Result card, and copying puts both plain text and HTML on the
  clipboard so rich targets paste the formatting while plain targets get clean
  text. Guarded round-trip: truncated or structurally diverged model replies
  are retried once, then degrade gracefully to the best available result.
- A "Clear styles" button on the Result card that appears only when the result
  actually carries formatting and flattens it to plain text.
- Max AI response length is now configurable (Settings → Languages → AI text
  processing; default 4000 tokens, up from the hard-coded 1500 that silently
  truncated long texts). Applies to every gpt-4o-mini transform, window
  buttons and hotkey actions alike.

### Fixed
- Pasting rich text whose adjacent spans carried different colours could hang
  the app in an infinite loop (a stream of "QTextCursor::setPosition: Position
  out of range" warnings). The colour-stripping sweep now collects its edits
  first and applies them after the walk, and no longer touches colourless
  fragments at all.

## [1.1.30] - 2026-08-25

### Added
- Cloud API failures the user must act on (quota exhausted, key rejected, rate
  limit, no network) now surface as a Windows tray toast naming the provider
  and the fix, in the UI language. One toast per recording session; messages
  are framed with warning marks so they can never be mistaken for dictated
  text.

### Fixed
- A failed final transcription (dead quota, revoked key, offline) no longer
  leaves the recording indicator stuck on "processing" — the app reports the
  error, resets, and the next hotkey press works again.
- When LLM post-processing fails and the raw transcript is pasted as a
  fallback, the user is now told why the text arrived uncorrected.

## [1.1.29] - 2026-08-03

### Fixed
- Pro settings pages now re-gate live when the license changes while the
  Settings window is open.

## [1.1.28] - 2026-08-02

### Added
- Every release now ships a second, stable-named installer asset
  `OmniVerte-Setup.exe` alongside the versioned one, so
  `releases/latest/download/OmniVerte-Setup.exe` is a permanent link that
  always resolves to the newest installer.

### Changed
- README download button points at the permanent installer link and starts
  the download in one click instead of opening the releases page.

## [1.1.27] - 2026-07-19

### Added
- Light audio enhance before transcription: high-pass filter and capped level
  boost so quieter / off-mic speech is more stable for ASR. Default is Light;
  Off sends raw capture (previous behaviour).
- Microphone input picker in Settings → Transcription. The list prefers Windows
  WASAPI and hides duplicate MME / DirectSound / WDM-KS entries and mapper
  aliases so each physical mic appears once.

### Fixed
- int16 mono conversion for sounddevice `(frames, 1)` buffers that could
  full-scale clip audio and make recognition unusable (including empty results
  with enhance Off).

## [1.1.26] - 2026-07-17

### Added
- Windows installer (`OmniVerte-Setup-<version>.exe`) via Inno Setup (per-user
  install, shortcuts, optional autostart).
- `scripts/build.ps1` for local executable + installer builds.
- GitHub Actions release workflow: build and publish the installer on `v*.*.*`
  tags.

### Changed
- PyInstaller layout switched from onefile to onedir (faster startup, cleaner
  install layout).
- Bundled `VERSION` file so the About page shows the real app version.

## [0.1.7]

- Baseline before installer/release tooling. See git history for earlier changes.