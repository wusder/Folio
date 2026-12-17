"""Folio Desktop — native Windows shell around the Folio reader and local API."""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import server


def choose_internal_server():
    """Use a stable loopback port so WebView localStorage survives restarts."""
    config_file = server.DATA / "desktop-runtime.json"
    preferred = 38173
    try:
        saved = json.loads(config_file.read_text(encoding="utf-8"))
        candidate = int(saved.get("internal_port", preferred))
        if 1024 <= candidate <= 65535:
            preferred = candidate
    except Exception:
        pass

    candidates = [preferred] + [p for p in range(38173, 38193) if p != preferred]
    last_error = None
    for port in candidates:
        try:
            httpd = server.make_server("127.0.0.1", port)
            server.APP_CONTROL["internal_port"] = port
            config_file.write_text(json.dumps({"internal_port": port}), encoding="utf-8")
            return httpd, port
        except OSError as exc:
            last_error = exc
    raise RuntimeError(f"Не удалось запустить внутренний сервер Folio на 127.0.0.1: {last_error}")


def show_error(title: str, message: str) -> None:
    """Show a visible error even in a windowed frozen build without Tk."""
    log_path = None
    try:
        log_dir = server.DATA / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / "startup.log"
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write("\n[%s] %s\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), title, message))
        message += "\n\nДиагностика сохранена: %s" % log_path
    except Exception:
        pass
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
            return
        except Exception:
            pass
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title, message)
        root.destroy()
    except Exception:
        print(title + ": " + message, file=sys.stderr)


def run_bundle_diagnostics() -> int:
    """Smoke-test the frozen one-folder build without opening the GUI."""
    import importlib
    import platform

    checks = []

    def record(name: str, fn) -> None:
        try:
            detail = fn()
            checks.append({"name": name, "ok": True, "detail": str(detail or "OK")})
        except Exception as exc:
            checks.append({"name": name, "ok": False, "detail": f"{type(exc).__name__}: {exc}"})

    def check_file(path: Path, minimum: int = 1):
        if not path.is_file():
            raise FileNotFoundError(str(path))
        if path.stat().st_size < minimum:
            raise RuntimeError(f"Файл слишком мал или повреждён: {path}")
        return f"{path} ({path.stat().st_size} bytes)"

    def check_frozen_python():
        import struct
        if not getattr(sys, "frozen", False):
            raise RuntimeError("Запущена исходная версия Python, а не собранный Folio.exe.")
        if sys.version_info[:2] != (3, 13):
            raise RuntimeError(f"Ожидался Python 3.13, получен {sys.version.split()[0]}.")
        if struct.calcsize("P") != 8:
            raise RuntimeError("Ожидался 64-битный Python.")
        return f"{platform.python_implementation()} {sys.version.split()[0]} / 64-bit frozen"

    record("frozen_python", check_frozen_python)
    record("bundled_index", lambda: check_file(server.ASSET_ROOT / "index.html", 10000))
    record("pageflip_library", lambda: check_file(server.ASSET_ROOT / "assets" / "page-flip.browser.js", 20000))
    record("pageflip_license", lambda: check_file(server.ASSET_ROOT / "assets" / "PAGE_FLIP_LICENSE.txt", 300))

    for module_name in ("webview", "clr_loader", "pythonnet", "psutil", "numpy", "av", "sherpa_onnx"):
        record(f"import_{module_name}", lambda name=module_name: importlib.import_module(name).__name__)

    def writable_data_dir():
        server.DATA.mkdir(parents=True, exist_ok=True)
        probe = server.DATA / (".folio-build-smoke-" + str(os.getpid()))
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return str(server.DATA)

    record("writable_user_data", writable_data_dir)

    report = {
        "mode": "frozen-build-smoke-test",
        "executable": sys.executable,
        "asset_root": str(server.ASSET_ROOT),
        "data_dir": str(server.DATA),
        "checks": checks,
    }
    log_path = None
    try:
        log_dir = server.DATA / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / "build-smoke.json"
        log_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

    failures = [item for item in checks if not item["ok"]]
    if failures:
        details = "\n".join(f"• {item['name']}: {item['detail']}" for item in failures)
        if log_path:
            details += f"\n\nПолный отчёт: {log_path}"
        show_error("Folio — проверка собранного EXE не пройдена", details)
        return 3
    return 0


def main() -> int:
    if "--diagnose" in sys.argv:
        return run_bundle_diagnostics()

    try:
        import webview
    except Exception as exc:
        show_error("Folio — ошибка запуска", f"Не удалось загрузить встроенное окно приложения.\n\n{exc}")
        return 2

    httpd = None
    thread = None
    try:
        httpd, port = choose_internal_server()
        thread = threading.Thread(target=httpd.serve_forever, name="Folio-Internal-HTTP", daemon=True)
        thread.start()
        server.start_background_tasks()

        # Keep the native WebView profile outside PyInstaller's temporary folder.
        profile = server.DATA / "webview-profile"
        profile.mkdir(parents=True, exist_ok=True)

        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.create_window(
            "Folio",
            url=f"http://127.0.0.1:{port}/",
            width=1360,
            height=920,
            min_size=(900, 650),
            resizable=True,
            background_color="#f4f4f6",
            text_select=True,
            zoomable=False,
            confirm_close=False,
        )
        # Private mode is disabled intentionally: WebView settings (including the
        # chosen classic/modern appearance) must be retained between app launches.
        webview.start(gui="edgechromium", debug=False, private_mode=False, storage_path=str(profile))
        return 0
    except Exception as exc:
        show_error(
            "Folio — не удалось открыть окно",
            "Не удалось запустить встроенное окно Folio.\n\n"
            f"{type(exc).__name__}: {exc}\n\n"
            "На Windows требуется Microsoft Edge WebView2 Runtime. "
            "Установите его, затем запустите Folio снова.",
        )
        return 1
    finally:
        try:
            server.stop_all_servers()
        except Exception:
            pass
        if httpd is not None:
            try:
                httpd.shutdown()
                httpd.server_close()
            except Exception:
                pass
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.5)


if __name__ == "__main__":
    raise SystemExit(main())
