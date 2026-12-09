"""Windows release updater. Runs with the base Python, outside the managed environment."""
import ctypes
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen
import webbrowser
from zipfile import ZipFile

REPO = "EgorKorotaev/agent-voice"
API = f"https://api.github.com/repos/{REPO}/releases"
EXE = Path("dist/desktop/AgentVoice.Desktop.exe")


def message(text, flags=0):
    return ctypes.windll.user32.MessageBoxW(None, text, "Agent Voice", flags | 0x10000)


def release(which):
    with urlopen(Request(f"{API}/{which}", headers={"User-Agent": "AgentVoice-Updater"}), timeout=30) as r:
        return json.load(r)


def version(tag):
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise ValueError(f"Неизвестный формат версии {tag}")
    return tuple(map(int, tag[1:].split(".")))


def asset(info):
    tag = info["tag_name"]
    version(tag)
    name = f"Agent-Voice-{tag[1:]}-windows-x64.zip"
    item = next((a for a in info["assets"] if a["name"] == name), None)
    if not item or not re.fullmatch(r"sha256:[0-9a-f]{64}", item.get("digest") or ""):
        raise ValueError("У релиза отсутствует Windows-архив с SHA-256.")
    return name, item


def download(info, folder):
    name, item = asset(info)
    path = folder / name
    url = f"https://github.com/{REPO}/releases/download/{info['tag_name']}/{name}"
    with urlopen(url, timeout=90) as r, path.open("xb") as f:
        shutil.copyfileobj(r, f)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != item["digest"][7:]:
            raise ValueError("Контрольная сумма архива не совпала.")
    return path


def entries(archive):
    result = {}
    seen = set()
    for entry in archive.infolist():
        if entry.is_dir():
            continue
        path = PureWindowsPath(entry.filename)
        if (path.anchor or not path.parts or ".." in path.parts or
                any(":" in p or p.endswith((" ", ".")) or PureWindowsPath(p).is_reserved() for p in path.parts)):
            raise ValueError(f"Недопустимый путь {path}")
        if (path in seen or path.parts[0].lower() in {".venv", ".runtime", ".git", "models"} or
                any(p.lower().startswith(".env") or p.lower().endswith(".exe.webview2") for p in path.parts)):
            raise ValueError(f"Недопустимый файл релиза {path}")
        seen.add(path)
        result[path] = entry
    if EXE not in result or Path("setup.ps1") not in result:
        raise ValueError("Неполный Windows-архив.")
    return result


def changes(root, old, new):
    before, after = entries(old), entries(new)
    for path in sorted(before.keys() | after.keys()):
        dest = root / path
        if any(p.is_symlink() or p.is_junction() for p in [dest, *dest.parents] if p != root.parent):
            raise ValueError(f"Ссылка в пути установки: {path}")
        if path in before and path in after and old.read(before[path]) == new.read(after[path]):
            continue
        if dest.exists() and (path not in before or not dest.is_file() or dest.read_bytes() != old.read(before[path])):
            raise ValueError(f"Сохранён локальный файл {path}. Обновите установку вручную.")
        if path in before and not dest.exists():
            raise ValueError(f"Локально удалён файл {path}. Обновите установку вручную.")
        yield path, after.get(path)


def prepare(root, current):
    latest = release("latest")
    tag = latest["tag_name"]
    if version(tag) <= version(current):
        message(f"Установлена актуальная версия {current[1:]}.")
        return
    page = f"https://github.com/{REPO}/releases/tag/{tag}"
    notes = (latest.get("body") or "")[:3000]
    if any((p / ".git").exists() for p in [root, *root.parents]):
        if message(f"Доступна версия {tag[1:]}.\n\n{notes}\n\nЭто рабочая копия Git. Открыть релиз?", 4) == 6:
            webbrowser.open(page)
        return
    old = release(f"tags/{current}")
    size = sum(asset(i)[1]["size"] for i in [old, latest]) / 1048576
    if message(f"Доступна версия {tag[1:]}.\n\n{notes}\n\nЗагрузка для сравнения и обновления: {size:.1f} МБ. Обновить и перезапустить?", 4) != 6:
        return
    folder = Path(tempfile.mkdtemp(prefix=".agent-voice-update-", dir=root.parent))
    try:
        with ZipFile(download(old, folder)) as a, ZipFile(download(latest, folder)) as b:
            changed = list(changes(root, a, b))
            for path, entry in changed:
                if entry:
                    target = folder / "new" / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(b.read(entry))
            (folder / "plan.json").write_text(json.dumps([str(p) for p, _ in changed]))
        shutil.copyfile(__file__, folder / "update.py")
        print(json.dumps([str(folder), sys._base_executable]), flush=True)
    except BaseException:
        shutil.rmtree(folder)
        raise


