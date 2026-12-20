"""Create a full IPS35 factory image, not an app-only binary."""
import hashlib
from pathlib import Path
import os
import subprocess
import sys


def verify(image, files):
    if image[0] != 0xe9 or image[2:4] != bytes([2,0x4f]) or image[12:14] != bytes([9,0]):
        raise ValueError("Wrong boot header. Expected S3, DIO, 16 MB, 80 MHz.")
    for offset, path in files[1:]:
        source = path.read_bytes()
        if image[offset:offset+len(source)] != source:
            raise ValueError("Unexpected contents at " + hex(offset))


def main(root):
    build = Path(root) / "esp32/.pio/build/ips35"
    packages = Path(os.environ.get("PLATFORMIO_CORE_DIR", Path.home()/".platformio")) / "packages"
    init = sorted(packages.glob("framework-arduinoespressif32*/tools/partitions/boot_app0.bin"))
    if not init:
        raise SystemExit("Missing boot_app0.bin")
    files = [(0,build/"bootloader.bin"), (0x8000,build/"partitions.bin"),
             (0xe000, init[0]), (0x10000,build/"firmware.bin")]
    for (offset,path),limit in zip(files,[0x8000,0x9000,0x10000,0x390000]):
        if not (0 < path.stat().st_size <= limit-offset):
            raise ValueError("Invalid image size: " + str(path))
    out = Path("dist/AgentDeck-Muse-IPS35-merged.bin")
    out.parent.mkdir(exist_ok=True)
    subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32s3", "merge-bin",
                    "--flash-mode","dio","--flash-freq","80m","--flash-size","16MB",
                    "-o", str(out), *[x for offset,path in files for x in (hex(offset),str(path))]], check=True)
    image = out.read_bytes()
    verify(image, files)
    (out.parent/"SHA256SUMS").write_text(hashlib.sha256(image).hexdigest()+"  "+out.name+"\n", encoding="ascii")
    print(out, len(image), "bytes verified")


if __name__ == "__main__":
    main(sys.argv[1])

