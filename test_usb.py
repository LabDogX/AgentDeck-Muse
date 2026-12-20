import io
import json
import unittest
from contextlib import redirect_stdout
import ips35 as usb


class FakePort:
    def __init__(self, board):
        self.board = board
        self.written = []
    def write(self, payload):
        self.written.append(json.loads(payload))
    def read_until(self, *args):
        return json.dumps({"type":"device_info", "board":self.board}).encode()
    def reset_input_buffer(self):
        pass
    def flush(self):
        pass


class TestUSB(unittest.TestCase):
    def test_wrong_board(self):
        port = FakePort("ips_10")
        with self.assertRaises(RuntimeError):
            usb.drive(port, True, None, lambda _: None)
        self.assertEqual(port.written, [{"type":"device_info_request"}])

    def test_demo(self):
        port = FakePort("ips_35")
        with redirect_stdout(io.StringIO()):
            usb.drive(port, True, None, lambda _: None)
        self.assertEqual(port.written[-1], {"type":"sessions_list", "sessions":[]})
        self.assertEqual([r["sessions"][0]["activity"] for r in port.written[1:-1]], list(usb.DEMO))

    def test_stream(self):
        port = FakePort("ips_35")
        with redirect_stdout(io.StringIO()):
            usb.drive(port, False, io.StringIO("MUSE1 Working\r\nMUSE1 Working\nMUSE1 Done\n"))
        self.assertEqual([x["sessions"][0]["state"] for x in port.written[1:-1]], ["processing","idle"])
        self.assertEqual(port.written[-1]["sessions"], [])

    def test_projection(self):
        for name, record in usb.CATALOG.items():
            self.assertLess(len(usb.frame(name)), 4096)
            if name != "Offline":
                row = record["sessions"][0]
                self.assertFalse(row["controllerInput"] or row["controllerAnswerable"])
                self.assertEqual(row["projectName"], "Muse " + name)
                self.assertEqual(row["agentType"], "muse")


if __name__ == "__main__":
    unittest.main()

