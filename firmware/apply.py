"""Apply the minimal IPS35 additions to a clean pinned AgentDeck checkout."""
import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import wave

ROOT = Path(__file__).resolve().parent
REV = "50a707e5073671ead6a3a487e3b29649207ea2e9"


def clip(path):
    values = ()
    if path:
        with wave.open(str(path), "rb") as wav:
            if (wav.getnchannels(), wav.getframerate(), wav.getsampwidth(), wav.getcomptype()) != (1, 16000, 2, "NONE"):
                raise ValueError("Expected mono 16000 Hz 16-bit PCM WAV")
            count = wav.getnframes()
            if not 1 <= count <= 48000:
                raise ValueError("Use a nonempty WAV up to 3 seconds")
            values = struct.unpack("<%dh" % count, wav.readframes(count))
    data = ",".join(map(str, values)) if values else "0"
    return ("#pragma once\n#include <stdint.h>\n"
            f"static const int16_t museClip[] = {{{data}}};\n"
            f"static constexpr unsigned museClipCount = {len(values)};\n")


def patch(source):
    if "// Muse35 overlay" in source:
        raise ValueError("Overlay already present. Use a fresh checkout.")
    anchors = [
        ('#include "ui/screens/aquarium.h"', '#include "muse_panel.h"', 1),
        ('scrAquarium = Screens::aquariumCreate();',
         'Muse35::mount(Muse35::startup, scrSplash);\nMuse35::mount(Muse35::home, scrAquarium);', 2),
        ('uint32_t tView1 = micros();',
         'Muse35::tick(connected, currentView == VIEW_SPLASH, currentView == VIEW_AQUARIUM);', 1)]
    for token, extra, count in anchors:
        if source.count(token) != count:
            raise ValueError("Unexpected AgentDeck source near " + token)
        source = source.replace(token, token + "\n#if defined(BOARD_IPS35) // Muse35 overlay\n" + extra + "\n#endif")
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--wav", type=Path)
    args = parser.parse_args()
    rev = subprocess.check_output(["git", "-C", str(args.checkout), "rev-parse", "HEAD"], text=True).strip()
    if rev != REV:
        raise SystemExit("Expected AgentDeck esp32-v2.4.1 at " + REV)
    src = args.checkout / "esp32" / "src"
    dest = src / "main.cpp"
    if subprocess.run(["git","-C",str(args.checkout),"diff","--quiet","HEAD","--","esp32/src/main.cpp"]).returncode:
        raise SystemExit("Refusing to overwrite changes to main.cpp")
    names = ["muse_sound.h", "muse_panel.h"]
    if any((src / name).exists() for name in names + ["muse_clip.h"]):
        raise SystemExit("Existing Muse files detected. Use a fresh checkout.")
    updated = patch(dest.read_text(encoding="utf-8"))
    header = clip(args.wav)
    for name in names:
        shutil.copyfile(ROOT / name, src / name)
    (src / "muse_clip.h").write_text(header, encoding="utf-8")
    dest.write_text(updated, encoding="utf-8")
    print("IPS35 Muse overlay ready")


if __name__ == "__main__":
    main()

