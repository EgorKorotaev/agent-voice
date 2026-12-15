"""Build local release artifacts from a reviewed Git checkout. Never uploads files."""
from pathlib import Path
import hashlib
import os
import subprocess
import tarfile
import tempfile
import tomllib
import zipfile


def main():
    root=Path(__file__).resolve().parents[1]
    os.chdir(root)
    if b"\r" in Path("setup.sh").read_bytes():
        raise ValueError("Check out setup.sh with LF line endings before packaging.")
    version=tomllib.loads(Path("pyproject.toml").read_text("utf-8"))["project"]["version"]
    prefix="Agent-Voice-"+version
    files=[Path(n) for n in subprocess.check_output(["git","ls-files","-z"]).decode().split("\0") if n]
    for path in files:
        if path.is_symlink() or path.suffix in {".pt",".ogg",".wav",".sqlite",".env"}:
            raise ValueError(path)
    out=Path("dist")
    out.mkdir(exist_ok=True)
    linux=out/(prefix+"-linux-x86_64.tar.gz")
    with tarfile.open(linux,"w:gz") as archive:
        for path in files:
            meta=archive.gettarinfo(str(path),arcname=prefix+"/"+path.as_posix())
            meta.uid=meta.gid=0
            meta.uname=meta.gname=""
            meta.mode=0o755 if path.name=="setup.sh" else 0o644
            with path.open("rb") as f:
                archive.addfile(meta,f)
    packages=[linux]
    if os.name=="nt":
        win=out/(prefix+"-windows-x64.zip")
        cache=Path(os.environ.get("NUGET_PACKAGES",Path.home()/".nuget/packages"))
        with tempfile.TemporaryDirectory() as work:
            stage=Path(work)/"desktop"
            subprocess.run(["dotnet","publish","windows/AgentVoice.Desktop","-c","Release",
                "-r","win-x64","--self-contained","true","-p:DebugType=None","-p:DebugSymbols=false",
                "-o",str(stage),"--nologo"],check=True)
            with zipfile.ZipFile(win,"w",compression=zipfile.ZIP_DEFLATED) as z:
                for path in files:
                    z.write(path,path.as_posix())
                for path in sorted(stage.rglob("*")):
                    if path.is_file():
                        z.write(path,"dist/desktop/"+path.relative_to(stage).as_posix())
                for name,ver,notices in [
                    ("microsoft.web.webview2","1.0.3179.45",["LICENSE.txt","NOTICE.txt"]),
                    ("microsoft.windowsdesktop.app.runtime.win-x64","8.0.30",["LICENSE"]),
                    ("microsoft.netcore.app.runtime.win-x64","8.0.30",["LICENSE.TXT","THIRD-PARTY-NOTICES.TXT"]),
                ]:
                    for notice in notices:
                        z.write(cache/name/ver/notice,f"licenses/{name}-{ver}/{notice}")
        packages.append(win)
    with (out/"SHA256SUMS.txt").open("w",encoding="ascii",newline="\n") as checks:
        for p in packages:
            with p.open("rb") as f:
                checks.write(hashlib.file_digest(f,"sha256").hexdigest()+"  "+p.name+"\n")


if __name__=="__main__":
    main()
