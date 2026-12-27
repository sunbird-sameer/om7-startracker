#!/usr/bin/env python3
"""Manual control of a DJI Osmo Mobile 7 over Bluetooth (unofficial protocol).

pip install bleak
python om7_control.py
"""
import asyncio, struct, subprocess
from bleak import BleakClient, BleakScanner
from bleak.backends.device import BLEDevice

WRITE = "0000fff5-0000-1000-8000-00805f9b34fb"
NOTIFY = "0000fff4-0000-1000-8000-00805f9b34fb"
KEYS = {"a": (-1, 0, 0), "d": (1, 0, 0), "w": (0, 1, 0), "s": (0, -1, 0),
        "q": (0, 0, -1), "e": (0, 0, 1)}  # yaw, pitch, roll


def crc(data, value, poly):
    for b in data:
        value ^= b
        for _ in range(8):
            value = (value >> 1) ^ poly if value & 1 else value >> 1
    return value


def frame(seq, cmd_id, payload):
    n = 13 + len(payload)
    head = bytes([0x55, n & 0xFF, 0x04 | (n >> 8)])
    head += bytes([crc(head, 0x77, 0x8C)])
    body = head + struct.pack("<BBHBBB", 0x02, 0x04, seq, 0x40, 0x04, cmd_id) + payload
    return body + struct.pack("<H", crc(body, 0x3692, 0x8408))


def is_dji(name):
    return (name or "").upper().startswith(("OM", "OSMO", "DJI"))


def paired_gimbal():
    """Linux: find an already paired gimbal, which may not show up in a scan."""
    for args in (["devices", "Paired"], ["paired-devices"]):
        try:
            out = subprocess.run(["bluetoothctl", *args], capture_output=True,
                                 text=True, timeout=5).stdout
        except (OSError, subprocess.TimeoutExpired):
            return None
        for line in out.splitlines():
            parts = line.split(maxsplit=2)
            if len(parts) == 3 and parts[0] == "Device" and is_dji(parts[2]):
                path = "/org/bluez/hci0/dev_" + parts[1].replace(":", "_")
                return BLEDevice(parts[1], parts[2], {"path": path, "props": {}})


async def pick_device():
    dev = paired_gimbal()
    if dev:
        print(f"Using paired gimbal: {dev.name} ({dev.address})")
        return dev
    print("No paired gimbal found. Scanning for 8 seconds...")
    named = [d for d in await BleakScanner.discover(timeout=8) if d.name]
    if not named:
        raise SystemExit("No Bluetooth devices found.")
    named.sort(key=lambda d: not is_dji(d.name))
    for i, d in enumerate(named):
        print(f"  {i}: {d.name}  ({d.address})")
    return named[int(input("Number of your gimbal: "))]


async def move(client, seq, yaw, pitch, roll, max_speed):
    """Move by roughly the given degrees using repeated speed commands."""
    size = max(abs(yaw), abs(pitch), abs(roll))
    speed = min(max_speed, size / 0.5)  # slower for small moves
    seconds = size / speed
    y, r, p = (round(v / seconds * 10) for v in (yaw, roll, pitch))  # 0.1 deg/s
    loop = asyncio.get_running_loop()
    end = loop.time() + seconds
    while True:
        moving = loop.time() < end
        seq = (seq + 1) & 0xFFFF
        speeds = (y, r, p) if moving else (0, 0, 0)
        payload = struct.pack("<hhhB", *speeds, 0x80)
        await client.write_gatt_char(WRITE, frame(seq, 0x0C, payload), response=False)
        if not moving:
            return seq
        await asyncio.sleep(min(0.05, max(0, end - loop.time())))


async def main():
    dev = await pick_device()
    client, seq, max_speed = None, 0, 20.0
    print("a/d pan   w/s tilt   q/e roll, then degrees (default 5): d 20\n"
          "speed 5 = max deg/s    square 10 = out and back test    x = quit")
    while True:
        if client is None or not client.is_connected:
            client = BleakClient(dev)
            await client.connect()
            await client.start_notify(NOTIFY, lambda *_: None)
            print("Connected.")
        parts = (await asyncio.to_thread(input, "> ")).lower().split()
        if not parts:
            continue
        if parts[0] == "x":
            return  # no explicit disconnect
        try:
            value = float(parts[1]) if len(parts) > 1 else 5.0
            if not 0 < value <= 90:
                raise ValueError
            if parts[0] == "speed":
                max_speed = min(value, 40.0)
                print(f"Max speed {max_speed} deg/s")
                continue
            steps = "dwas" if parts[0] == "square" else [parts[0]]
            moves = [[value * k for k in KEYS[step]] for step in steps]
        except (KeyError, ValueError):
            print("Try: d 20, w 10, e 5, speed 5, square 10 or x (values 0-90).")
            continue
        if not client.is_connected:
            print("Link dropped; reconnecting. Type the move again.")
            continue
        for yaw, pitch, roll in moves:
            seq = await move(client, seq, yaw, pitch, roll, max_speed)
            await asyncio.sleep(0.5)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print()
