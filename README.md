<div align="center">

# FOLIO

### Your personal space for reading, listening, and discovering your progress.

A calm, modern reading experience that brings your library, books, audiobooks, and reading insights together in one place.

[<img alt="English" src="https://img.shields.io/badge/EN-English-343A40?style=for-the-badge">](README.md) 
[<img alt="Русский" src="https://img.shields.io/badge/RU-%D0%A0%D1%83%D1%81%D1%81%D0%BA%D0%B8%D0%B9-343A40?style=for-the-badge">](README.ru.md)

![Project status](https://img.shields.io/badge/status-in%20development-7C8CFF?style=flat-square)
![Focus](https://img.shields.io/badge/focus-reading%20experience-8A8F98?style=flat-square)
![Interface](https://img.shields.io/badge/interface-desktop%20%26%20mobile-8A8F98?style=flat-square)

[Overview](#-overview) · [Features](#-features) · [Screenshots](#-screenshots) · [Getting started](#-getting-started) · [Development](#-development)

</div>

---

## ✦ Overview

**Folio** is a personal reading app designed to make reading feel focused, comfortable, and easy to return to.

It brings the main parts of a reading routine into one interface: a personal library, a dedicated reading experience, audiobooks, and reading statistics. The goal is simple: spend less time managing the app and more time with the content.

Folio is actively developed. Its interface and interaction system continue to evolve, with a focus on clarity, thoughtful details, and a consistent experience across screen sizes.

## ✦ Features

| Area | What it is for |
| --- | --- |
| **Library** | Keep your reading collection in one place and quickly return to a book. |
| **Reading** | Read in a focused workspace with controls for a comfortable reading experience. |
| **Audiobooks** | Access the audiobook section and manage listening from the same app. |
| **Statistics** | See your reading activity and progress in a dedicated overview. |
| **Personalisation** | Adjust the appearance and reading environment to your preferences. |
| **Responsive interface** | Use an interface designed to work across desktop and mobile layouts. |

> The exact set of supported file formats and features can vary by build. Check the current application and release notes for the capabilities available in your version.

## ✦ Screenshots

Screenshots will be added here as the interface takes shape. Add your PNG images to `docs/screenshots/` using these filenames:

- `01-home.png` — home screen
- `02-library.png` — book library
- `03-reader.png` — reading view
- `04-audiobooks.png` — audiobooks
- `05-statistics.png` — reading statistics
- `06-liquid-glass.png` — Liquid Glass interface

When the images are in place, remove the `<!--` and `-->` lines around the gallery below.

<!--
<p align="center">
  <img src="docs/screenshots/01-home.png" alt="Folio home screen" width="48%" />
  <img src="docs/screenshots/02-library.png" alt="Folio library" width="48%" />
</p>
<p align="center">
  <img src="docs/screenshots/03-reader.png" alt="Folio reading view" width="48%" />
  <img src="docs/screenshots/04-audiobooks.png" alt="Folio audiobooks" width="48%" />
</p>
<p align="center">
  <img src="docs/screenshots/05-statistics.png" alt="Folio reading statistics" width="48%" />
  <img src="docs/screenshots/06-liquid-glass.png" alt="Folio Liquid Glass interface" width="48%" />
</p>
-->

## ✦ Design direction

Folio aims for a quiet, minimal interface where the content stays in focus. The visual system is being refined around:

- Clear hierarchy and restrained use of colour.
- Comfortable spacing and readable typography.
- Thoughtful motion instead of distracting animation.
- Consistent light and dark appearances.
- Carefully placed translucent materials and Liquid Glass effects where they improve the interface.

Liquid Glass is a design direction for the interface, not a reason to turn every surface into glass. Reading content should remain clear and comfortable.

## ✦ Getting started

### Get the source code

```bash
git clone https://github.com/wusder/Folio.git
cd Folio
```

### Install dependencies and run

Folio's exact start command should match the scripts and lockfile in the current repository. First, check which package manager the project uses:

| File in the project root | Package manager |
| --- | --- |
| `package-lock.json` | npm |
| `pnpm-lock.yaml` | pnpm |
| `yarn.lock` | Yarn |

For an npm-based checkout, install dependencies and list the available scripts:

```bash
npm install
npm run
```

Then run the development script shown by `npm run` (commonly `dev` in Vite projects):

```bash
npm run dev
```

Use that last command only if the repository defines a `dev` script. Do not assume that `npm start` exists; the scripts in `package.json` are the source of truth.

## ✦ Development

When contributing or making changes:

1. Start from the latest version of the repository.
2. Create a separate branch for your change.
3. Keep existing reading, library, audio, and statistics behaviour intact.
4. Test the affected screens at both desktop and mobile widths.
5. Check both light and dark appearances when changing UI styles.
6. Run the validation and build scripts defined by the project before opening a pull request.

## ✦ Project links

- **Repository:** [github.com/wusder/Folio](https://github.com/wusder/Folio)
- **Issues and feedback:** [GitHub Issues](https://github.com/wusder/Folio/issues)

## ✦ Roadmap

Folio is an evolving project. The next improvements are guided by usability, reliability, and a coherent visual language. New capabilities should complement the reading experience rather than add complexity for its own sake.

---

<div align="center">

**FOLIO** · A little more room for reading.

[Back to top](#folio) · [Русская версия](README.ru.md)

</div>
