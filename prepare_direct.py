"""Stage the pinned Muse Direct pilot, or install it with explicit confirmation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile
import argparse
import hashlib
import shutil
import subprocess
import sys

from muse_direct import IMAGE, validate

RUN = "50906966283"
REPO = "LabDogX/AgentDeck-Muse"
SHA256 = "8d5d979ef9b1348478f6ae2697d012b9c02a1b0aa8f46699f09c043b63ba9fb5"
BASE = Path(__file__).resolve().parent
RELEASE = "Muse-Direct-0.3.0-test1"
PAYLOAD = (IMAGE, "SHA256SUMS", "LICENSE-Meta")
SCRIPTS = ("muse_direct.py", "flash_ips35.py", "DIRECT.md", "Arduino_GFX.txt")


def verify(folder):
    if validate(folder / IMAGE) != SHA256:
        raise ValueError("Unexpected build. Use the exact release listed in this script.")


def unpack(archive, dest):
    with ZipFile(archive) as z:
        for name in PAYLOAD:
            entry = z.getinfo(name)
            if not 0 < entry.file_size <= 0x420000:
                raise ValueError("Invalid file size")
            (dest / name).write_bytes(z.read(entry))


def stage(dest, archive=None):
    if dest.exists():
        verify(dest)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent, prefix="muse-stage-") as temp:
        folder = Path(temp)
        local = BASE / "dist-download" / RELEASE
        if archive:
            unpack(archive, folder)
        elif (local / IMAGE).is_file():
            for name in PAYLOAD:
                shutil.copyfile(local / name, folder / name)
        else:
            print("Downloading the fixed Muse Direct build via GitHub CLI...", flush=True)
            subprocess.run(["gh", "run", "download", RUN, "--repo", REPO, "--name",
                            "Muse-Direct-IPS35", "--dir", str(folder)], check=True)
        verify(folder)
        dest.mkdir()
        for name in PAYLOAD:
            shutil.copyfile(folder / name, dest / name)
        for name in SCRIPTS:
            shutil.copyfile(BASE / name, dest / name)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", nargs="?", choices=["check", "flash", "pair"], default="check")
    cli.add_argument("--zip", dest="archive", type=Path, help="Exact GitHub Actions artifact ZIP")
    cli.add_argument("--root", type=Path, default=Path.home() / "Documents" / "GitHub 项目" / "JC3248W535")
    args = cli.parse_args()
    root = args.root.resolve()
    if root.name.casefold() != "jc3248w535" or not root.is_dir():
        cli.error("Set --root to your existing JC3248W535 folder")
    dest = root / "AgentDeck-Muse-IPS35" / RELEASE
    try:
        stage(dest, args.archive)
        verify(dest)
    except (ValueError, KeyError, BadZipFile, OSError, subprocess.CalledProcessError) as exc:
        print("Staging stopped:", exc, file=sys.stderr)
        print(f"Download Muse-Direct-IPS35 from https://github.com/{REPO}/actions/runs/{RUN}", file=sys.stderr)
        sys.exit('Retry with --zip "path to the downloaded ZIP". No board was opened.')
    print("Verified Muse Direct:", dest, flush=True)
    return subprocess.call([sys.executable, "-B", str(BASE/"muse_direct.py"), args.action,
                            "--image", str(dest/IMAGE), "--backup-dir", str(root/"AgentDeck-backups")])


if __name__ == "__main__":
    sys.exit(main())
