# OM7 Star Tracker

Keeps a sky target in frame by nudging the gimbal as the Earth turns. See the [main README](README.md) for setup.

> [!IMPORTANT]
> The script has been checked in software but **not yet tested under the sky**.

## Limits

The sky moves about 0.0042° per second, so a 0.1° nudge covers about 24 seconds of motion. This re-points the camera; it does not track smoothly. Keep each exposure short enough to avoid trails on its own.

## Usage

```bash
python om7_startracker.py --ra 5.588 --dec -5.39   # Orion Nebula
```

| Option | Meaning | Default |
| --- | --- | --- |
| `--ra` | Right ascension, decimal hours | required |
| `--dec` | Declination, decimal degrees | required |
| `--lat` | Your latitude | 12.97 (Bengaluru) |
| `--lon` | Your longitude, east positive | 77.59 |

1. Level the tripod and balance the phone.
2. Run the script and aim at the target with `a`, `d`, `w` and `s`.
3. Press Enter on an empty line to start tracking. `Ctrl+C` stops.
4. Start your phone's intervalometer with 2–5 second exposures.
5. Stack the frames (for example in Sequator or DeepSkyStacker) and discard blurred ones.

## How it works

The script converts the target's coordinates to azimuth and altitude, then moves the gimbal by the change since tracking began. It does not need to know where north is. It remembers what it has sent, so rounding does not build up, but errors in the gimbal's real movement can.

Field rotation is not corrected. Very high targets may exceed the tilt range.

## Test plan

Track for 10 minutes, compare the first and last photos, then repeat with the script off.

| Tracked result | Likely cause |
| --- | --- |
| Target barely moved | Working |
| Moved further than untracked | An axis is reversed |
| Moved with the sky, but less | Nudges fall short |
| Moved past where it started | Nudges overshoot |
| Unrelated movement | Gimbal drift or an unlevel tripod |

## Credits

The tracking script and documentation were developed with Claude, Anthropic's AI assistant. Gimbal control builds on community reverse engineering, including [om-research](https://github.com/alkersan/om-research), [om7-tracker](https://github.com/lochan28/om7-tracker) and [om6-ble-protocol](https://github.com/BlushTTV/om6-ble-protocol).

This project is not affiliated with DJI.
