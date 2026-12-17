#!/usr/bin/env python3
"""Folio — локальный сервер синхронизации. Запуск: python server.py  (только стандартная библиотека)"""
import importlib, importlib.machinery, importlib.util, ipaddress, json, os, platform, re, shutil, socket, sqlite3, subprocess, sys, tarfile, threading, time, urllib.request, secrets
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, quote, urlsplit
from pathlib import Path

# Runtime assets may live in PyInstaller's temporary bundle directory, while
# user data must live in a stable, writable directory outside that bundle.
ROOT = Path(__file__).resolve().parent
ASSET_ROOT = Path(getattr(sys, "_MEIPASS", ROOT))
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else ROOT
if getattr(sys, "frozen", False):
    _local = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    DATA = _local / "Folio" / "data"
    _legacy = APP_DIR / "data"
    if _legacy.is_dir() and not DATA.exists():
        DATA.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(_legacy, DATA, dirs_exist_ok=True)
else:
    DATA = Path(os.environ.get("FOLIO_DATA_DIR", str(ROOT / "data"))).expanduser().resolve()
DATA.mkdir(parents=True, exist_ok=True)
BOOKS = DATA / "books"
BOOKS.mkdir(parents=True, exist_ok=True)
STATE = DATA / "state.json"
EMPTY = b'{"books":{},"del":{},"st":{},"ann":{},"fonts":{},"photo":null,"photoDeletedAt":0,"audio":{}}'
try:
    _port_arg = sys.argv[1] if len(sys.argv) > 1 and str(sys.argv[1]).isdigit() else "3000"
    PORT = int(os.environ.get("PORT", _port_arg))
except (TypeError, ValueError):
    PORT = 3000
APP_VERSION = "1.4.7"
LAN_PORTS = tuple(range(30413, 30419))  # Keep the new app separate from legacy Folio servers on 3000-3010.
BACKGROUND_DIR = DATA / "appearance"
BACKGROUND_META = DATA / "appearance.json"
BACKGROUND_PREFS = DATA / "appearance-prefs.json"
HOME_CARD_DIR = DATA / "home-card"
HOME_CARD_META = DATA / "home-card.json"
HOME_CARD_PREFS = DATA / "home-card-prefs.json"
BACKGROUND_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime"}
APP_CONTROL = {"internal_port": None, "lan_enabled": False, "lan_server": None, "lan_thread": None, "lan_port": None}
APP_CONTROL_LOCK = threading.RLock()
LAN_TOKEN_FILE = DATA / "lan-access.json"
try:
    _lan_saved = json.loads(LAN_TOKEN_FILE.read_text(encoding="utf-8"))
    LAN_TOKEN = str(_lan_saved.get("token") or "")
except Exception:
    LAN_TOKEN = ""
if not re.fullmatch(r"[A-Za-z0-9_-]{32,100}", LAN_TOKEN):
    LAN_TOKEN = secrets.token_urlsafe(32)
    try:
        LAN_TOKEN_FILE.write_text(json.dumps({"token": LAN_TOKEN}), encoding="utf-8")
    except OSError:
        pass
ID = re.compile(r"^/api/book/([\w-]+)(?:\.(\w+))?$")
MIME = {"mp3": "audio/mpeg", "flac": "audio/flac", "m4a": "audio/mp4", "m4b": "audio/mp4", "aac": "audio/aac",
        "ogg": "audio/ogg", "oga": "audio/ogg", "opus": "audio/ogg", "wav": "audio/wav", "wma": "audio/x-ms-wma",
        "mpeg": "audio/mpeg", "mpg": "audio/mpeg", "mpga": "audio/mpeg", "mp2": "audio/mpeg"}


# ───────────── ИИ: распознавание речи (sherpa-onnx, CTC-модели: Omnilingual / GigaAM / Parakeet) ─────────────
HF = os.environ.get("HF_BASE", "https://huggingface.co")
GH = os.environ.get("GH_BASE", "https://github.com")
MD = DATA / "models"
AI_VENV = DATA / ".venv-ai"
DICT_ROOT = DATA / "dictionaries"
DICT_NLTK = DICT_ROOT / "nltk_data"
DICT_DB = DICT_ROOT / "cache.sqlite3"
_RU_WORDNET = None
_RU_WORDNET_LOCK = threading.RLock()
MODELS = {
    "omni300": {"repo": "csukuangfj/sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12", "kind": "omni",
                "title": "Omnilingual ASR CTC 300M · Meta", "mb": 366,
                "note": "все языки, в том числе русский и смешанный текст · Apache-2.0"},
    "gigaam": {"repo": "csukuangfj/sherpa-onnx-nemo-ctc-giga-am-v2-russian-2025-04-19", "kind": "nemo",
               "title": "GigaAM v2 CTC · русский", "mb": None,
               "note": "только русский язык; на русской речи обычно точнее"},
    "parakeet": {"repo": "csukuangfj/sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000", "kind": "nemo",
                 "title": "Parakeet TDT-CTC 110M · NVIDIA", "mb": None,
                 "note": "только английский · CC BY 4.0"},
}
SIZES = {}
JOB = {"state": "idle"}
CANCEL = threading.Event()
RLOCK = threading.RLock()
STATE_LOCK = threading.RLock()


class Cancelled(Exception):
    pass


def app_python():
    """Python runtime shipped by the installer; PyInstaller's EXE is not python.exe."""
    if getattr(sys, "frozen", False):
        candidate = APP_DIR / "runtime" / "python.exe"
        if candidate.is_file():
            return candidate
        configured = os.environ.get("FOLIO_RUNTIME_PYTHON")
        if configured and Path(configured).is_file():
            return Path(configured)
    return Path(sys.executable)


def _venv_python():
    return AI_VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _ai_venv_site():
    major, minor = sys.version_info[:2]
    return (AI_VENV / "Lib" / "site-packages") if os.name == "nt" else (AI_VENV / "lib" / f"python{major}.{minor}" / "site-packages")


def _module_in_ai_venv(name):
    site = _ai_venv_site()
    try:
        return site.is_dir() and importlib.machinery.PathFinder.find_spec(name, [str(site)]) is not None
    except (ImportError, ValueError):
        return False


def activate_ai_venv():
    """Expose packages installed in this app's venv to the running interpreter.

    The venv is deliberately created with the same Python executable that runs
    the server, so its native wheels have the matching ABI.
    """
    for site in (_ai_venv_site(),):
        if site.is_dir() and str(site) not in sys.path:
            sys.path.insert(0, str(site))
    importlib.invalidate_caches()


activate_ai_venv()


def pkg_ok():
    activate_ai_venv()
    return all(importlib.util.find_spec(m) is not None for m in ("sherpa_onnx", "numpy", "av"))


def model_ok(n):
    return n in MODELS and (MD / n / ".complete").exists()


def hf_json(url):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "folio"}), timeout=30))


def pick_files(siblings):
    """Нужны только веса модели (предпочтительно int8), tokens.txt и лицензия."""
    names = {x["rfilename"]: x.get("size") or 0 for x in siblings}
    mf = "model.int8.onnx" if "model.int8.onnx" in names else next((n for n in names if n.startswith("model") and n.endswith(".onnx")), None)
    if not mf or "tokens.txt" not in names:
        raise RuntimeError("в репозитории нет model*.onnx / tokens.txt")
    keep = [mf, "tokens.txt"] + [n for n in names if n.upper().startswith("LICENSE")]
    return mf, [(n, names[n]) for n in keep]


def fetch_sizes():
    for n, m in MODELS.items():
        try:
            info = hf_json(f"{HF}/api/models/{m['repo']}?blobs=true")
            SIZES[n] = round(sum(z for _, z in pick_files(info["siblings"])[1]) / 1048576)
        except Exception:  # noqa
            pass


def start(kind, fn, **info):
    if JOB.get("state") == "running":
        return False
    CANCEL.clear()
    base = dict(state="running", kind=kind, pct=0.0, eta=None, speed=None, done=0, total=0, msg="", error="", name=None, audio=None, log=[])
    base.update(info)
    JOB.update(base)

    def run():
        try:
            fn()
            JOB.update(state="done", pct=1.0, eta=0)
        except Cancelled:
            JOB.update(state="cancelled")
        except Exception as e:  # noqa
            JOB.update(state="error", error=(type(e).__name__ + ": " + str(e))[:400])

    threading.Thread(target=run, daemon=True).start()
    return True


def jlog(msg):
    lg = JOB.setdefault("log", [])
    lg.append(str(msg)[:220])
    del lg[:-14]


