"""Optional standalone USB sender. Reads allow-listed labels only. No flashing."""
import argparse
import json
import queue
import sys
import threading
import time
from pathlib import Path

CATALOG = json.loads(Path(__file__).with_name("ips35.json").read_text(encoding="utf-8"))
DEMO = ("Online", "Thinking", "Research", "Replying", "Working", "Done", "Idle", "Failed")
PROBE = b'{"type":"device_info_request"}\n'


def frame(label):
    return (json.dumps(CATALOG[label], separators=(",", ":")) + "\n").encode("ascii")


def identify(port, timeout=9):
    end = time.monotonic() + timeout
    next_probe = 0
    while time.monotonic() < end:
        if time.monotonic() >= next_probe:
            port.write(PROBE)
            next_probe = time.monotonic() + 2
        raw = port.read_until(b"\n", 8192)
        if not raw.startswith(b"{"):
            continue
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeError):
            continue
        if isinstance(data, dict) and data.get("type") == "device_info":
            if data.get("board") != "ips_35":
                raise RuntimeError("Device is not ips_35. No sessions sent.")
            return
    raise RuntimeError("No ips_35 identification. Check firmware, port and data cable.")


def read_labels(source, events):
    try:
        for line in source:
            label = line.strip()
            if not label:
                continue
            if not label.startswith("MUSE1 ") or label[6:] not in CATALOG:
                print("Invalid status stream. Ending USB session.", file=sys.stderr)
                return
            events.put((time.monotonic(), label[6:]))
    finally:
        events.put(None)


def live(source, send, ttl=15, heartbeat=4):
    events = queue.Queue(maxsize=16)
    threading.Thread(target=read_labels, args=(source, events), daemon=True).start()
    current, last, sent = "Offline", 0, 0
    while True:
        try:
            item = events.get(timeout=heartbeat)
            if item is None:
                return
            last, label = item
        except queue.Empty:
            label = current
        now = time.monotonic()
        if now - last >= ttl:
            label = "Offline"
        if label != current or now - sent >= heartbeat:
            send(label)
            current, sent = label, now


def drive(port, demo, source, wait=time.sleep):
    identify(port)
    print("AgentDeck ips_35 verified.", flush=True)

    def send(label):
        # No board logs or info responses are printed or transferred to Muse.
        port.reset_input_buffer()
        port.write(frame(label))
        print("Muse " + label, flush=True)

    try:
        if demo:
            for status in DEMO:
                send(status)
                wait(3)
        else:
            live(source, send)
    finally:
        port.write(frame("Offline"))
        port.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    for name in ("list", "demo", "stdin", "preview"):
        mode.add_argument("--" + name, action="store_true")
    parser.add_argument("--port", help="Explicit AgentDeck serial port, e.g. COM8")
    args = parser.parse_args()
    if args.preview:
        for label in DEMO:
            print(frame(label).decode("ascii").rstrip())
        return
    try:
        import serial
        from serial.tools.list_ports import comports
    except ImportError:
        parser.error("Install pyserial with python -m pip install pyserial==3.5")
    if args.list:
        for entry in comports():
            print(entry.device, entry.description)
        return
    if not args.port:
        parser.error("Specify --port with the correct AgentDeck port")
    if args.stdin and sys.stdin.isatty():
        parser.error("Pipe the Linux 'node muse.mjs stream' output into this program")
    with serial.Serial(port=None, baudrate=115200, timeout=0.4, write_timeout=2) as device:
        device.port = args.port
        device.rts = False
        device.dtr = True
        device.open()
        drive(device, args.demo, sys.stdin)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (RuntimeError, OSError) as exc:
        sys.exit(str(exc))

