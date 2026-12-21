import hashlib
import struct
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch as mock
from firmware.apply import patch, patch_display, clip
from firmware.merge import verify
from flash_ips35 import backup_directory, main, run, validate


class FirmwareTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_overlay_is_guarded(self):
        src = '#include "ui/screens/aquarium.h"\n' + "scrAquarium = Screens::aquariumCreate();\n"*2 + "uint32_t tView1 = micros();\ng_state.reset();\nlaunch_tasks();"
        updated = patch(src)
        self.assertEqual(updated.count("MuseSound::begin();"), 1)
        self.assertLess(updated.index("MuseSound::begin();"), updated.index("launch_tasks();"))
        self.assertEqual(updated.count("Muse35::mount("), 4)
        with self.assertRaises(ValueError):
            patch(updated)
        with self.assertRaises(ValueError):
            patch("wrong version")

    def test_display_buffers(self):
        anchor = "#else\n    static constexpr size_t BUF_LINES = 40;"
        updated = patch_display(anchor)
        self.assertIn("defined(BOARD_IPS35)", updated)
        self.assertIn("BUF_LINES = 20;", updated)
        self.assertTrue(updated.endswith(anchor))
        for bad in (updated, "", anchor * 2):
            with self.assertRaises(ValueError):
                patch_display(bad)

    def test_backup_directory(self):
        project = self.root.resolve() / "GitHub 项目" / "JC3248W535"
        image = project / "AgentDeck-Muse-IPS35" / "firmware.bin"
        self.assertEqual(backup_directory(image), project / "AgentDeck-backups")
        self.assertEqual(backup_directory(project / "dist" / "nested" / "demo.bin"),
                         project / "AgentDeck-backups")
        self.assertEqual(backup_directory(image, project / "custom"), project / "custom")
        self.assertEqual(backup_directory(self.root / "firmware.bin"), Path.home() / "AgentDeck-backups")
        self.assertFalse(project.exists())

    def test_progress_goes_to_terminal(self):
        with mock("flash_ips35.subprocess.run") as call:
            for command in ("read-flash", "write-flash"):
                run("TEST", command)
                self.assertEqual(call.call_args.kwargs, {"check": True})

    def test_wav(self):
        path = self.root/"ok.wav"
        for rate in [16000, 44100]:
            with wave.open(str(path), "wb") as f:
                f.setparams((1, 2, rate, 2, "NONE", ""))
                f.writeframes(struct.pack("<2h", 120, -220))
            if rate == 16000:
                self.assertIn("{120,-220}", clip(path))
            else:
                with self.assertRaises(ValueError):
                    clip(path)

    def test_file_check_and_no_implicit_usb(self):
        image = self.root/"fake.bin"
        raw = bytearray(0x10004)
        raw[0] = raw[0x10000] = 0xe9
        raw[2:4] = bytes([2, 0x4f])
        raw[12] = 9
        raw[0x8000:0x8002] = bytes([0xaa,0x50])
        image.write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        (self.root/"SHA256SUMS").write_text(digest+"  fake.bin\n")
        self.assertEqual(validate(image),digest)
        verify(raw,[(0,image)])
        with mock("sys.argv", ["flash_ips35.py", str(image)]), mock("flash_ips35.run") as run:
            main()
            run.assert_not_called()
        image.write_bytes(raw[:-1])
        with self.assertRaises(ValueError):
            validate(image)
        raw[12] = 1
        with self.assertRaises(ValueError):
            verify(raw,[(0,image)])


if __name__ == "__main__":
    unittest.main()

