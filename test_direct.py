import hashlib
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import muse_direct as direct


class Console:
    def __init__(self, response=b"ok"):
        self.response = response
        self.writes = []
        self.lines = [b"boot log\n", b"@version 999.0.0\n", b"@sdk_token " + response + b"\n"]

    def reset_input_buffer(self):
        pass

    def write(self, data):
        self.writes.append(data)

    def read_until(self, *args):
        return self.lines.pop(0)


class MuseDirectTests(unittest.TestCase):
    def test_port_filter(self):
        other = SimpleNamespace(vid=0x0403, pid=0x6001, device="COM6")
        board = SimpleNamespace(vid=0x303a, pid=0x1001, device="COM8")
        for ports, port in [([], None), ([other], "COM6"), ([board, board], None), ([board], "COM6")]:
            with self.assertRaises(ValueError):
                direct.port_for(ports, port)
        self.assertEqual(direct.port_for([other, board], "com8"), "COM8")

    def test_provision(self):
        token = "mgst_" + "A"*43
        receiver = Console()
        direct.provision(receiver, lambda: token)
        self.assertEqual(receiver.writes, [b"\n>version\n", b"\n>sdk_token="+token.encode()+b"\n"])
        for bad in ["", "abc", token+"\n>other", token[:-1]+"B"]:
            receiver = Console()
            with self.assertRaises(ValueError):
                direct.provision(receiver, lambda: bad)
            self.assertEqual(len(receiver.writes), 1)
        with self.assertRaises(ValueError):
            direct.provision(Console(b"error storage"), lambda: token)
        receiver = Console()
        receiver.lines = [b"@version \n"]
        prompt = Mock()
        with self.assertRaises(ValueError):
            direct.provision(receiver, prompt)
        prompt.assert_not_called()

    def test_layout(self):
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp)/direct.IMAGE
            data = bytearray(0x30000)
            data[3] = 0x4f
            for start in (0, 0x20000):
                data[start] = 0xe9
                data[start+12] = 9
            for index, item in enumerate([(0x11000, 0xc000, b"nvs"), (0x1d000, 0x2000, b"otadata"),
                                          (0x1f000, 0x1000, b"phy_init"), (0x20000, 0x400000, b"ota_0")]):
                struct.pack_into("<H2xII16s", data, 0x10000+index*32, 0x50aa, *item)
            data.extend(b"muse-gadget-guition-jc3248w535\0MUSE   /   DIRECT\0")

            def save():
                image.write_bytes(data)
                digest = hashlib.sha256(data).hexdigest()
                image.with_name("SHA256SUMS").write_text(digest+"  "+direct.IMAGE)
                return digest

            expected = save()
            self.assertEqual(direct.validate(image), expected)
            image.write_bytes(data[:-1])
            with self.assertRaises(ValueError):
                direct.validate(image)
            for pos in [0, 3, 12, 0x10000, 0x10004, 0x10008, 0x20000, -3]:
                data[pos] ^= 0x10
                save()
                with self.assertRaises(ValueError):
                    direct.validate(image)
                data[pos] ^= 0x10


if __name__ == "__main__":
    unittest.main()
