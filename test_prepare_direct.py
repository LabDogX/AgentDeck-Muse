import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import prepare_direct as prep


class StagingTests(unittest.TestCase):
    def test_zip_no_script_substitution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dest = root / "JC3248W535" / prep.RELEASE
            archive = root / "firmware.zip"
            with ZipFile(archive, "w") as z:
                for name in prep.PAYLOAD:
                    z.writestr(name, b"sample")
                z.writestr("muse_direct.py", b"other")
                z.writestr("../outside", b"not wanted")
            with patch.object(prep, "validate", return_value="wrong"):
                with self.assertRaises(ValueError):
                    prep.stage(dest, archive)
            self.assertFalse(dest.exists())
            with patch.object(prep, "validate", return_value=prep.SHA256):
                prep.stage(dest, archive)
                for name in prep.PAYLOAD:
                    self.assertEqual((dest / name).read_bytes(), b"sample")
                for name in prep.SCRIPTS:
                    self.assertEqual((dest / name).read_bytes(), (prep.BASE / name).read_bytes())
                prep.stage(dest, archive)
            self.assertFalse((root / "outside").exists())

    def test_known_download(self):
        self.assertRegex(prep.SHA256, r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
