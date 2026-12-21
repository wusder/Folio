# Third-party notices

Folio uses or downloads the following open-source components. Each component remains subject to its own licence; retain the licence texts and notices distributed with the relevant package.

- **pywebview** — https://github.com/r0x0r/pywebview
- **PyInstaller** — https://pyinstaller.org/
- **pymorphy3** and **pymorphy3-dicts-ru** — https://github.com/no-plagiarism/pymorphy3 · https://pypi.org/project/pymorphy3-dicts-ru/
- **Wiki-Ru-WordNet** — https://github.com/jamsic/ru-wordnet (project code: MIT). Its lexical definitions are derived from the Russian Wiktionary; attribution and applicable Wiktionary terms must be respected. The package is downloaded by the user from within Folio and is not included in this source ZIP.
- **NLTK / WordNet data** — https://www.nltk.org/ · https://wordnet.princeton.edu/
- **sherpa-onnx** — https://github.com/k2-fsa/sherpa-onnx
- **PyAV** — https://github.com/PyAV-Org/PyAV
- **psutil** — https://github.com/giampaolo/psutil
- **StPageFlip 2.0.7** — https://github.com/Nodlik/StPageFlip (MIT). The Windows builder downloads the pinned browser bundle and upstream MIT licence into `assets/`; the app serves the local copy, so no CDN is needed at reading time.

The optional realistic page-turn mode uses the vendored StPageFlip 2.0.7 bundle; the classic CSS page-turn modes remain available as fallback.

Folio's optional Liquid Glass appearance is implemented locally with CSS backdrop filters and an SVG displacement filter; no remote visual-effect script or CDN is required.

The downloaded Russian lexical package is based on Wiktionary data; the package documentation and its upstream licence/attribution information are available at the links above.

## liquid-glass
Стиль элементов управления вдохновлён https://github.com/bilalgursen/liquid-glass (MIT, © 2026 Bilal Abdullah Gürşen).


В index.html включены Switch и RangeSlider из liquid-glass, React и UI SDK. Лицензия liquid-glass:

MIT License

Copyright (c) 2026 Bilal Abdullah Gürşen

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Параметры преломления в glass-lens.tsx изменены (сила искажения, увеличение, без цветной каймы).
