import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import os

spec = importlib.util.spec_from_file_location("voice_update", Path(__file__).resolve().parents[1] / "windows/update.py")
update = importlib.util.module_from_spec(spec)
spec.loader.exec_module(update)


@unittest.skipUnless(os.name == "nt", "Windows release layout")
class ReleaseUpdateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "Agent Voice"
        self.stage = Path(temp.name) / "update"
        self.stage.mkdir()
        self.root.mkdir()
        self.old = {"setup.ps1": b"old setup", str(update.EXE): b"old exe", "retired": b"old"}
        self.new = {"setup.ps1": b"new setup", str(update.EXE): b"new exe", "added": b"new"}
        self.locals = {".env": b"local", ".runtime/options.json": b"custom",
                       "dist/desktop/AgentVoice.Desktop.exe.WebView2/preferences": b"web profile"}
        for path, data in (self.old | self.locals | {".venv/token": b"old env"}).items():
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        for tag, files in [("1.0.0", self.old), ("1.1.0", self.new)]:
            with ZipFile(self.stage / f"Agent-Voice-{tag}-windows-x64.zip", "w") as archive:
                for path, data in files.items():
                    archive.writestr(path, data)
        a, b = sorted(self.stage.glob("*.zip"))
        with ZipFile(a) as old, ZipFile(b) as new:
            plan = list(update.changes(self.root, old, new))
        for path, entry in plan:
            if entry:
                file = self.stage / "new" / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(self.new[str(path)])
        (self.stage / "plan.json").write_text(json.dumps([str(path) for path, _ in plan]))

    def run_update(self, verify):
        with patch.object(update, "install", lambda root: (root / ".venv").mkdir()):
            update.apply(self.root, self.stage, verify)
        self.check_files(self.locals)

    def check_files(self, expected):
        for path, data in expected.items():
            self.assertEqual((self.root / path).read_bytes(), data, path)

    def test_install(self):
        self.run_update(lambda *_: None)
        self.check_files(self.new)
        self.assertFalse((self.root / "retired").exists())

    def test_rollback_after_start_failure(self):
        def fail(*_):
            raise RuntimeError("startup failed")
        with self.assertRaises(RuntimeError):
            self.run_update(fail)
        self.check_files(self.old | self.locals | {".venv/token": b"old env"})
        self.assertFalse((self.root / "added").exists())

    def test_conflict_after_download(self):
        (self.root / "setup.ps1").write_bytes(b"edited")
        with self.assertRaises(ValueError):
            self.run_update(lambda *_: None)
        self.check_files(self.locals | {"setup.ps1": b"edited", ".venv/token": b"old env"})

