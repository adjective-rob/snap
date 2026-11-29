"""A virtual mouse for the headless Wayland seat, driven over stdin.

The seat has no pointer of its own, and `swaymsg seat - cursor set` sends no
motion while a button is held, so drags need a real device. This speaks just
enough of the Wayland wire protocol to create a zwlr_virtual_pointer_v1.

Usage: pointer.py WIDTH HEIGHT, then lines of "move X Y", "down" or "up".
"""
import os
import socket
import struct
import sys
import time

W, H = map(int, sys.argv[1:3])

sock = socket.socket(socket.AF_UNIX)
sock.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"]))


def send(obj, opcode, body=b""):
    sock.sendall(struct.pack("=II", obj, (len(body) + 8) << 16 | opcode) + body)


def string(s):
    raw = s.encode() + b"\0"
    return struct.pack("=I", len(raw)) + raw + b"\0" * (-len(raw) % 4)


send(1, 1, struct.pack("=I", 2))  # wl_display.get_registry -> object 2
send(1, 0, struct.pack("=I", 3))  # wl_display.sync -> object 3
found, buf, done = {}, b"", False
while not done:
    buf += sock.recv(65536)
    while len(buf) >= 8:
        obj, word = struct.unpack_from("=II", buf)
        size = word >> 16
        if len(buf) < size:
            break
        body, buf = buf[8:size], buf[size:]
        if obj == 2 and word & 0xFFFF == 0:  # wl_registry.global
            name, n = struct.unpack_from("=II", body)
            found[body[8:8 + n - 1].decode()] = name
        elif obj == 3:
            done = True

MANAGER = "zwlr_virtual_pointer_manager_v1"
send(2, 0, struct.pack("=I", found["wl_seat"]) + string("wl_seat") + struct.pack("=II", 1, 4))
send(2, 0, struct.pack("=I", found[MANAGER]) + string(MANAGER) + struct.pack("=II", 1, 5))
send(5, 0, struct.pack("=II", 4, 6))  # create_virtual_pointer(seat, new id)
print("ready", flush=True)

POINTER, BTN_LEFT = 6, 0x110
for line in sys.stdin:
    cmd, *args = line.split()
    now = int(time.monotonic() * 1000) & 0xFFFFFFFF
    if cmd == "move":
        send(POINTER, 1, struct.pack("=5I", now, int(args[0]), int(args[1]), W, H))
    else:
        send(POINTER, 2, struct.pack("=3I", now, BTN_LEFT, cmd == "down"))
    send(POINTER, 4)  # frame
    print("ok", flush=True)
