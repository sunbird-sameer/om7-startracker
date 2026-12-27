#!/usr/bin/env python3
"""Re-pointing star tracker for the OM7. Keep om7_control.py in the same folder.

python om7_startracker.py --ra 5.588 --dec -5.39     # Orion Nebula
"""
import argparse, asyncio, math, time
from bleak import BleakClient
from om7_control import KEYS, pick_device, move


def altaz(ra_h, dec_deg, lat, lon, unix):
    """Azimuth (from north, through east) and altitude in degrees. J2000 input, no precession."""
    d = unix / 86400 + 2440587.5 - 2451545.0
    lst = (280.46061837 + 360.98564736629 * d + lon) % 360
    h, dec, phi = map(math.radians, (lst - ra_h * 15, dec_deg, lat))
    alt = math.asin(math.sin(dec) * math.sin(phi) + math.cos(dec) * math.cos(phi) * math.cos(h))
    az = math.atan2(-math.cos(dec) * math.sin(h),
                    math.sin(dec) * math.cos(phi) - math.cos(dec) * math.cos(h) * math.sin(phi))
    return math.degrees(az) % 360, math.degrees(alt)


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ra", type=float, required=True, help="hours, decimal")
    p.add_argument("--dec", type=float, required=True, help="degrees, decimal")
    p.add_argument("--lat", type=float, default=12.97)
    p.add_argument("--lon", type=float, default=77.59)
    a = p.parse_args()

    def target():
        return altaz(a.ra, a.dec, a.lat, a.lon, time.time())

    az, alt = target()
    print(f"Target now: azimuth {az:.1f} (0 = north, 90 = east), altitude {alt:.1f}")
    if alt < 10:
        raise SystemExit("Target is too low or below the horizon.")

    dev = await pick_device()
    client, seq = BleakClient(dev), 0
    await client.connect()
    print("Aim with a/d/w/s and degrees (e.g. 'd 20'). Empty line starts tracking.")
    while True:
        parts = (await asyncio.to_thread(input, "> ")).lower().split()
        if not parts:
            break
        try:
            value = float(parts[1]) if len(parts) > 1 else 5.0
            if not 0 < value <= 90:
                raise ValueError
            yaw, pitch, roll = (value * k for k in KEYS[parts[0]])
        except (KeyError, ValueError):
            print("Example: a 10, w 2, d 0.5")
            continue
        seq = await move(client, seq, yaw, pitch, roll, 20.0)

    az0, alt0 = target()
    sent_yaw = sent_pitch = 0  # in 0.1 degree steps
    print("Tracking. Ctrl+C stops.")
    while True:
        if not client.is_connected:
            client = BleakClient(dev)
            try:
                await client.connect()
            except Exception as e:
                print("Reconnect failed, retrying:", e)
                await asyncio.sleep(5)
                continue
        az, alt = target()
        dy = int(((az - az0 + 180) % 360 - 180) * 10 - sent_yaw)
        dp = int((alt - alt0) * 10 - sent_pitch)
        if dy or dp:
            seq = await move(client, seq, dy / 10, dp / 10, 0, 20.0)
            sent_yaw, sent_pitch = sent_yaw + dy, sent_pitch + dp
            print(f"{time.strftime('%H:%M:%S')} yaw {dy/10:+.1f}  pitch {dp/10:+.1f}  "
                  f"(target altitude {alt:.1f})")
        await asyncio.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped.")
