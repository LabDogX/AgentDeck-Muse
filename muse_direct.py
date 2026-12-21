"""JC3248W535 Muse Direct pilot. No network calls. Never pass SDK tokens on the command line."""
import argparse
import getpass
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import sys
import time
import warnings

from flash_ips35 import install

IMAGE = "Muse-Direct-IPS35.bin"
TOKEN = re.compile(r"mgst_[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]")
USB_ID = (0x303A, 0x1001)


def validate(image):
    data = image.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    sums = image.with_name("SHA256SUMS").read_text(encoding="ascii").splitlines()
    if image.name != IMAGE or not any(line.split() == [digest, IMAGE] for line in sums):
        raise ValueError("Expected Muse Direct image and matching SHA256SUMS")
    if not 0x20000 < len(data) <= 0x420000 or data[0] != 0xe9 or data[3] >> 4 != 4:
        raise ValueError("Expected a merged 16 MB ESP32-S3 image")
    for start in (0, 0x20000):
        if data[start] != 0xe9 or data[start+12:start+14] != b"\x09\x00":
            raise ValueError("Missing ESP32-S3 bootloader or app")
    for index, (name, offset, size) in enumerate([
        (b"nvs", 0x11000, 0xc000), (b"otadata", 0x1d000, 0x2000),
        (b"phy_init", 0x1f000, 0x1000), (b"ota_0", 0x20000, 0x400000),
    ]):
        magic, addr, length, label = struct.unpack_from("<H2xII16s", data, 0x10000+32*index)
        if (magic, addr, length, label.rstrip(b"\0")) != (0x50aa, offset, size, name):
            raise ValueError("Unexpected Muse partition table")
    if b"muse-gadget-guition-jc3248w535" not in data or b"MUSE   /   DIRECT" not in data:
        raise ValueError("Missing JC3248W535 or aquarium identifiers")
    return digest


def port_for(ports, requested):
    matches = [p.device for p in ports if (p.vid, p.pid) == USB_ID]
    if len(matches) != 1 or (requested and requested.casefold() != matches[0].casefold()):
        raise ValueError("Connect only the Guition via native USB (303A:1001). Check the port.")
    return matches[0]


def reply(port, marker, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        line = port.read_until(b"\n", 1024)
        if marker in line:
            return line.split(marker, 1)[1].strip()
    raise ValueError("No Muse reply. Close other monitors, reset the board and check its screen.")


def private_token():
    if not sys.stdin.isatty():
        raise ValueError("Run in an interactive terminal with hidden input")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        return getpass.getpass("Paste Muse SDK token (hidden), then Enter: ").strip()


def provision(port, prompt=private_token):
    port.reset_input_buffer()
    port.write(b"\n>version\n")
    if not reply(port, b"@version ", 5):
        raise ValueError("Not a Muse console")
    token = prompt()
    if TOKEN.fullmatch(token) is None:
        raise ValueError("Invalid SDK token format. Nothing saved.")
    port.write(b"\n>sdk_token=" + token.encode("ascii") + b"\n")
    if reply(port, b"@sdk_token ", 10) != b"ok":
        raise ValueError("Gadget did not acknowledge storage. Check the SDK token locally.")
    print("SDK token saved on board. Let it restart, then pair in the Muse app.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["check", "flash", "pair"])
    cli.add_argument("--image", type=Path, default=Path(__file__).resolve().with_name(IMAGE))
    cli.add_argument("--port", help="Optional COM number to require, e.g. COM8")
    cli.add_argument("--backup-dir", type=Path)
    args = cli.parse_args()
    args.flash = args.action == "flash"
    if args.action != "check":
        import serial
        from serial.tools import list_ports
        args.port = port_for(list_ports.comports(), args.port)
        print("Selected native USB:", args.port)
    if args.action == "pair":
        if input("Confirm this board shows Muse Direct. Type MUSE to set its SDK token: ").strip() != "MUSE":
            return
        port = serial.Serial(port=None, baudrate=115200, timeout=0.4, write_timeout=2)
        port.dtr = port.rts = False
        port.port = args.port
        with port:
            time.sleep(1)
            provision(port)
        return
    if args.flash:
        if not args.backup_dir and "jc3248w535" not in (p.name.casefold() for p in args.image.resolve().parents):
            cli.error("Use --backup-dir to select the private JC3248W535 backup directory.")
        print("Muse Direct uses a different flash layout. This replaces the AgentDeck UI and settings.")
    install(args, validate)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, EOFError, ImportError, subprocess.CalledProcessError, getpass.GetPassWarning) as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        sys.exit("Interrupted")