def run_pip(python, args):
    """Устанавливает пакеты только в локальный venv, не затрагивая системный Python."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PIP_PROGRESS_BAR="off",
               PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_REQUIRE_VIRTUALENV="true")
    proc = subprocess.Popen([str(python), "-m", "pip", "install", "--no-input", "--retries", "2",
                             "--timeout", "25"] + args,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                            encoding="utf-8", errors="replace")
    for line in proc.stdout:
        line = line.strip()
        if line:
            JOB["msg"] = line[:160]
            jlog(line)
        if CANCEL.is_set():
            proc.kill()
            raise Cancelled()
    return proc.wait()


def ai_python_supported():
    """Current PyAV wheels require Python >=3.12; sherpa 3.14 wheels are platform-limited."""
    version = sys.version_info[:2]
    if (3, 12) <= version < (3, 14):
        return True
    if version != (3, 14):
        return False
    machine = platform.machine().lower().replace(" ", "")
    if sys.platform == "win32":
        return machine in {"amd64", "x86_64", "x86", "i386", "i686"}
    if sys.platform.startswith("linux"):
        return machine in {"aarch64", "arm64", "armv7l"}
    return False


def ai_python_hint():
    if ai_python_supported():
        return ""
    if sys.version_info < (3, 12):
        return "Для локального распознавания нужен Python 3.12 или 3.13."
    if sys.version_info[:2] == (3, 14):
        return "Для Python 3.14 готовые пакеты доступны не на всех платформах; для этой системы используйте Python 3.13."
    return "Для локального распознавания используйте Python 3.12 или 3.13."


def ensure_ai_venv():
    """Create an isolated environment from Folio's private Python runtime."""
    base_python = app_python()
    if not base_python.is_file():
        raise RuntimeError("Не найден встроенный Python runtime: %s. Запустите восстановление Folio через установщик." % base_python)
    try:
        ver = subprocess.run([str(base_python), "-c", "import sys;print('%d.%d'%sys.version_info[:2])"],
                             capture_output=True, text=True, timeout=15, check=True).stdout.strip()
    except Exception as exc:
        raise RuntimeError("Встроенный Python повреждён или не запускается: %s" % exc)
    if ver not in {"3.12", "3.13"}:
        raise RuntimeError("Folio требует встроенный Python 3.12/3.13 для ИИ и словарей; сейчас обнаружен %s. Запустите восстановление через установщик." % ver)
    py = _venv_python()
    if py.exists():
        try:
            check = subprocess.run([str(py), "-c", "import sys;print('%d.%d'%sys.version_info[:2])"],
                                   capture_output=True, text=True, timeout=10)
            if check.returncode == 0 and check.stdout.strip() == "%d.%d" % sys.version_info[:2]:
                activate_ai_venv()
                return py
        except Exception:
            pass
        shutil.rmtree(AI_VENV, ignore_errors=True)
    JOB["msg"] = "Создаю изолированное окружение…"
    jlog("Создаю виртуальное окружение приложения: %s" % AI_VENV)
    try:
        subprocess.run([str(base_python), "-m", "venv", str(AI_VENV)], check=True,
                       capture_output=True, text=True, timeout=180)
    except subprocess.CalledProcessError as e:
        details = (e.stderr or e.stdout or str(e))[-700:]
        if os.name != "nt":
            details += "\nДля Debian/Ubuntu может потребоваться пакет python%d.%d-venv." % sys.version_info[:2]
        raise RuntimeError("Не удалось создать виртуальное окружение. " + details)
    except Exception as e:
        raise RuntimeError("Не удалось создать виртуальное окружение: %s" % e)
    if not py.exists():
        raise RuntimeError("Python создал окружение, но исполняемый файл не найден: %s" % py)
    activate_ai_venv()
    return py


def job_install():
    JOB["pct"] = None
    pk = [("numpy", "numpy"), ("av", "av"), ("sherpa-onnx", "sherpa_onnx")]
    jlog("Python %s · %s" % (sys.version.split()[0], sys.executable))
    if pkg_ok():
        jlog("Все зависимости уже доступны")
        return
    py = ensure_ai_venv()
    activate_ai_venv()
    for i, (pipname, mod) in enumerate(pk):
        if _module_in_ai_venv(mod):
            jlog(pipname + ": уже установлен в окружении приложения")
            continue
        JOB["msg"] = "Устанавливаю %s (%d из %d)…" % (pipname, i + 1, len(pk))
        ok = False
        for flags in (["--only-binary=:all:"], []):
            rc = run_pip(py, flags + [pipname])
            if rc == 0:
                ok = True
                break
            jlog("сборка %s не прошла%s" % (pipname, " — повторяю без ограничения wheel" if flags else ""))
        if not ok:
            raise RuntimeError("Не удалось установить %s в отдельное окружение. Проверьте интернет, версию Python "
                               "и наличие готового wheel для вашей системы; системный Python не изменялся." % pipname)
        activate_ai_venv()
    activate_ai_venv()
    miss = [m for _, m in pk if not _module_in_ai_venv(m)]
    if miss:
        raise RuntimeError("После установки не найдены модули: " + ", ".join(miss))
    jlog("Готово: зависимости установлены в data/.venv-ai")


def fetch_to(url, dst, prog, size=0):
    """Скачивание с докачкой и повторами при сбоях сети."""
    part = str(dst) + ".part"
    for attempt in range(4):
        try:
            have = os.path.getsize(part) if os.path.exists(part) else 0
            hdr = {"User-Agent": "folio"}
            if have:
                hdr["Range"] = "bytes=%d-" % have
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=60) as r:
                resumed = bool(have and getattr(r, "status", 200) == 206)
                mode = "ab" if resumed else "wb"
                cl = int(r.headers.get("Content-Length") or 0)
                exp = size or (cl + (have if resumed else 0) if cl else 0)
                with open(part, mode) as out:
                    while True:
                        if CANCEL.is_set():
                            raise Cancelled()
                        ch = r.read(262144)
                        if not ch:
                            break
                        out.write(ch)
                        prog(len(ch))
            got = os.path.getsize(part)
            if exp and got != exp:     # соединение оборвалось, а чтение молча закончилось — докачаем с места обрыва
                raise IOError("получено %d из %d байт" % (got, exp))
            os.replace(part, dst)
            return
        except Cancelled:
            raise
        except Exception as e:  # noqa
            jlog("сбой загрузки (%s: %s), попытка %d из 4" % (type(e).__name__, str(e)[:80], attempt + 1))
            time.sleep(1.5)
    raise RuntimeError("не удалось скачать " + url)


class Meter:
    def __init__(self, total):
        self.done, self.total, self.win = 0, total, []
        JOB["total"] = total

    def __call__(self, n):
        self.done += n
        now = time.time()
        self.win.append((now, self.done))
        self.win[:] = [w for w in self.win if now - w[0] < 4]
        sp = (self.done - self.win[0][1]) / max(now - self.win[0][0], 0.01) if len(self.win) > 1 else 0
        t = self.total
        JOB.update(done=self.done, pct=min(self.done / t, 0.999) if t else None, speed=sp, eta=(t - self.done) / sp if (sp > 0 and t) else None)


def dl_hf(name):
    m = MODELS[name]
    info = hf_json(f"{HF}/api/models/{m['repo']}?blobs=true")
    mf, files = pick_files(info["siblings"])
    d = MD / name
    d.mkdir(parents=True, exist_ok=True)
    meter = Meter(sum(z for _, z in files) or (m["mb"] or 300) * 1048576)
    for fn, size in files:
        dst = d / fn
        if dst.exists() and (not size or dst.stat().st_size == size):
            meter(dst.stat().st_size)
            continue
        fetch_to(f"{HF}/{m['repo']}/resolve/main/{fn}", dst, meter, size)
    (d / ".complete").write_text(json.dumps({"model": mf}))


def dl_github(name):
    """Запасной путь: архив из релиза sherpa-onnx на GitHub (если Hugging Face недоступен)."""
    m = MODELS[name]
    url = f"{GH}/k2-fsa/sherpa-onnx/releases/download/asr-models/{m['repo'].split('/')[-1]}.tar.bz2"
    d = MD / name
    d.mkdir(parents=True, exist_ok=True)
    total = 0
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "folio"}, method="HEAD"), timeout=30) as r:
            total = int(r.headers.get("Content-Length") or 0)
    except Exception:  # noqa
        pass
    tmp = MD / (name + ".tar.bz2")
    fetch_to(url, tmp, Meter(total))
    JOB.update(pct=None, msg="Распаковываю…")
    mf = None
    with tarfile.open(tmp, "r:bz2") as t:
        for mem in t:
            base = os.path.basename(mem.name)
            if mem.isfile() and (base == "tokens.txt" or re.fullmatch(r"model.*\.onnx", base) or base.upper().startswith("LICENSE")):
                with t.extractfile(mem) as src, open(d / base, "wb") as out:
                    while True:
                        ch = src.read(1048576)
                        if not ch:
                            break
                        out.write(ch)
                if base == "model.int8.onnx" or (mf is None and base.endswith(".onnx")):
                    mf = base
    tmp.unlink(missing_ok=True)
    if not mf or not (d / "tokens.txt").exists():
        raise RuntimeError("в архиве нет model*.onnx / tokens.txt")
    (d / ".complete").write_text(json.dumps({"model": mf}))


def job_model(name):
    errs = []
    for fn, label in ((dl_hf, "Hugging Face"), (dl_github, "GitHub")):
        try:
            JOB["msg"] = "Скачиваю с " + label
            jlog("источник: " + label)
            fn(name)
            d = MD / name
            SIZES[name] = round(sum(f.stat().st_size for f in d.iterdir() if f.is_file()) / 1048576)
            return
        except Cancelled:
            raise
        except Exception as e:  # noqa
            errs.append("%s: %s: %s" % (label, type(e).__name__, str(e)[:120]))
            jlog(errs[-1])
            JOB.update(pct=0.0, done=0, speed=None, eta=None)
    raise RuntimeError("не удалось скачать модель. " + " | ".join(errs))


# ── распознавание ──
_LW = {"thread": None, "rec": None, "name": None}


