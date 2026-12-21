<div align="center">

# FOLIO

### A quiet space for reading, listening, and keeping your place.

A local-first reader that brings your book library, focused reading, natural narration, and reading progress into one desktop and mobile experience.

[<img alt="English" src="https://img.shields.io/badge/EN-English-30343B?style=for-the-badge">](README.md) 
[<img alt="Русский" src="https://img.shields.io/badge/RU-%D0%A0%D1%83%D1%81%D1%81%D0%BA%D0%B8%D0%B9-777E87?style=for-the-badge">](README.ru.md)

![Project status](https://img.shields.io/badge/status-in%20development-7C8CFF?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Android-8A8F98?style=flat-square)
![Architecture](https://img.shields.io/badge/architecture-local--first-8A8F98?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-8A8F98?style=flat-square)

[Overview](#overview) · [Features](#features) · [Screenshots](#screenshots) · [Technology](#technology-and-dependencies) · [Local AI](#local-ai-models) · [Development](#development) · [Credits](#open-source-libraries-and-credits)

</div>

---

## Overview

**Folio** is a local-first reading application built around a simple idea: reading and listening should feel like two parts of the same experience.

Open an EPUB, choose a sentence, start narration, and follow along without losing your place. Your library, reading state, generated audio cache, model metadata, and application logs are kept on your device.

The project includes a Windows desktop application and a native Android target built around the same React reader interface.

## Features

| Area | What Folio provides |
| --- | --- |
| **Personal library** | Import EPUB books, browse recent titles, search metadata, and continue where you left off. |
| **Focused reader** | Reflowed two-page reading view, chapter navigation, page turns, bookmarks, and book search. |
| **Local narration** | Generate speech on-device with the Kokoro or Supertonic 3 engine in supported desktop builds. |
| **Follow Along** | Start narration from a selected line and keep the visible reading position aligned with playback. |
| **Playback console** | Control voice, speed, volume, sleep timer, chapter preloading, and audio buffering. |
| **Reading dashboard** | Review reading goals, recent books, activity, counts, and highlights. |
| **Library auto-scan** | Select a folder and scan it for newly added EPUB files. |
| **Settings and maintenance** | Manage themes, narration engines, installed models, cache, updates, and library folders. |
| **Android app** | Native Android shell with local document access, local inference support, and Media3 playback integration. |

Availability can differ by platform and build. In particular, Android does not bundle the large Kokoro or Supertonic model weights in this source checkout; narration remains unavailable until a compatible, integrity-pinned model pack is installed.

## Screenshots and recordings

Place screenshots and animated GIFs in `docs/screenshots/`. Use descriptive filenames; the following names are suggested, not mandatory:

- `01-home.png` — home dashboard
- `02-library.png` — book library
- `03-reader.png` — reading view
- `04-follow-along.gif` — narration following the selected line
- `05-player.gif` — expanded playback controls
- `06-liquid-glass.gif` — Liquid Glass interaction, if/when integrated
- `07-android.png` — Android layout

When the media files exist, remove the `<!--` and `-->` lines around the gallery. GitHub renders animated GIFs in the same way as embedded images.

<!--
<p align="center">
  <img src="docs/screenshots/01-home.png" alt="Folio home dashboard" width="48%" />
  <img src="docs/screenshots/02-library.png" alt="Folio book library" width="48%" />
</p>
<p align="center">
  <img src="docs/screenshots/03-reader.png" alt="Folio reading view" width="48%" />
  <img src="docs/screenshots/04-follow-along.gif" alt="Folio Follow Along narration" width="48%" />
</p>
<p align="center">
  <img src="docs/screenshots/05-player.gif" alt="Folio expanded audio player" width="48%" />
  <img src="docs/screenshots/07-android.png" alt="Folio Android app" width="48%" />
</p>
-->

## Technology and dependencies

The project documentation identifies the following core technologies and runtime components. Exact package and crate versions are intentionally kept in the project manifests and lockfiles rather than duplicated here, where they could become stale.

| Technology / component | Role in Folio | Upstream project | License / attribution |
| --- | --- | --- | --- |
| **React** | Shared reader and application UI | [react](https://github.com/facebook/react) | MIT · Meta and contributors |
| **TypeScript** | Typed frontend application code | [TypeScript](https://github.com/microsoft/TypeScript) | Apache-2.0 · Microsoft and contributors |
| **Tauri** | Native desktop and Android application shell | [tauri-apps/tauri](https://github.com/tauri-apps/tauri) | MIT or Apache-2.0 · Tauri Programme |
| **FastAPI** | Local Python backend and authenticated API | [fastapi/fastapi](https://github.com/fastapi/fastapi) | MIT · Sebastián Ramírez and contributors |
| **ONNX Runtime** | Local neural inference runtime | [microsoft/onnxruntime](https://github.com/microsoft/onnxruntime) | MIT · Microsoft and contributors |
| **AndroidX Media3** | Android media playback integration | [androidx/media](https://github.com/androidx/media) | Apache-2.0 · AndroidX / Google contributors |
| **eSpeak NG** | Phonemizer bridge prepared by the Android build | [espeak-ng/espeak-ng](https://github.com/espeak-ng/espeak-ng) | GPL-3.0-or-later · eSpeak NG contributors |

### Where to verify exact versions

Use the checked-in manifests as the source of truth when auditing or updating dependencies:

- [Root `package.json`](package.json) and [root `package-lock.json`](package-lock.json)
- [Frontend `package.json`](frontend/package.json)
- [Backend requirements](backend/requirements.txt)
- [Tauri / Rust manifest](src-tauri/Cargo.toml)
- [Android setup notes](docs/android.md)

The README records the project-level stack above; it is not a replacement for a generated Software Bill of Materials or a complete transitive-dependency licence report. Keep dependency versions pinned in the lockfiles and retain the upstream notices when redistributing builds.

## Local AI models

Folio's desktop narration engines use downloadable model assets for local text-to-speech. The large weights are not committed to this repository; they are installed on demand and stored with the app's local data.

| Model | Use in Folio | Model / source | Model licence |
| --- | --- | --- | --- |
| **Kokoro 82M** | Local text-to-speech / narration | [Model card and weights](https://huggingface.co/hexgrad/Kokoro-82M) · [Upstream code](https://github.com/hexgrad/kokoro) | Apache-2.0 |
| **Supertonic 3** | Local multilingual text-to-speech / narration | [Model card and weights](https://huggingface.co/supertone-oss-archive/supertonic-3) · [Upstream code archive](https://github.com/supertone-oss-archive/supertonic) | OpenRAIL-M for model weights; MIT for the sample code |

**Important licensing distinction:** a model's weights and the software used to load them can have different licences. Kokoro's model card identifies the weights as Apache-2.0. Supertonic's upstream archive identifies its sample code as MIT and its model as OpenRAIL-M. Follow the individual model licence files and terms when redistributing model assets.

**Supertonic maintenance note:** the upstream Supertonic code repository was archived on 9 September 2026. Its source is read-only; the model weights remain available in the linked Hugging Face archive. Check the upstream notice before updating or redistributing it.

### Local processing and model storage

- Desktop narration models are downloaded when the narration engine is first used; model weights are not bundled in this source repository.
- Folio keeps model metadata, generated audio cache, books, and reading state in local application storage.
- The Android target supports local ONNX inference, but this checkout does not include the large Kokoro or Supertonic model packs. Install a compatible, integrity-pinned pack before expecting neural narration on Android.
- Local model inference is designed to run on the device; do not describe an optional remote service as a local model.

## Design direction

Folio aims for a quiet, minimal reading environment:

- Clear hierarchy and restrained use of colour.
- Comfortable spacing and readable typography.
- Thoughtful motion instead of distracting animation.
- Consistent light and dark appearances.
- Translucent materials only where they improve the interface without reducing reading comfort.

Liquid Glass is a visual direction being explored for selected controls and navigation. It is **not listed above as an integrated runtime dependency** because the currently verifiable project documentation does not establish that the original component package has been added to the source and lockfiles. Once the components are actually present and imported in the project, add the upstream package and its exact implementation details here: [Bilal Gursen — Liquid Glass](https://github.com/bilalgursen/liquid-glass) · [Documentation](https://liquidglass.onemorethink.dev/).

## Getting started

### Requirements

- Windows for the desktop development and installer workflow.
- Node.js 20 or newer.
- Python 3.11 or newer.
- Rust and Cargo.
- Tauri's Windows build prerequisites.
- For Android builds: Android Studio, a JDK, Android SDK/NDK, CMake, and the required Rust Android targets.

### Clone the repository

```bash
git clone https://github.com/wusder/Folio.git
cd Folio
```

### Install dependencies

```bash
npm install
npm --prefix frontend install
```

Backend dependencies are installed by the project scripts. For manual backend setup:

```bash
cd backend
pip install -r requirements.txt
```

### Run Folio

Tauri development mode:

```bash
npm run tauri:dev
```

Authenticated browser preview:

```bash
npm run preview:restart
```

Manual frontend/backend debugging (use two terminals):

```bash
# Terminal 1
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 8000

# Terminal 2
cd frontend
npm run dev
```

### Validate the project

```bash
npm run frontend:check
npm run backend:test -- --SkipInstall
npm run android:check
```

### Build the Windows installer

```bash
npm run tauri:build
```

The build script prepares the Python backend sidecar, builds the React frontend, packages the native Tauri application, and copies resources from `src-tauri/resources`.

The Windows installer is generated under:

```text
src-tauri/target/release/bundle/nsis/
```

## Repository layout

```text
backend/       FastAPI backend, EPUB parsing, reflow, covers, search, and TTS
frontend/      React + TypeScript reader UI
docs/          Packaging notes, Android setup, and screenshots
scripts/       Windows build, install, and preview helpers
src-tauri/     Tauri shell, resources, icons, and sidecar wiring
```

## Runtime data and logs

On Windows, Folio stores application data under:

```text
%APPDATA%\com.folio.reader
```

This location contains imported books, reading state, generated audio cache, model metadata, and backend logs. The backend log is named `backend.log`.

## Open-source libraries and credits

Folio builds on the work of the maintainers and contributors listed below. Links are provided to the canonical upstream projects and model cards so that users can inspect the original source, notices, and licences.

- **Meta and the React contributors** — [React](https://github.com/facebook/react), the UI foundation.
- **Microsoft and the TypeScript contributors** — [TypeScript](https://github.com/microsoft/TypeScript), the typed language tooling.
- **The Tauri Programme** — [Tauri](https://github.com/tauri-apps/tauri), the native application shell.
- **Sebastián Ramírez and FastAPI contributors** — [FastAPI](https://github.com/fastapi/fastapi), the local backend framework.
- **Microsoft ONNX Runtime contributors** — [ONNX Runtime](https://github.com/microsoft/onnxruntime), local neural inference runtime.
- **AndroidX / Google contributors** — [Media3](https://github.com/androidx/media), Android media playback libraries.
- **eSpeak NG contributors** — [eSpeak NG](https://github.com/espeak-ng/espeak-ng), phonemizer-related Android build support.
- **Hexgrad and Kokoro contributors** — [Kokoro source](https://github.com/hexgrad/kokoro) and [Kokoro 82M model](https://huggingface.co/hexgrad/Kokoro-82M).
- **Supertone Inc. and Supertonic contributors** — [Supertonic source archive](https://github.com/supertone-oss-archive/supertonic) and [Supertonic 3 model](https://huggingface.co/supertone-oss-archive/supertonic-3).

### Acknowledgements

Thank you to the maintainers, researchers, and community contributors behind these projects. Folio is an independent application; crediting an upstream project does not imply endorsement or affiliation. Third-party components and model assets retain their own licences and notices.

## Contributing

1. Start from the latest repository state.
2. Create a separate branch for your change.
3. Keep existing reading, library, audio, and statistics behaviour intact.
4. Test desktop and mobile layouts.
5. Check both light and dark appearances when changing the UI.
6. Run the relevant validation commands before opening a pull request.

## Release notes

The version used for a release is coordinated across the project manifests and build metadata. Check the release workflow and update the version values in the relevant files, including:

- `package.json` and `package-lock.json`
- `src-tauri/Cargo.toml`
- `src-tauri/tauri.conf.json`
- `src-tauri/tauri.android.conf.json`
- `backend/windows-version-info.txt`

See [Android setup](docs/android.md) for Android packaging and signing requirements.

## Licence

Folio is released under the [MIT License](LICENSE). Third-party libraries, fonts, and model weights keep their own licences; see their upstream licence files and notices.

---

<div align="center">

**FOLIO** · A little more room for reading.

[Back to top](#folio) · [Русская версия](README.ru.md)

</div>