def install(root):
    subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    str(root / "setup.ps1"), "-UsePrebuiltTray", "-Updating"], cwd=root, check=True)


def launch(root, ready=None):
    env = os.environ.copy()
    env["AGENT_VOICE_UPDATE_LAUNCH"] = "1"
    if ready:
        env["AGENT_VOICE_UPDATE_READY"] = str(ready)
    return subprocess.Popen([root / EXE], cwd=root, env=env)


def apply(root, folder, verify):
    moved, added = [], []
    env = root / ".venv"
    saved_env = folder / "old-venv"
    fresh_env = False
    try:
        # Revalidate against both official archives after the tray has exited.
        archives = sorted(folder.glob("*.zip"), key=lambda p: version("v"+p.name.split("-")[2]))
        with ZipFile(archives[0]) as a, ZipFile(archives[1]) as b:
            plan = [str(p) for p, _ in changes(root, a, b)]
        if plan != json.loads((folder / "plan.json").read_text()):
            raise ValueError("Папка установки изменилась во время загрузки.")
        for path in map(Path, plan):
            dest = root / path
            backup = folder / "previous" / path
            if dest.exists():
                backup.parent.mkdir(parents=True, exist_ok=True)
                dest.rename(backup)
                moved.append((backup, dest))
            incoming = folder / "new" / path
            if incoming.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                incoming.rename(dest)
                added.append(dest)
        env.rename(saved_env)
        fresh_env = True
        install(root)
        verify(root, folder)
    except BaseException:
        if fresh_env:
            if env.exists():
                env.rename(folder / "failed-venv")
            saved_env.rename(env)
        for dest in reversed(added):
            dest.unlink()
        for backup, dest in reversed(moved):
            backup.rename(dest)
        raise


def verify_start(root, folder):
    ready = folder / "ready"
    proc = launch(root, ready)
    for _ in range(120):
        if proc.poll() is not None:
            break
        if ready.exists():
            return
        time.sleep(0.5)
    if proc.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], check=True)
        proc.wait()
    raise RuntimeError("Новая версия не смогла запустить голосовой сервис.")


if __name__ == "__main__":
    action, location, arg = sys.argv[1:]
    root = Path(location).resolve()
    try:
        if action == "prepare":
            prepare(root, arg)
        else:
            folder = Path(__file__).resolve().parent
            # Open the process handle before acknowledging handoff.
            kernel = ctypes.windll.kernel32
            kernel.CreateMutexW.restype = ctypes.c_void_p
            mutex = kernel.CreateMutexW(None, False, r"Local\AgentVoice.Update")
            if not mutex or kernel.GetLastError() == 183:
                raise RuntimeError("Уже выполняется обновление.")
            handle = kernel.OpenProcess(0x100000, False, int(arg))
            if not handle:
                raise RuntimeError("Не удалось дождаться завершения Agent Voice.")
            (folder / "waiting").touch()
            if kernel.WaitForSingleObject(handle, 120000) != 0:
                raise RuntimeError("Agent Voice не завершился.")
            kernel.CloseHandle(handle)
            try:
                apply(root, folder, verify_start)
            except Exception:
                launch(root)
                raise
            os.chdir(root.parent)
            shutil.rmtree(folder, ignore_errors=True)
    except Exception as exc:
        message(f"Обновление не выполнено.\n\n{exc}", 16)
        sys.exit(1)

