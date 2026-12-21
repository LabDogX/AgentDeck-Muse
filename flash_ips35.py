"""Verify an IPS35 image and optionally back up and flash a board using esptool 5."""
import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import re
import subprocess
import sys

CAPACITY = 16 * 1024 * 1024


def backup_directory(image, override=None):
    if override is not None:
        return override.expanduser().resolve()
    for parent in image.resolve().parents:
        if parent.name.casefold() == "jc3248w535":
            return parent / "AgentDeck-backups"
    return Path.home() / "AgentDeck-backups"


def validate(image):
    data = image.read_bytes()
    sums = (image.parent / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    digest = hashlib.sha256(data).hexdigest()
    if not any(line.split() == [digest, image.name] for line in sums):
        raise ValueError("SHA256SUMS does not match this file")
    if not 0x10000 < len(data) <= 0x390000 or data[:1] != b"\xe9" or data[2:4] != b"\x02\x4f":
        raise ValueError("Expected a merged 16MB, DIO, 80MHz ESP32-S3 image")
    if data[12:14] != b"\x09\x00" or data[0x8000:0x8002] != b"\xaa\x50" or data[0x10000] != 0xe9:
        raise ValueError("Wrong chip or missing partitions/application")
    return digest


def run(port, *args):
    cmd = [sys.executable, "-m", "esptool", "--chip", "esp32s3", "--port", port, "--baud", "460800", *args]
    if args[0] != "flash-id":
        # Only flash-id needs parsing. Let esptool display progress directly.
        subprocess.run(cmd, check=True)
        return
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    print(result.stdout)
    result.check_returncode()
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--port", help="USB data port of your JC3248W535")
    parser.add_argument("--backup-dir", type=Path, help="Directory for private flash backups")
    parser.add_argument("--flash", action="store_true", help="Back up the board, then ask before writing")
    args = parser.parse_args()
    install(args, validate)


def install(args, check):
    digest = check(args.image)
    print("Verified", digest)
    folder = backup_directory(args.image, args.backup_dir)
    print("Backup directory:", folder)
    if not args.flash:
        print("File check only. No device opened.")
        return
    if not args.port:
        parser.error("Choose a port explicitly with --port")
    print("Only for Guition JC3248W535, 16MB. Check the PCB and port. Disconnect other ESP boards.")
    input("Enter bootloader mode if necessary. Press Enter to check the device and read its flash. ")
    info = run(args.port, "flash-id")
    if not re.search(r"Detected flash size:\s*16\s*MB\b", info, re.I):
        raise ValueError("Cannot confirm 16MB. Do not flash until the size is verified.")
    folder.mkdir(parents=True, exist_ok=True)
    input("Return to bootloader mode if needed. Press Enter to start backup. ")
    backup = folder / ("JC3248W535-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".bin")
    if backup.exists():
        raise ValueError("Refusing to overwrite backup")
    print("Reading 16 MB into", backup, flush=True)
    run(args.port, "read-flash", "0", "0x1000000", str(backup))
    if backup.stat().st_size != CAPACITY:
        raise ValueError("Backup length mismatch")
    data = backup.read_bytes()
    if data.count(b"\xff") == CAPACITY or data.count(b"\x00") == CAPACITY:
        raise ValueError("Empty backup. Check the device manually.")
    print("Private backup:", backup, hashlib.sha256(data).hexdigest())
    print("This will overwrite the current firmware and may overwrite configuration.")
    if input("Return to bootloader mode if needed. Type JC3248W535 to flash, anything else cancels: ").strip() != "JC3248W535":
        print("Canceled. Backup retained.")
        return
    if check(args.image) != digest:
        raise ValueError("Image changed")
    run(args.port, "write-flash", "--flash-size", "16MB", "0x0", str(args.image))
    print("Done. Release BOOT and reset the board.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, EOFError) as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit("Interrupted")