def get_rec(name):
    """Загружает модель в память (один раз). Вызывать под RLOCK."""
    if _LW["name"] != name or _LW["rec"] is None:
        import sherpa_onnx
        d = MD / name
        mf = str(d / json.loads((d / ".complete").read_text())["model"])
        tk = str(d / "tokens.txt")
        thr = max(1, min(2, (os.cpu_count() or 4) // 4))
        if MODELS[name]["kind"] == "omni":
            _LW["rec"] = sherpa_onnx.OfflineRecognizer.from_omnilingual_asr_ctc(model=mf, tokens=tk, num_threads=thr)
        else:
            _LW["rec"] = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(model=mf, tokens=tk, num_threads=thr)
        _LW["name"] = name
    return _LW["rec"]


def decode_window(path, start, dur, wanted=None):
    """Декодирует ТОЛЬКО окно [start, start+dur] в 16 кГц моно float32 (перемотка по файлу, без чтения всей книги).
    Работает и со старым PyAV (без аргумента metadata_errors)."""
    import av
    import numpy as np
    try:
        c = av.open(path, metadata_errors="ignore")
    except TypeError:
        c = av.open(path)
    parts, got, base, skip, first = [], 0, float(start), 0, True
    with c:
        st = c.streams.audio[0]
        if start > 0:
            try:
                c.seek(int(start * 1_000_000))
            except Exception:  # noqa
                pass
        rs = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=16000)
        for fr in c.decode(st):
            if wanted and not wanted():
                raise Cancelled()
            ft = fr.time
            if ft is None and fr.pts is not None:
                ft = float(fr.pts * st.time_base)
            if first and ft is not None:
                if ft < start:
                    skip = int((start - ft) * 16000)
                else:
                    base = ft
                first = False
            if ft is not None and ft >= start + dur + 1:
                break
            out = rs.resample(fr)
            for f in (out if isinstance(out, list) else ([out] if out is not None else [])):
                a = f.to_ndarray().reshape(-1)
                parts.append(a)
                got += len(a)
            if got - skip >= (dur + 1) * 16000:
                break
        out = rs.resample(None)
        for f in (out if isinstance(out, list) else ([out] if out is not None else [])):
            parts.append(f.to_ndarray().reshape(-1))
    if not parts:
        return np.zeros(0, dtype=np.float32), base
    arr = np.concatenate(parts)[skip: skip + int(dur * 16000)]
    return arr.astype(np.float32) / 32768.0, base


def split_segments(arr, maxs=20.0, mins=6.0):
    """Режем окно на куски до 20 с, стараясь резать в самой тихой точке (чтобы не рвать слова)."""
    import numpy as np
    sr, hop, n = 16000, 800, len(arr)
    k = n // hop
    rms = np.sqrt((arr[:k * hop].reshape(k, hop) ** 2).mean(1)) if k else np.zeros(0)
    out, s = [], 0
    while s < n:
        e = min(n, s + int(maxs * sr))
        if e < n:
            a, b = int((s + mins * sr) // hop), int(e // hop)
            if b > a:
                e = min(n, (a + int(np.argmin(rms[a:b])) + 1) * hop)
        out.append((s, e))
        s = e
    return out, rms, hop


def words_from_result(text, tokens, stamps, dur):
    """Слова с временем начала: по таймстампам токенов, а если их нет — равномерно по символам."""
    words = []
    if tokens and stamps and len(tokens) == len(stamps):
        s, st = "", []
        for tk, ts in zip(tokens, stamps):
            piece = tk.replace("\u2581", " ")
            st.extend([ts] * len(piece))
            s += piece
        ws = [(m.group(), st[m.start()]) for m in re.finditer(r"\S+", s)]
        if text.split() and abs(len(ws) - len(text.split())) <= max(2, len(text.split()) // 10):
            return ws
    ws = text.split()
    tot = sum(len(w) for w in ws) or 1
    c = 0
    for w in ws:
        words.append((w, dur * c / tot))
        c += len(w) + 1
    return words


def run_window(rec, arr, base, wanted=None, progress=None):
    """Распознаёт окно кусками; возвращает [[слово, t0, t1], ...] в секундах от начала дорожки."""
    import numpy as np
    segs, rms, hop = split_segments(arr)
    out, total = [], max(len(arr), 1)
    # Порог речи подстраивается под громкость записи: тихие аудиокниги раньше целиком считались «тишиной».
    thr = 0.004
    if len(rms):
        thr = max(0.0012, min(0.004, 0.12 * float(np.percentile(rms, 95))))
    for (s, e) in segs:
        if wanted and not wanted():
            raise Cancelled()
        ra = rms[s // hop: max(s // hop + 1, e // hop)]
        if len(ra) == 0 or float(ra.max()) < thr:   # тишина
            if progress:
                progress(e / total)
            continue
        loud = [i for i, v in enumerate(ra) if v > thr]
        lead = loud[0] * hop / 16000.0
        speech = (loud[-1] - loud[0] + 1) * hop / 16000.0
        with RLOCK:
            stream = rec.create_stream()
            stream.accept_waveform(16000, arr[s:e])
            rec.decode_stream(stream)
            r = stream.result
        text = (r.text or "").strip()
        tokens = list(getattr(r, "tokens", None) or [])
        stamps = list(getattr(r, "timestamps", None) or [])
        ws = words_from_result(text, tokens, stamps, speech)
        # если таймстампов нет, слова распределены по участку речи: сдвигаем на её начало
        shift = 0.0 if (tokens and stamps and len(tokens) == len(stamps)) else lead
        for i, (w, t) in enumerate(ws):
            t0 = base + s / 16000.0 + shift + t
            t1 = base + s / 16000.0 + shift + (ws[i + 1][1] if i + 1 < len(ws) else t + 0.3)
            out.append([w.strip(), round(t0, 2), round(max(t1, t0 + 0.05), 2)])
        if progress:
            progress(e / total)
    return out


# ── «живая» синхронизация: распознаём небольшие фрагменты вокруг места, где слушает пользователь ──
LIVE = {"state": "idle", "queue": [], "cur": None, "pct": 0.0, "speed": None, "eta": None, "err": "", "model": None}
LQ = threading.Condition()
FAILS = {}
FAIL_AT = {}
FAIL_RETRY_S = 45.0


def live_wanted(it):
    return any(q["tid"] == it["tid"] and q["ci"] == it["ci"] for q in LIVE["queue"])


def live_item(it):
    name = LIVE["model"]
    if _LW["name"] != name or _LW["rec"] is None:
        LIVE.update(state="loading", pct=0.0)
        with RLOCK:
            get_rec(name)
    LIVE.update(state="working", pct=0.0, eta=None)
    t0 = time.time()
    arr, base = decode_window(str(BOOKS / it["tid"]), float(it["start"]), float(it["dur"]), wanted=lambda: live_wanted(it))
    secs = len(arr) / 16000.0

    def prog(f):
        rate = (f * secs) / max(time.time() - t0, 0.01)
        LIVE.update(pct=min(f, 0.99), speed=rate, eta=(secs * (1 - f)) / rate if rate > 0 else None)

    words = run_window(_LW["rec"], arr, base, wanted=lambda: live_wanted(it), progress=prog) if secs > 1.0 else []
    out = BOOKS / ("asr-%s-%d" % (it["tid"], it["ci"]))
    tmp = BOOKS / (out.name + ".part")
    tmp.write_text(json.dumps({"w": words}, ensure_ascii=False), encoding="utf8")
    tmp.replace(out)
    FAILS.pop((it["tid"], it["ci"]), None)
    FAIL_AT.pop((it["tid"], it["ci"]), None)


def live_worker():
    # Keep the reading UI and audio playback responsive while CPU ASR runs in the background.
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(), -1)  # BELOW_NORMAL
        elif hasattr(os, "nice"):
            os.nice(5)
    except Exception:
        pass
    while True:
        with LQ:
            item = None
            while item is None:
                for it in LIVE["queue"]:
                    k = (it["tid"], it["ci"])
                    if not (BOOKS / ("asr-%s-%d" % k)).exists() and (FAILS.get(k, 0) < 2 or time.time() - FAIL_AT.get(k, 0) > FAIL_RETRY_S):
                        item = it
                        break
                if item is None:
                    LIVE.update(state="idle", cur=None, pct=0.0)
                    LQ.wait()
            LIVE.update(cur={"tid": item["tid"], "ci": item["ci"]}, err="")
        try:
            live_item(item)
        except Cancelled:
            pass
        except Exception as e:  # noqa
            k = (item["tid"], item["ci"])
            FAILS[k] = FAILS.get(k, 0) + 1
            FAIL_AT[k] = time.time()
            LIVE["err"] = (type(e).__name__ + ": " + str(e))[:300]
            time.sleep(0.5)


def live_set(req):
    name = req.get("model")
    if not pkg_ok():
        return False, "не установлены sherpa-onnx / numpy / av"
    if not model_ok(name):
        return False, "модель не скачана"
    items = []
    for x in (req.get("items") or [])[:2]:
        if not isinstance(x, dict) or not re.fullmatch(r"[\w-]+", str(x.get("tid", ""))):
            continue
        try:
            ci, start, dur = int(x.get("ci", 0)), float(x.get("start", 0)), float(x.get("dur", 0))
        except (TypeError, ValueError, OverflowError):
            continue
        if ci < 0 or not (0 <= start < 1e9) or not (0 < dur <= 120):
            continue
        if not (BOOKS / str(x["tid"])).is_file():
            continue
        items.append({"tid": str(x["tid"]), "ci": ci, "start": start, "dur": dur})
    with LQ:
        LIVE["queue"] = items
        LIVE["model"] = name
        if not items:
            LIVE.update(state="idle", cur=None, pct=0.0, speed=None, eta=None)
        if _LW["thread"] is None or not _LW["thread"].is_alive():
            _LW["thread"] = threading.Thread(target=live_worker, daemon=True)
            _LW["thread"].start()
        LQ.notify_all()
    return True, ""


def ai_test(req):
    """Проверка: распознать 25 секунд аудиокниги и показать, что услышала модель."""
    name, tid = req.get("model"), str(req.get("tid", ""))
    if not pkg_ok():
        return {"ok": False, "error": "не установлены sherpa-onnx / numpy / av"}
    if not model_ok(name):
        return {"ok": False, "error": "модель не скачана"}
    if not re.fullmatch(r"[\w-]+", tid) or not (BOOKS / tid).exists():
        return {"ok": False, "error": "файл аудио не найден"}
    try:
        t0 = time.time()
        with RLOCK:
            rec = get_rec(name)
        arr, base = decode_window(str(BOOKS / tid), float(req.get("start") or 0), 25.0)
        words = run_window(rec, arr, base)
        took = time.time() - t0
        secs = len(arr) / 16000.0
        return {"ok": True, "text": " ".join(w[0] for w in words), "n": len(words), "secs": round(secs, 1), "took": round(took, 1),
                "sample": words[:10]}
    except Exception as e:  # noqa
        return {"ok": False, "error": (type(e).__name__ + ": " + str(e))[:300]}


def ai_status():
    return {"pkg": pkg_ok(), "host": socket.gethostname(), "py": sys.version.split()[0], "pyexe": sys.executable, "venv": str(AI_VENV), "python_supported": ai_python_supported(), "python_hint": ai_python_hint(),
            "models": {n: {"title": m["title"], "note": m["note"], "mb": SIZES.get(n) or m["mb"], "have": model_ok(n)} for n, m in MODELS.items()},
            "job": {k: v for k, v in JOB.items() if k != "t0"},
            "live": {"state": LIVE["state"], "cur": LIVE["cur"], "pct": LIVE["pct"], "speed": LIVE["speed"], "eta": LIVE["eta"],
                     "err": LIVE["err"], "qlen": len(LIVE["queue"])}}


def _dict(value):
    return value if isinstance(value, dict) else {}


def _merge_annotation_groups(old_group, new_group):
    out = {}
    for key in ("h", "s", "b"):
        merged = {str(x.get("id")): x for x in (old_group.get(key) or []) if isinstance(x, dict) and x.get("id") is not None}
        for item in (new_group.get(key) or []):
            if not isinstance(item, dict) or item.get("id") is None:
                continue
            ident = str(item["id"])
            prev = merged.get(ident)
            if prev is None or int(item.get("u", 0) or 0) >= int(prev.get("u", 0) or 0):
                merged[ident] = item
        out[key] = list(merged.values())
    return out


def merge_state(previous, incoming):
    """Merge two Folio snapshots instead of allowing an older device to erase newer data."""
    previous, incoming = _dict(previous), _dict(incoming)
    merged = dict(previous)
    for key in ("books", "audio"):
        records = dict(_dict(previous.get(key)))
        for ident, item in _dict(incoming.get(key)).items():
            if not isinstance(item, dict):
                continue
            old = records.get(ident)
            if not isinstance(old, dict) or int(item.get("u", 0) or 0) >= int(old.get("u", 0) or 0):
                chosen = dict(old or {})
                chosen.update(item)
            else:
                chosen = dict(old)
            if key == "audio" and isinstance(old, dict):
                old_at = int(old.get("posSavedAt", 0) or 0)
                incoming_at = int(item.get("posSavedAt", 0) or 0)
                position_source = item if incoming_at >= old_at else old
                newest_at = max(old_at, incoming_at)
                if newest_at:
                    chosen["pos"] = position_source.get("pos", chosen.get("pos", {"i": 0, "t": 0}))
                    chosen["posSavedAt"] = newest_at
                chosen["u"] = max(int(chosen.get("u", 0) or 0), int(old.get("u", 0) or 0), old_at, incoming_at)
            records[ident] = chosen
        merged[key] = records

    for key in ("del", "fonts"):
        records = dict(_dict(previous.get(key)))
        records.update(_dict(incoming.get(key)))
        merged[key] = records

    stats = dict(_dict(previous.get("st")))
    for key, value in _dict(incoming.get("st")).items():
        try:
            stats[key] = max(float(stats.get(key, 0) or 0), float(value or 0))
        except (TypeError, ValueError):
            stats[key] = value
    merged["st"] = stats

    annotations = dict(_dict(previous.get("ann")))
    for ident, group in _dict(incoming.get("ann")).items():
        annotations[ident] = _merge_annotation_groups(_dict(annotations.get(ident)), _dict(group))
    merged["ann"] = annotations

    # Photo uploads and removals are both timestamped, so an old device cannot resurrect a removed photo.
    old_photo = previous.get("photo") if isinstance(previous.get("photo"), dict) else None
    new_photo = incoming.get("photo") if isinstance(incoming.get("photo"), dict) else None
    old_photo_at = max(int((old_photo or {}).get("u", 0) or 0), int(previous.get("photoDeletedAt", 0) or 0))
    new_photo_at = max(int((new_photo or {}).get("u", 0) or 0), int(incoming.get("photoDeletedAt", 0) or 0))
    if new_photo_at >= old_photo_at:
        merged["photo"] = new_photo if new_photo and int(new_photo.get("u", 0) or 0) >= int(incoming.get("photoDeletedAt", 0) or 0) else None
        merged["photoDeletedAt"] = int(incoming.get("photoDeletedAt", 0) or 0)
    else:
        merged["photo"] = old_photo if old_photo and int(old_photo.get("u", 0) or 0) >= int(previous.get("photoDeletedAt", 0) or 0) else None
        merged["photoDeletedAt"] = int(previous.get("photoDeletedAt", 0) or 0)

    # A delete tombstone wins over a stale device's still-present book/audio record.
    deleted = merged.get("del", {})
    for ident in deleted:
        merged.get("books", {}).pop(ident, None)
        merged.get("audio", {}).pop(ident, None)
    for key, value in incoming.items():
        if key not in {"books", "audio", "del", "fonts", "st", "ann", "photo", "photoDeletedAt"}:
            merged[key] = value
    return merged


def state_etag():
    try:
        st = STATE.stat()
        return '"%x-%x"' % (st.st_mtime_ns, st.st_size)
    except FileNotFoundError:
        return '"empty-state"'


def _folder_size(path):
    total = 0
    try:
        for root, _, files in os.walk(path):
            for name in files:
                try:
                    total += (Path(root) / name).stat().st_size
                except OSError:
                    pass
    except OSError:
        pass
    return total


def background_info():
    """Return metadata for the single user wallpaper stored outside the app bundle."""
    try:
        info = json.loads(BACKGROUND_META.read_text(encoding="utf-8"))
        filename = str(info.get("filename") or "")
        if not re.fullmatch(r"background\.(?:png|jpe?g|webp|gif|mp4|webm|mov)", filename, re.I):
            return None
        path = BACKGROUND_DIR / filename
        if not path.is_file():
            return None
        result = dict(info)
        result["size_bytes"] = path.stat().st_size
        return result
    except (OSError, ValueError, TypeError):
        return None


def background_brightness():
    try:
        value = float(json.loads(BACKGROUND_PREFS.read_text(encoding="utf-8")).get("brightness", 68))
        return max(20, min(130, round(value)))
    except (OSError, ValueError, TypeError, AttributeError):
        return 68


def home_card_prefs():
    defaults = {"text": "", "height": 178, "enabled": True}
    try:
        data = json.loads(HOME_CARD_PREFS.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            defaults["text"] = str(data.get("text", ""))[:220]
            defaults["height"] = max(110, min(270, int(data.get("height", 178))))
            defaults["enabled"] = bool(data.get("enabled", True))
    except (OSError, ValueError, TypeError):
        pass
    return defaults


def home_card_info():
    prefs = home_card_prefs()
    result = dict(prefs)
    try:
        meta = json.loads(HOME_CARD_META.read_text(encoding="utf-8"))
        filename = str(meta.get("filename") or "")
        if not re.fullmatch(r"home-card\.(?:png|jpe?g|webp|gif|mp4|webm|mov)", filename, re.I):
            return result
        path = HOME_CARD_DIR / filename
        if not path.is_file():
            return result
        result.update(meta)
        result.update(prefs)
        result["size_bytes"] = path.stat().st_size
        result["enabled"] = bool(prefs.get("enabled", True))
        return result
    except (OSError, ValueError, TypeError):
        return result


def save_home_card_prefs(prefs):
    HOME_CARD_PREFS.parent.mkdir(parents=True, exist_ok=True)
    tmp = HOME_CARD_PREFS.with_suffix(".tmp")
    tmp.write_text(json.dumps(prefs, ensure_ascii=False), encoding="utf-8")
    tmp.replace(HOME_CARD_PREFS)


def app_status():
    with APP_CONTROL_LOCK:
        enabled = bool(APP_CONTROL.get("lan_enabled"))
        lan_port = APP_CONTROL.get("lan_port")
        internal_port = APP_CONTROL.get("internal_port")
    ip = lan_ip() if enabled else None
    try:
        state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else json.loads(EMPTY)
    except Exception:
        state = json.loads(EMPTY)
    metrics = {"cpu": None, "ram": None}
    try:
        import psutil
        metrics = {"cpu": psutil.cpu_percent(interval=None), "ram": psutil.virtual_memory().percent}
    except Exception:
        pass
    return {
        "embedded": True,
        "app_version": APP_VERSION,
        "background": background_info(),
        "background_brightness": background_brightness(),
        "home_card": home_card_info(),
        "local_url": "http://127.0.0.1:%s" % internal_port if internal_port else None,
        "lan_enabled": enabled,
        "lan_ip": ip,
        "lan_ip_policy": "192.168.x.x only; 172.x and virtual adapters are never advertised",
        "lan_ip_error": ("Не найден физический IPv4-адрес 192.168.x.x. Проверьте подключение к Wi-Fi." if enabled and not ip else ""),
        "lan_addresses": lan_addresses(),
        "lan_port": lan_port,
        "lan_url": ("http://%s:%s/" % (ip, lan_port)) if enabled and ip and lan_port else None,
        "lan_firewall_hint": "Правило брандмауэра Folio разрешает TCP 30413–30418 только из локальной подсети.",
        "data_dir": str(DATA),
        "data_bytes": _folder_size(DATA),
        "books": len(_dict(state.get("books"))),
        "audio": len(_dict(state.get("audio"))),
        "models": sum(1 for n in MODELS if model_ok(n)),
        "python_runtime": str(app_python()),
        "python_runtime_exists": app_python().is_file(),
        "cpu": metrics["cpu"],
        "ram": metrics["ram"],
    }


def set_lan_enabled(enabled):
    enabled = bool(enabled)
    if enabled and not lan_ip():
        return False, ("Не найден адрес Wi-Fi/LAN формата 192.168.x.x. "
                       "Подключите компьютер к домашней Wi-Fi сети и повторите. "
                       "Адреса 172.x (WSL/виртуальная сеть) не используются.")
    with APP_CONTROL_LOCK:
        current = APP_CONTROL.get("lan_server")
        if enabled and current is not None:
            return True, ""
        if not enabled and current is None:
            APP_CONTROL["lan_enabled"] = False
            return True, ""
        if enabled:
            server = None
            last_error = None
            # Use a release-specific range so a phone cannot silently connect to a legacy server.
            for port in LAN_PORTS:
                try:
                    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
                    server.daemon_threads = True
                    APP_CONTROL.update(lan_server=server, lan_port=port, lan_enabled=True)
                    thread = threading.Thread(target=server.serve_forever, name="Folio-LAN", daemon=True)
                    APP_CONTROL["lan_thread"] = thread
                    thread.start()
                    return True, ""
                except OSError as exc:
                    last_error = exc
            return False, "Не удалось открыть порт локальной сети: %s" % (last_error or "порт занят")
        APP_CONTROL["lan_enabled"] = False
        server = APP_CONTROL.get("lan_server")
        thread = APP_CONTROL.get("lan_thread")
        APP_CONTROL.update(lan_server=None, lan_thread=None, lan_port=None)
    if server is not None:
        try:
            server.shutdown()
        except Exception:
            pass
        try:
            server.server_close()
        except Exception:
            pass
    if thread is not None and thread.is_alive():
        thread.join(timeout=1.5)
    return True, ""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def authorize_lan(self):
        if not APP_CONTROL.get("lan_enabled"):
            return True
        addr = self.client_address[0] if self.client_address else "127.0.0.1"
        if addr in ("127.0.0.1", "::1"):
            return True
        # The LAN switch is an explicit opt-in. Let devices on the same
        # directly connected private subnet open http://192.168.x.x:PORT/
        # without needing a token query parameter. Other peers still need the
        # random access token.
        if lan_peer_is_local(addr):
            return True
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            pass
        if cookie.get("folio_access") and cookie["folio_access"].value == LAN_TOKEN:
            return True
        if self.command == "GET":
            query = parse_qs(urlsplit(self.path).query)
            if (query.get("folio_key") or [""])[0] == LAN_TOKEN:
                self._folio_set_cookie = True
                return True
        self.reply(403, "Folio: требуется открыть адрес доступа, показанный в приложении.".encode("utf-8"), "text/plain; charset=utf-8")
        return False

    def reply(self, code=200, body=b"", ctype="text/plain; charset=utf-8", headers=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        if getattr(self, "_folio_set_cookie", False):
            self.send_header("Set-Cookie", "folio_access=%s; Path=/; HttpOnly; SameSite=Lax" % LAN_TOKEN)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        if not self.authorize_lan():
            return
        path = self.path.split("?")[0]
        if path == "/vendor/page-flip.browser.js":
            lib = ASSET_ROOT / "assets" / "page-flip.browser.js"
            if not lib.is_file():
                lib = APP_DIR / "assets" / "page-flip.browser.js"
            if not lib.is_file():
                return self.reply(404, b"page-flip library is not installed")
            return self.reply(200, lib.read_bytes(), "application/javascript; charset=utf-8")
        if path in ("/", "/index.html"):
            index_file = ASSET_ROOT / "index.html"
            if not index_file.is_file():
                index_file = APP_DIR / "index.html"
            if not index_file.is_file():
                return self.reply(500, b"index.html not found")
            return self.reply(200, index_file.read_bytes(), "text/html; charset=utf-8")
        if path == "/api/state":
            with STATE_LOCK:
                tag = state_etag()
                if self.headers.get("If-None-Match") == tag:
                    return self.reply(304, b"", "application/json", {"ETag": tag})
                payload = STATE.read_bytes() if STATE.exists() else EMPTY
            return self.reply(200, payload, "application/json", {"ETag": tag})
        if path == "/api/ai/status":
            return self.reply(200, json.dumps(ai_status()).encode(), "application/json")
        if path == "/api/dictionary/status":
            return self.reply(200, json.dumps(dictionary_status(), ensure_ascii=False).encode("utf-8"), "application/json")
        if path == "/api/app/status":
            return self.reply(200, json.dumps(app_status(), ensure_ascii=False).encode("utf-8"), "application/json")
        if path == "/api/app/background":
            info = background_info()
            if not info:
                return self.reply(404, b"no background")
            return self.serve_file(BACKGROUND_DIR / info["filename"], info["content_type"])
        if path == "/api/app/home-card":
            info = home_card_info()
            if not info.get("filename"):
                return self.reply(404, b"no home card media")
            return self.serve_file(HOME_CARD_DIR / info["filename"], info["content_type"])
        m = ID.match(path)
        if m and (BOOKS / m.group(1)).exists():
            return self.serve_file(BOOKS / m.group(1), MIME.get((m.group(2) or "").lower(), "application/octet-stream"))
        self.reply(404, b"not found")

    def serve_file(self, f, ctype):
        size = f.stat().st_size
        start, end, code = 0, size - 1, 200
        rng = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if rng and (rng.group(1) or rng.group(2)) and size > 0:
            if rng.group(1):
                start = int(rng.group(1))
                if rng.group(2):
                    end = min(int(rng.group(2)), size - 1)
            else:
                suffix = int(rng.group(2) or 0)
                start = max(0, size - suffix) if suffix else size
            if start >= size or end < start:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        if getattr(self, "_folio_set_cookie", False):
            self.send_header("Set-Cookie", "folio_access=%s; Path=/; HttpOnly; SameSite=Lax" % LAN_TOKEN)
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(f, "rb") as fh:
                fh.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = fh.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    do_HEAD = do_GET

    def do_PUT(self):
        if not self.authorize_lan():
            return
        BOOKS.mkdir(parents=True, exist_ok=True)
        path = self.path.split("?")[0]
        if path == "/api/app/background":
            query = parse_qs(urlsplit(self.path).query)
            original = (query.get("name") or [""])[0]
            ext = Path(original).suffix.lower()
            if ext not in BACKGROUND_TYPES:
                return self.reply(415, json.dumps({"ok": False, "error": "Поддерживаются PNG, JPG, WebP, GIF, MP4, WebM и MOV"}, ensure_ascii=False).encode("utf-8"), "application/json")
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > 80 * 1024 * 1024:
                return self.reply(413, json.dumps({"ok": False, "error": "Файл должен быть от 1 байта до 80 МБ"}, ensure_ascii=False).encode("utf-8"), "application/json")
            BACKGROUND_DIR.mkdir(parents=True, exist_ok=True)
            filename = "background" + ext
            destination = BACKGROUND_DIR / filename
            temporary = BACKGROUND_DIR / (filename + ".part")
            left = length
            try:
                with temporary.open("wb") as out:
                    while left > 0:
                        chunk = self.rfile.read(min(1024 * 1024, left))
                        if not chunk:
                            raise OSError("Соединение оборвалось во время загрузки")
                        out.write(chunk)
                        left -= len(chunk)
                for old in BACKGROUND_DIR.glob("background.*"):
                    if old != temporary and old != destination and old.is_file():
                        old.unlink(missing_ok=True)
                os.replace(temporary, destination)
                info = {"filename": filename, "name": Path(original).name[:180],
                        "content_type": BACKGROUND_TYPES[ext], "updated_at": int(time.time() * 1000)}
                tmp_meta = BACKGROUND_META.with_suffix(".tmp")
                tmp_meta.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
                tmp_meta.replace(BACKGROUND_META)
                info["size_bytes"] = destination.stat().st_size
                info["ok"] = True
                return self.reply(200, json.dumps({"ok": True, "background": info}, ensure_ascii=False).encode("utf-8"), "application/json")
            except Exception as exc:
                temporary.unlink(missing_ok=True)
                return self.reply(500, json.dumps({"ok": False, "error": "Не удалось сохранить фон: " + str(exc)[:180]}, ensure_ascii=False).encode("utf-8"), "application/json")
        if path == "/api/app/home-card":
            query = parse_qs(urlsplit(self.path).query)
            original = (query.get("name") or [""])[0]
            ext = Path(original).suffix.lower()
            if ext not in BACKGROUND_TYPES:
                return self.reply(415, json.dumps({"ok": False, "error": "Поддерживаются PNG, JPG, WebP, GIF, MP4, WebM и MOV"}, ensure_ascii=False).encode("utf-8"), "application/json")
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > 80 * 1024 * 1024:
                return self.reply(413, json.dumps({"ok": False, "error": "Файл должен быть от 1 байта до 80 МБ"}, ensure_ascii=False).encode("utf-8"), "application/json")
            HOME_CARD_DIR.mkdir(parents=True, exist_ok=True)
            filename = "home-card" + ext
            destination = HOME_CARD_DIR / filename
            temporary = HOME_CARD_DIR / (filename + ".part")
            left = length
            try:
                with temporary.open("wb") as out:
                    while left > 0:
                        chunk = self.rfile.read(min(1024 * 1024, left))
                        if not chunk:
                            raise OSError("Соединение оборвалось во время загрузки")
                        out.write(chunk)
                        left -= len(chunk)
                for old in HOME_CARD_DIR.glob("home-card.*"):
                    if old != temporary and old != destination and old.is_file():
                        old.unlink(missing_ok=True)
                os.replace(temporary, destination)
                info = {"filename": filename, "name": Path(original).name[:180],
                        "content_type": BACKGROUND_TYPES[ext], "updated_at": int(time.time() * 1000)}
                tmp_meta = HOME_CARD_META.with_suffix(".tmp")
                tmp_meta.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
                tmp_meta.replace(HOME_CARD_META)
                result = home_card_info()
                return self.reply(200, json.dumps({"ok": True, "home_card": result}, ensure_ascii=False).encode("utf-8"), "application/json")
            except Exception as exc:
                temporary.unlink(missing_ok=True)
                return self.reply(500, json.dumps({"ok": False, "error": "Не удалось сохранить карточку: " + str(exc)[:180]}, ensure_ascii=False).encode("utf-8"), "application/json")
        m = ID.match(path)
        if m:
            n = int(self.headers.get("Content-Length") or 0)
            tmp = BOOKS / (m.group(1) + ".part")
            with open(tmp, "wb") as fh:
                while n > 0:
                    chunk = self.rfile.read(min(1048576, n))
                    if not chunk:
                        break
                    fh.write(chunk)
                    n -= len(chunk)
            tmp.replace(BOOKS / m.group(1))
            return self.reply(200, b"ok")
        data = self.body()
        if path == "/api/audio/progress":
            try:
                payload = json.loads(data or b"{}")
                aid = str(payload.get("id", ""))
                i = int(payload.get("i", 0))
                t = float(payload.get("t", 0))
                at = int(payload.get("at", time.time() * 1000))
                if not re.fullmatch(r"[\w-]+", aid) or i < 0 or not (0 <= t < 1e9):
                    raise ValueError("invalid progress")
                with STATE_LOCK:
                    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else json.loads(EMPTY)
                    audio = state.setdefault("audio", {}).get(aid)
                    if audio is None:
                        return self.reply(404, b"audio not found")
                    tracks = audio.get("tr") or []
                    if tracks:
                        i = min(i, len(tracks) - 1)
                    if at >= int(audio.get("posSavedAt", 0) or 0):
                        audio["pos"] = {"i": i, "t": t}
                        audio["posSavedAt"] = at
                        audio["u"] = max(int(audio.get("u", 0) or 0), at)
                        tmp = STATE.with_suffix(".tmp")
                        tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
                        tmp.replace(STATE)
                return self.reply(200, b"ok")
            except (ValueError, TypeError, json.JSONDecodeError) as e:
                return self.reply(400, ("bad progress: " + str(e)).encode("utf-8"))
        if path == "/api/state":
            try:
                incoming = json.loads(data)
                if not isinstance(incoming, dict):
                    raise ValueError("state must be an object")
            except ValueError:
                return self.reply(400, b"bad json")
            with STATE_LOCK:
                try:
                    previous = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else json.loads(EMPTY)
                except (ValueError, OSError):
                    previous = json.loads(EMPTY)
                merged = merge_state(previous, incoming)
                payload = json.dumps(merged, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                old_payload = STATE.read_bytes() if STATE.exists() else EMPTY
                if payload != old_payload:
                    tmp = STATE.with_suffix(".tmp")
                    tmp.write_bytes(payload)
                    tmp.replace(STATE)
                tag = state_etag()
            return self.reply(200, payload, "application/json", {"ETag": tag})
        self.reply(404, b"not found")

    def do_POST(self):
        if not self.authorize_lan():
            return
        path = self.path.split("?")[0]
        try:
            d = json.loads(self.body() or b"{}")
        except ValueError:
            d = {}
        ok, err = False, ""
        if path == "/api/app/home-card/config":
            try:
                prefs = home_card_prefs()
                if "text" in d:
                    prefs["text"] = str(d.get("text") or "")[:220]
                if "height" in d:
                    prefs["height"] = max(110, min(270, int(d.get("height"))))
                if "enabled" in d:
                    prefs["enabled"] = bool(d.get("enabled"))
                save_home_card_prefs(prefs)
                return self.reply(200, json.dumps({"ok": True, "home_card": home_card_info()}, ensure_ascii=False).encode("utf-8"), "application/json")
            except (TypeError, ValueError, OSError) as exc:
                return self.reply(400, json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"), "application/json")
        if path == "/api/app/background/brightness":
            try:
                value = float(d.get("brightness", 68))
                if not 20 <= value <= 130:
                    raise ValueError("Яркость должна быть от 20 до 130")
                BACKGROUND_PREFS.parent.mkdir(parents=True, exist_ok=True)
                tmp = BACKGROUND_PREFS.with_suffix(".tmp")
                tmp.write_text(json.dumps({"brightness": int(round(value))}), encoding="utf-8")
                tmp.replace(BACKGROUND_PREFS)
                return self.reply(200, json.dumps({"ok": True, "brightness": background_brightness()}).encode("utf-8"), "application/json")
            except (TypeError, ValueError, OSError) as exc:
                return self.reply(400, json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"), "application/json")
        if path == "/api/app/lan":
            ok, err = set_lan_enabled(d.get("enabled"))
            result = app_status()
            result["ok"] = ok
            result["error"] = err
            return self.reply(200 if ok else 503, json.dumps(result, ensure_ascii=False).encode("utf-8"), "application/json")
        elif path == "/api/ai/install":
            ok = start("install", job_install)
        elif path == "/api/ai/model" and d.get("name") in MODELS:
            ok = start("model", lambda: job_model(d["name"]), name=d["name"])
        elif path == "/api/ai/live":
            ok, err = live_set(d)
        elif path == "/api/ai/test":
            return self.reply(200, json.dumps(ai_test(d), ensure_ascii=False).encode(), "application/json")
        elif path == "/api/ai/cancel":
            CANCEL.set()
            ok = True
        elif path == "/api/dictionary/install":
            ok = start("dictionary", job_dictionary)
        elif path == "/api/dictionary/lookup":
            result = dictionary_lookup(d)
            return self.reply(200 if result.get("ok") else 400, json.dumps(result, ensure_ascii=False).encode("utf-8"), "application/json")
        else:
            return self.reply(404, b"not found")
        self.reply(200, json.dumps({"ok": ok, "error": err or ("" if ok else "занято другой задачей")}).encode(), "application/json")

    def do_DELETE(self):
        if not self.authorize_lan():
            return
        path = self.path.split("?")[0]
        if path == "/api/app/background":
            try:
                for old in BACKGROUND_DIR.glob("background.*"):
                    if old.is_file():
                        old.unlink(missing_ok=True)
                BACKGROUND_META.unlink(missing_ok=True)
                return self.reply(200, json.dumps({"ok": True}).encode("utf-8"), "application/json")
            except OSError as exc:
                return self.reply(500, json.dumps({"ok": False, "error": str(exc)}).encode("utf-8"), "application/json")
        if path == "/api/app/home-card":
            try:
                for old in HOME_CARD_DIR.glob("home-card.*"):
                    if old.is_file():
                        old.unlink(missing_ok=True)
                HOME_CARD_META.unlink(missing_ok=True)
                return self.reply(200, json.dumps({"ok": True, "home_card": home_card_info()}, ensure_ascii=False).encode("utf-8"), "application/json")
            except OSError as exc:
                return self.reply(500, json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"), "application/json")
        m = ID.match(path)
        if m:
            (BOOKS / m.group(1)).unlink(missing_ok=True)
            return self.reply(200, b"ok")
        self.reply(404, b"not found")

    def log_message(self, *a):
        pass


# ───────────── Словари и морфология ─────────────
def _dictionary_db():
    DICT_ROOT.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DICT_DB), timeout=12)
    con.execute("CREATE TABLE IF NOT EXISTS lookups (lang TEXT NOT NULL, word TEXT NOT NULL, payload TEXT NOT NULL, saved_at INTEGER NOT NULL, PRIMARY KEY(lang, word))")
    return con


def _ru_wordnet_ready():
    try:
        spec = importlib.util.find_spec("wiki_ru_wordnet")
        if spec is None or not spec.origin:
            return False
        package_dir = Path(spec.origin).resolve().parent
        return (package_dir / "database" / "wikiwordnet.db").is_file()
    except (ImportError, ValueError, OSError):
        return False


def _ru_morphology_dictionary_ready():
    # Check that the Russian lexicon package contains actual data files.
    try:
        spec = importlib.util.find_spec("pymorphy3_dicts_ru")
        if spec is None:
            return False
        import pymorphy3_dicts_ru
        get_path = getattr(pymorphy3_dicts_ru, "get_path", None)
        if callable(get_path):
            data_path = Path(get_path())
            return data_path.exists() and any(data_path.iterdir())
        origin = Path(spec.origin).resolve() if spec.origin else None
        if origin and origin.is_file():
            return origin.stat().st_size > 0
        return bool(spec.submodule_search_locations)
    except (ImportError, OSError, TypeError, ValueError):
        return False


def _dictionary_modules():
    activate_ai_venv()
    return {
        "pymorphy3": importlib.util.find_spec("pymorphy3") is not None,
        "pymorphy3_dicts_ru": _ru_morphology_dictionary_ready(),
        "wiki_ru_wordnet": _ru_wordnet_ready(),
        "nltk": importlib.util.find_spec("nltk") is not None,
    }


def _wordnet_ready():
    return ((DICT_NLTK / "corpora" / "wordnet.zip").is_file()
            or (DICT_NLTK / "corpora" / "wordnet" / "index.noun").is_file())


def dictionary_status():
    modules = _dictionary_modules()
    try:
        con = _dictionary_db()
        try:
            count = con.execute("SELECT COUNT(*) FROM lookups").fetchone()[0]
        finally:
            con.close()
    except Exception:
        count = 0
    return {
        "ru_morphology": bool(modules["pymorphy3"] and modules["pymorphy3_dicts_ru"]),
        "ru_dictionary": bool(modules["wiki_ru_wordnet"]),
        "en_wordnet": bool(modules["nltk"] and _wordnet_ready()),
        "packages": modules,
        "cached_entries": int(count),
        "nltk_data": str(DICT_NLTK),
        "install_job": dict(JOB) if JOB.get("kind") == "dictionary" else None,
    }


def _dictionary_install_plan(modules):
    # Install each optional component separately so a failure in one package
    # cannot prevent the Russian morphology and English WordNet from installing.
    plan = []
    for key, package in (
        ("pymorphy3", "pymorphy3"),
        ("pymorphy3_dicts_ru", "pymorphy3-dicts-ru"),
        ("nltk", "nltk"),
        ("wiki_ru_wordnet", "wiki-ru-wordnet"),
    ):
        if not modules.get(key):
            plan.append((key, package))
    return plan


def _verify_english_wordnet(nltk_module):
    if str(DICT_NLTK) not in nltk_module.data.path:
        nltk_module.data.path.insert(0, str(DICT_NLTK))
    from nltk.corpus import wordnet as wn
    wn.ensure_loaded()
    return bool(wn.synsets("book"))


def job_dictionary():
    # Install dictionary engines independently, retaining successful packages on partial failure.
    JOB["pct"] = None
    py = ensure_ai_venv()
    errors = []
    modules = _dictionary_modules()
    plan = _dictionary_install_plan(modules)
    total = max(1, len(plan) + 2)
    completed = 0

    for key, package in plan:
        JOB.update(pct=completed / total, msg="Устанавливаю %s…" % package)
        jlog("Отдельная установка пакета: " + package)
        rc = run_pip(py, ["--upgrade", "--prefer-binary", package])
        activate_ai_venv()
        modules = _dictionary_modules()
        if rc != 0 or not modules.get(key):
            detail = "%s не установился (pip exit %s)" % (package, rc)
            errors.append(detail)
            jlog("ОШИБКА: " + detail + ". Остальные словари продолжаю устанавливать.")
        else:
            jlog("Проверка пройдена: " + package)
        completed += 1

    activate_ai_venv()
    modules = _dictionary_modules()
    DICT_NLTK.mkdir(parents=True, exist_ok=True)
    os.environ["NLTK_DATA"] = str(DICT_NLTK)

    if modules.get("nltk"):
        try:
            import nltk
            try:
                _verify_english_wordnet(nltk)
            except Exception:
                JOB.update(pct=completed / total, msg="Скачиваю английский офлайн-словарь WordNet…")
                jlog("Загрузка корпуса WordNet (английские определения и синонимы)")
                ok = nltk.download("wordnet", download_dir=str(DICT_NLTK), quiet=True, raise_on_error=True)
                if not ok or not _wordnet_ready() or not _verify_english_wordnet(nltk):
                    raise RuntimeError("NLTK не смог открыть скачанный корпус WordNet")
            jlog("Английский WordNet проверен: доступны определения и синонимы.")
        except Exception as exc:
            errors.append("английский WordNet: %s" % str(exc)[:180])
            jlog("ОШИБКА: английский WordNet: " + str(exc)[:180])
    else:
        errors.append("nltk не установлен; английский WordNet недоступен")

    modules = _dictionary_modules()
    if modules.get("pymorphy3") and modules.get("pymorphy3_dicts_ru"):
        try:
            import pymorphy3
            morph = pymorphy3.MorphAnalyzer(lang="ru")
            parsed = morph.parse("книгами")
            if not parsed or parsed[0].normal_form != "книга":
                raise RuntimeError("проверочная форма «книгами» не нормализовалась в «книга»")
            jlog("Русская морфология проверена: «книгами» → «книга».")
        except Exception as exc:
            errors.append("русская морфология: %s" % str(exc)[:180])
            jlog("ОШИБКА: русская морфология: " + str(exc)[:180])
    else:
        errors.append("русская морфология или пакет словаря не установлен")

    modules = _dictionary_modules()
    if modules.get("wiki_ru_wordnet"):
        try:
            import wiki_ru_wordnet
            ru_db = Path(wiki_ru_wordnet.__file__).resolve().parent / "database" / "wikiwordnet.db"
            if not ru_db.is_file() or ru_db.stat().st_size < 1024:
                raise RuntimeError("не найдена полная база wikiwordnet.db")
            jlog("Русская база Wiki-Ru-WordNet проверена.")
        except Exception as exc:
            errors.append("русский WordNet: %s" % str(exc)[:180])
            jlog("ОШИБКА: русский WordNet: " + str(exc)[:180])
    else:
        errors.append("русская база Wiki-Ru-WordNet не установлена")

    if errors:
        raise RuntimeError("Не все компоненты словаря готовы. Успешно установленные части сохранены. " + " | ".join(errors))
    jlog("Готово: русская морфология, русский Wiki-Ru-WordNet и английский WordNet доступны офлайн.")


def _cached_dictionary(lang, word):
    try:
        con = _dictionary_db()
        try:
            row = con.execute("SELECT payload FROM lookups WHERE lang=? AND word=?", (lang, word)).fetchone()
            return json.loads(row[0]) if row else None
        finally:
            con.close()
    except Exception:
        return None


def _save_dictionary_cache(lang, word, payload):
    try:
        con = _dictionary_db()
        try:
            con.execute("INSERT OR REPLACE INTO lookups(lang, word, payload, saved_at) VALUES(?,?,?,?)",
                        (lang, word, json.dumps(payload, ensure_ascii=False), int(time.time())))
            con.commit()
        finally:
            con.close()
    except Exception:
        pass


def _wiktionary_lookup(lang, word):
    host = "ru.wiktionary.org" if lang == "ru" else "en.wiktionary.org"
    url = "https://%s/api/rest_v1/page/definition/%s" % (host, quote(word, safe=""))
    req = urllib.request.Request(url, headers={"User-Agent": "Folio/1.0 (desktop dictionary; contact: local-app)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as response:
        data = json.loads(response.read().decode("utf-8", "replace"))
    result = []
    if isinstance(data, dict):
        for part, blocks in data.items():
            if not isinstance(blocks, list):
                continue
            for block in blocks:
                for item in (block.get("definitions") or []):
                    definition = re.sub(r"<[^>]+>", "", str(item.get("definition") or "")).strip()
                    examples = [re.sub(r"<[^>]+>", "", str(x.get("text") or "")).strip() for x in (item.get("parsedExamples") or [])[:2]]
                    if definition:
                        result.append({"part": str(block.get("partOfSpeech") or part), "definition": definition, "examples": [x for x in examples if x]})
    if not result:
        # A plain-text extract is a safe fallback when the REST definitions endpoint
        # does not expose a page's language section in its structured response.
        api_url = "https://%s/w/api.php?action=query&prop=extracts&explaintext=1&exchars=1800&format=json&titles=%s" % (host, quote(word, safe=""))
        api_req = urllib.request.Request(api_url, headers={"User-Agent": "Folio/1.0 desktop dictionary"})
        with urllib.request.urlopen(api_req, timeout=8) as response:
            api_data = json.loads(response.read().decode("utf-8", "replace"))
        pages = ((api_data.get("query") or {}).get("pages") or {})
        for page in pages.values():
            extract = re.sub(r"\s+", " ", str(page.get("extract") or "")).strip()
            if extract:
                result.append({"part": "Статья Викисловаря", "definition": extract[:1800], "examples": []})
                break
    return result[:8]


def _get_ru_wordnet():
    """Load the optional Russian Wiktionary-based lexical graph once per process."""
    global _RU_WORDNET
    if _RU_WORDNET is not None:
        return _RU_WORDNET
    with _RU_WORDNET_LOCK:
        if _RU_WORDNET is None:
            from wiki_ru_wordnet import WikiWordnet
            _RU_WORDNET = WikiWordnet()
    return _RU_WORDNET


def _clean_ru_wordnet_definition(raw):
    """Turn the legacy WordNet record into readable Russian text + examples."""
    raw = str(raw or "").strip()
    fields = raw.split("~")
    # wiki-ru-wordnet stores: lemma~lang~page~lang~definition~source-id~sense-id
    if len(fields) >= 5 and fields[1] == "ru":
        raw = fields[4]
    examples = []

    def template(match):
        body = match.group(1).strip()
        name, sep, value = body.partition("|")
        name = name.strip().lower()
        value = value.strip()
        if name in {"пример", "прим", "цитата"} and value:
            cleaned = re.sub(r"\{\{([^{}]*)\}\}", lambda m: m.group(1).split("|", 1)[-1], value)
            cleaned = re.sub(r"\[\[([^]|]+)\|([^]]+)\]\]", r"\2", cleaned)
            cleaned = re.sub(r"\[\[([^]]+)\]\]", r"\1", cleaned)
            cleaned = re.sub(r"<[^>]+>", "", cleaned)
            cleaned = re.sub(r"\s+", " ", cleaned).strip(" |,;:")
            if cleaned:
                examples.append(cleaned[:360])
            return ""
        if name in {"выдел", "выделение", "жирный", "курсив"} and value:
            return value
        if name in {"п.", "разг.", "перен.", "зоол.", "ботан.", "бирж.", "сокр.", "устар.", "обл.", "неодобр."}:
            return ""
        return value if sep and value else ""

    # Iterative passes handle the simple nested templates commonly found in the source.
    for _ in range(8):
        updated = re.sub(r"\{\{([^{}]*)\}\}", template, raw)
        if updated == raw:
            break
        raw = updated
    raw = re.sub(r"\[\[([^]|]+)\|([^]]+)\]\]", r"\2", raw)
    raw = re.sub(r"\[\[([^]]+)\]\]", r"\1", raw)
    raw = re.sub(r"<[^>]+>", "", raw)
    raw = re.sub(r"\{\{[^}]*\}\}|\}\}", "", raw)
    raw = re.sub(r"\s+", " ", raw).strip(" \t\r\n.,;:")
    return raw, list(dict.fromkeys(examples))[:2]


def _lookup_ru_wordnet(lemma):
    """Return offline definitions for a normalized Russian lemma."""
    wordnet = _get_ru_wordnet()
    try:
        synsets = wordnet.get_synsets(lemma.lower())
    except Exception:
        synsets = []
    output = []
    for i, synset in enumerate(synsets[:8], 1):
        words = list(synset.get_words())
        selected = next((w for w in words if w.lemma().lower() == lemma.lower()), None)
        if selected is None and words:
            selected = words[0]
        if selected is None:
            continue
        definition, examples = _clean_ru_wordnet_definition(selected.definition())
        if not definition:
            continue
        synonyms = [w.lemma() for w in words if w.lemma().lower() != lemma.lower()]
        output.append({
            "part": "значение %d" % i,
            "definition": definition,
            "examples": examples,
            "synonyms": list(dict.fromkeys(synonyms))[:10],
        })
    return output


_MORPH = None
_MORPH_LOCK = threading.Lock()


def _get_morph():
    """pymorphy3.MorphAnalyzer тяжёлый: создаём один раз, а не при каждом запросе слова."""
    global _MORPH
    if _MORPH is None:
        with _MORPH_LOCK:
            if _MORPH is None:
                import pymorphy3
                _MORPH = pymorphy3.MorphAnalyzer(lang="ru")
    return _MORPH


def dictionary_lookup(req):
    raw = str((req or {}).get("word") or "").strip()
    raw = raw[:100]
    m = re.search(r"[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё'’\-]*", raw)
    if not m:
        return {"ok": False, "error": "Выдели одно слово, чтобы открыть словарь."}
    word = m.group(0)
    lang = "ru" if re.search(r"[А-Яа-яЁё]", word) else "en"
    cached = _cached_dictionary(lang, word.casefold())
    if cached:
        cached["cached"] = True
        return cached

    lemma, morphology, definitions, examples, source = word, [], [], [], ""
    modules = _dictionary_modules()
    if lang == "ru":
        if modules["pymorphy3"] and modules["pymorphy3_dicts_ru"]:
            try:
                parsed = _get_morph().parse(word)
                for item in parsed[:3]:
                    morphology.append({"lemma": item.normal_form, "pos": str(item.tag.POS or "не определено"), "grammemes": str(item.tag), "score": round(float(item.score), 3)})
                if morphology:
                    lemma = morphology[0]["lemma"]
            except Exception as exc:
                morphology = [{"lemma": word, "pos": "ошибка анализа", "grammemes": str(exc)[:120]}]
        cached_lemma = _cached_dictionary(lang, lemma.casefold()) if lemma.casefold() != word.casefold() else None
        if cached_lemma:
            cached_lemma["word"] = word
            cached_lemma["lemma"] = lemma
            cached_lemma["morphology"] = morphology
            cached_lemma["cached"] = True
            return cached_lemma
        if modules.get("wiki_ru_wordnet"):
            try:
                for candidate in dict.fromkeys([lemma] + [m["lemma"] for m in morphology if m.get("lemma")]):
                    definitions = _lookup_ru_wordnet(candidate)
                    if definitions:
                        lemma = candidate
                        source = "Wiki-Ru-WordNet (оффлайн)"
                        break
            except Exception:
                definitions = []
    elif lang == "en" and modules["nltk"] and _wordnet_ready():
        try:
            import nltk
            nltk.data.path.insert(0, str(DICT_NLTK))
            from nltk.corpus import wordnet as wn
            from nltk.stem import WordNetLemmatizer
            wnl = WordNetLemmatizer()
            lemmas = []
            for pos in ("n", "v", "a", "r"):
                candidate = wnl.lemmatize(word.lower(), pos)
                if candidate not in lemmas:
                    lemmas.append(candidate)
            found = []
            for candidate in lemmas:
                synsets = wn.synsets(candidate)
                if synsets:
                    lemma = candidate
                    found = synsets
                    break
            for syn in found[:6]:
                definitions.append({"part": str(syn.pos()), "definition": syn.definition(), "examples": syn.examples()[:2], "synonyms": syn.lemma_names()[:6]})
            if found:
                source = "Open English WordNet"
                morphology = [{"lemma": lemma, "pos": "lemma", "grammemes": "English morphological normalization"}]
        except LookupError:
            pass
        except Exception:
            pass

    # The cache contains already-viewed articles; they remain available without internet.
    if not definitions:
        for candidate in dict.fromkeys([word, lemma]):
            try:
                definitions = _wiktionary_lookup(lang, candidate)
                if definitions:
                    source = "Wiktionary"
                    break
            except Exception:
                continue
    if definitions:
        for block in definitions:
            examples.extend(block.get("examples") or [])

    payload = {
        "ok": True, "word": word, "lemma": lemma, "language": lang,
        "morphology": morphology, "definitions": definitions,
        "examples": examples[:8], "source": source or ("Офлайн-словарь не нашёл статью" if lang == "ru" and modules.get("wiki_ru_wordnet") else ("Словари ещё не загружены" if not modules["nltk"] else "Wiktionary недоступен")),
        "cached": False,
        "offline_note": "Определения этого слова будут доступны офлайн после сохранения в кэш." if definitions and source == "Wiktionary" else "",
        "install": dictionary_status(),
    }
    if definitions:
        _save_dictionary_cache(lang, word.casefold(), payload)
        if lemma.casefold() != word.casefold():
            _save_dictionary_cache(lang, lemma.casefold(), payload)
    return payload


def _route_ipv4():
    """Return the local IPv4 selected by the OS default route, without sending data."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 53))
        value = sock.getsockname()[0]
        ip = ipaddress.ip_address(value)
        return value if ip.version == 4 and ip.is_private and not ip.is_loopback and not ip.is_link_local else None
    except OSError:
        return None
    finally:
        sock.close()


def _is_folio_wifi_ipv4(value):
    """Folio phone access intentionally advertises only 192.168.x.x addresses.

    In particular, never advertise 172.x WSL/Hyper-V/Docker/VM addresses:
    these are not the Wi-Fi address the user enters on their phone.
    """
    try:
        ip = ipaddress.ip_address(str(value).strip())
        return ip.version == 4 and ip in ipaddress.ip_network("192.168.0.0/16")
    except ValueError:
        return False


def _powershell_wifi_addresses():
    """Windows fallback if psutil cannot enumerate adapters in a frozen build."""
    if os.name != "nt":
        return []
    script = r"""
$items = @(
  Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
  Where-Object { $_.IPAddress -like '192.168.*' -and $_.AddressState -eq 'Preferred' } |
  ForEach-Object {
    $adapter = Get-NetAdapter -InterfaceIndex $_.InterfaceIndex -ErrorAction SilentlyContinue
    if ($adapter -and $adapter.Status -eq 'Up' -and $adapter.HardwareInterface -and
        $adapter.InterfaceDescription -notmatch 'Virtual|Hyper-V|WSL|VMware|VirtualBox|TAP|TUN|VPN|Loopback') {
      [pscustomobject]@{ ip=$_.IPAddress; prefix=[int]$_.PrefixLength; interface=$_.InterfaceAlias }
    }
  }
)
$items | ConvertTo-Json -Compress
"""
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, text=True, timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode != 0 or not result.stdout.strip():
            return []
        payload = json.loads(result.stdout)
        if isinstance(payload, dict):
            payload = [payload]
        records = []
        for item in payload or []:
            ip = str(item.get("ip", ""))
            prefix = int(item.get("prefix", 24))
            if _is_folio_wifi_ipv4(ip) and 16 <= prefix <= 30:
                network = ipaddress.ip_interface(f"{ip}/{prefix}").network
                records.append({"ip": ip, "interface": str(item.get("interface") or "Wi-Fi"),
                                "netmask": str(network.netmask), "network": str(network),
                                "virtual": False, "route": ip == _route_ipv4()})
        return records
    except Exception:
        return []


def lan_addresses():
    """Return only physical 192.168.x.x LAN addresses suitable for a phone.

    WSL/Hyper-V/Docker/VPN addresses in 172.x or other private ranges are
    deliberately excluded. If no 192.168.x.x adapter is found, the app shows
    a clear diagnostic instead of printing a misleading virtual address.
    """
    route_ip = _route_ipv4()
    records = []
    virtual_words = ("virtual", "vethernet", "wsl", "hyper-v", "docker", "vmware",
                     "virtualbox", "loopback", "bluetooth", "tap", "tun", "wireguard",
                     "tailscale", "zerotier", "openvpn", "vpn", "host-only", "container")
    try:
        import psutil
        stats = psutil.net_if_stats()
        for name, entries in psutil.net_if_addrs().items():
            st = stats.get(name)
            if st is not None and not st.isup:
                continue
            if any(word in name.casefold() for word in virtual_words):
                continue
            for entry in entries:
                if entry.family != socket.AF_INET or not entry.address or not entry.netmask:
                    continue
                if not _is_folio_wifi_ipv4(entry.address):
                    continue
                try:
                    network = ipaddress.ip_interface(f"{entry.address}/{entry.netmask}").network
                except ValueError:
                    continue
                if network.prefixlen < 16 or network.prefixlen > 30:
                    continue
                records.append({"ip": str(entry.address), "interface": name, "netmask": entry.netmask,
                                "network": str(network), "virtual": False, "route": str(entry.address) == route_ip})
    except Exception:
        records = []

    # Do not add a generic default-route fallback here: it can be a 172.x WSL
    # interface. Use the Windows adapter API as a strict 192.168-only fallback.
    if not records:
        records = _powershell_wifi_addresses()

    def rank(item):
        name = str(item.get("interface", "")).casefold()
        wifi = any(word in name for word in ("wi-fi", "wifi", "wireless", "wlan", "беспровод"))
        ethernet = "ethernet" in name or "ethernet" == name
        return (0 if item["route"] else 1, 0 if wifi else 1 if ethernet else 2, item["ip"])

    unique = {}
    for item in sorted(records, key=rank):
        unique.setdefault(item["ip"], item)
    return list(unique.values())


def lan_ip():
    """Return a phone-reachable 192.168.x.x address; never return 172.x."""
    values = lan_addresses()
    return values[0]["ip"] if values else None


def lan_peer_is_local(peer):
    """Allow plain-IP access only from the same selected 192.168 LAN subnet."""
    try:
        client = ipaddress.ip_address(peer)
        if client.version != 4 or not _is_folio_wifi_ipv4(client):
            return False
        for item in lan_addresses():
            try:
                local = ipaddress.ip_address(item["ip"])
                network = ipaddress.ip_network(item["network"], strict=False)
            except (KeyError, ValueError):
                continue
            if client in network and client != local:
                return True
    except Exception:
        return False
    return False

def make_server(host, port):
    srv = ThreadingHTTPServer((host, int(port)), Handler)
    srv.daemon_threads = True
    return srv


def start_background_tasks():
    threading.Thread(target=fetch_sizes, daemon=True, name="Folio-model-sizes").start()


def stop_all_servers():
    set_lan_enabled(False)


if __name__ == "__main__":
    start_background_tasks()
    srv = make_server("0.0.0.0", PORT)
    APP_CONTROL["internal_port"] = PORT
    print(f"Folio: http://localhost:{PORT}")
    ip = lan_ip()
    if ip:
        print(f"С телефона (та же Wi-Fi сеть): http://{ip}:{PORT}")
    print("Остановить: Ctrl+C")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
