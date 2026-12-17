# Unitree Go2 Air Control (Meta Quest 3, head tilt) – steer the robot dog with your head

Steer a **Unitree Go2 Air robot dog** by tilting and turning your head in a **Meta Quest 3**, while watching the dog's live front camera. No button to hold (v1.4.0): tilt your head **down to walk forward**, **up to walk backward**, and **turn left or right to rotate**. Speed grows with the angle. This is the head-tilt variant of [unitree-go2air-control-metaquest3-gaze](https://github.com/emmalieker/unitree-go2air-control-metaquest3-gaze) and uses the same server, safety modes and Mac keys.

![Head-tilt page driving the MuJoCo twin: zone 4 forward (0.8 m/s), speed-zone gauge bottom right, inset top right = twin chase camera](docs/zones.png)

> **Status:** v1.4.0 (2026-12-17): no trigger needed any more (`CLUTCH = "none"` in `steer_tilt.py`; testers never found the hold-to-drive trigger), the trigger now sets straight ahead again, and the window is head-centred by default (left **Y** switches to room-fixed). v1.3.1 (2026-12-14): in the race, a trigger held through GO gets a fresh neutral at GO (`GO_SETS_NEUTRAL`). v1.3.0: the steering maths moved into the importable module `steer_tilt.py` (same commands as v1.2.7 on 4,000 random inputs; tested end to end in the [MuJoCo digital twin](https://github.com/emmalieker/unitree-go2air-digital-twin)). v1.2.7: Quest link over USB and Wi-Fi at once. v1.2.x: race hook, Windows support. v1.1.x: speed zones (4 forward levels, full speed at 24°), inset window, controller buttons, twin-only third-person view. Used by the author on a Quest 3 with the twin and in the two-player race (December 2026). Driving the real dog is not yet documented here.

## Steering

| head tilt from neutral | forward (head down) | backward (head up) | turn (left / right) |
|---|---|---|---|
| dead zone | stop | stop | none |
| zone 1 | 6–12° → 0.2 m/s | 8–16° → 0.15 m/s | 10–26° → 0.25 rad/s |
| zone 2 | 12–18° → 0.4 m/s | 16°+ → 0.25 m/s | 26–40° → 0.8 rad/s |
| zone 3 | 18–24° → 0.6 m/s | – | 40°+ → 1.2 rad/s |
| zone 4 | 24°+ → 0.8 m/s | – | – |
| abort (StopMove) | > 50° | > 35° (`MAX_BACK_ABORT_DEG`) | > 50° |

Head roll (ear to shoulder) is ignored and the dog **never walks sideways** (`STRAFE_ENABLED = False`), so a careless head movement can't push it sideways into something. Backward has only two slow zones because the camera can't see behind the dog. Zones are master values in `steer_tilt.py` (`FWD_ZONES`, `BACK_ZONES`, `YAW_ZONES`); `SPEED_STYLE = "linear"` brings back the v1.0.0 ramp.

- **No button to hold** (`CLUTCH = "none"`, default). Straight ahead (neutral) is where your head points when steering starts. **Pull the trigger** (or pinch) to set straight ahead again where you look now; in the room-fixed view this also moves the window in front of you (`RECENTER_ON_TRIGGER`; WebXR [`selectstart`](https://developer.mozilla.org/docs/Web/API/XRSession/selectstart_event)). `CLUTCH = "hold"` brings back hold-to-drive: the dog moves only while the trigger or pinch is held, and each press sets neutral. Releasing sends StopMove at once.
- **Zones with hysteresis.** To drop back a zone you have to tilt `ZONE_HYST_DEG` (2°) past its edge, so the speed doesn't flicker at a boundary. Walking and turning combine (`COMBINE_AXES`).
- **Smooth, never jumpy.** Head angles are smoothed (`SMOOTH_TAU_S` 0.15 s), and the speed changes at most 0.5 m/s² and 2.0 rad/s² while you steer. Stopping (release, dead-man, abort, key 0) is always immediate.
- **Sitting dog stands up first.** The script reads the dog's mode from `rt/lf/sportmodestate`. If the dog is sitting (mode 10) or prone (mode 6) and you tilt past the dead zone, it first sends *Reset / Stand up* (L2+X), waits the measured 1.2 s and the stand-up (mode 8), then moves. Damping (mode 7) is never auto-reset: press `1` on the Mac. The mode numbers 10, 6, 7 and 8 come from recordings of this Go2 Air (2026-12-03).
- **Gauge.** A gauge in the lower-right corner shows your relative tilt. Grey = dead zone, green and yellow boxes = zone edges, red = abort limit. The dot is white in the dead zone and green, yellow, orange or pink in zones 1–4. The gauge draws backward small (top quarter, `GAUGE_BACK_FRAC`) and tints the last forward zone (zone 4) pink. Its top edge is the 35° backward abort, its bottom edge the 50° forward abort.

## Inset window (on by default)

A window in the top-right of the video (`INSET_CORNER`, 30% of the width) shows:
- **Twin:** a third-person chase camera of the simulated dog, read from `CHASE_TOPIC` (needs go2_twin.py v1.5.1 or later; older twins show "waiting").
- **Real dog:** a transparent hole in the panel, so the headset's own **passthrough** shows through it. A web page can't get the Quest's camera pixels: Meta says *"There is no way to get to the pixels of the passthrough content, but it is possible to interact with it using transparent pixels"* ([Meta, WebXR mixed reality](https://developers.meta.com/horizon/documentation/web/webxr-mixed-reality/)). The Passthrough Camera API is documented only for native and Unity apps ([Meta, Passthrough Camera API](https://developers.meta.com/horizon/documentation/android-apps/passthrough-camera)). You see the real room behind that corner of the panel, undelayed.

The left **X** button or the Mac key `v` cycles: **on → see-through → off**. *See-through* (labelled SEE THROUGH) fades the whole video to `PEEK_ALPHA` (15%) so you mostly see the room. With hand tracking there are no buttons, so use `v`. The button mapping is untested on the headset.

Orientation comes from WebXR [`XRFrame.getViewerPose()`](https://developer.mozilla.org/docs/Web/API/XRFrame/getViewerPose). Pitch and yaw are taken from the headset's forward direction ([`XRPose.transform`](https://developer.mozilla.org/docs/Web/API/XRPose/transform)).

## Controller buttons

| button | action |
|---|---|
| trigger / pinch (press) | straight ahead = where you look now; room-fixed window moves in front of you. With `CLUTCH = "hold"`: hold to steer |
| right **A** | 1st person ↔ 3rd person, twin only (Mac key `c`, below) |
| right **B** quick press | standing → *Sit Down* (R1+B); sitting or prone → *Stand up* (L2+X). StopMove first; blocked in *freeze* and after Damping (Mac key `s`) |
| right **B** hold 0.5 s | Reset / Stand up (below) |
| left **X** quick press | inset on → see-through → off (Mac key `v`) |
| left **X** hold 0.5 s | **twin only:** StopMove, then the dog teleports back to its start, standing (`rt/twin/cmd`, `TELEPORT_HOLD_S`, Mac key `t`). Blocked after Damping; does nothing on the real dog |
| left **Y** quick press | screen room-fixed ↔ head-centred (Mac key `h`). Meta advises against head-locked content ([Comfort](https://developers.meta.com/horizon/design/comfort/)) |
| left **Y** hold 0.5 s | **twin only:** maze way-out hint on/off (`rt/twin/cmd` `{"cmd": "hint"}`, twin v1.10.0+, `HINT_HOLD_S`, Mac key `g`). Does not move the dog; does nothing on the real dog |

Button numbers follow the xr-standard mapping ([WebXR input profiles](https://github.com/immersive-web/webxr-input-profiles)); untested on the headset.

## Right B button = Sit/Stand (quick) and Reset (hold)

A quick press of **B** toggles Sit ↔ Stand up. Hold **B** on the right controller for 0.5 s (`RESET_HOLD_S`): StopMove, then *Reset / Stand up* (L2+X). Since v1.1.11 B no longer teleports in the twin: hold left **X** for that. After Damping (Mac key `0`) B is blocked, so only the person at the Mac (key `1`) can reset. Desktop test: key `s` (quick) and `b` (hold). B is xr-standard button 5 ([WebXR input profiles](https://github.com/immersive-web/webxr-input-profiles)); untested on the headset.

## Third-person view (twin only)

`MAIN_VIEW = "third"` starts with the twin's chase camera (1.5 m behind, 0.8 m up) as the big screen and the dog's own camera in the inset (labelled DOG VIEW). Right **A** or Mac key `c` swaps live. For a sharp big screen use twin v1.7.1 or later (chase cam 1280×720 at 15 fps). On the real dog there is no outside camera, so the switch is refused and the view stays first person.

![Third-person view in the twin: chase camera as the main screen, the dog's own camera in the DOG VIEW inset](docs/third_person.png)

## Mac preview = exact copy of the headset view

With `PREVIEW = "mirror"` (default) the script opens `http://localhost:8444/?mirror=1` in the Mac's browser. It draws the same page as the headset (video, header, gauge, zones, inset, see-through), mirrors your head angles, and never steers. The Mac keys work in that tab: `0` Damping, `1` Reset, `m`+`y` mode, `v` inset, `h` screen, `s` sit/stand, `c` 1st/3rd person, `t` teleport (twin), `q` quit. `Ctrl+C` in the terminal also stops the dog and quits. `PREVIEW = "opencv"` brings back the old OpenCV window.

## Safety

- **Dead-man.** StopMove is sent when no pose arrives for `POSE_LOST_STOP_S` (0.3 s), which happens when the headset comes off, the page closes or Wi-Fi drops. It is also sent when the page is hidden.
- **Tilt abort.** If your head tilts more than `MAX_TILT_ABORT_DEG` (50°) from neutral down or sideways, or more than `MAX_BACK_ABORT_DEG` (35°) up, the script sends StopMove and ignores steering until your head is back inside the dead zone (with `CLUTCH = "hold"`: until you release and press the clutch again).
- **Mac keys** (in the mirror tab) work even in `DRY_RUN`. `0` = Damping (soft e-stop), after which steering stays blocked until `1` = Reset. `m` + `y` changes mode, and `q` quits.
- **Modes:** only *move* lets head tilt walk or turn the dog. *stationary* and *freeze* block steering. There is no *risky* mode here: flips, handstand and two-leg moves are only in the [keyboard menu](https://github.com/emmalieker/unitree-go2air-control-keyboard), locked by `ALLOW_RISKY`. The start mode (default stationary) is approved in the terminal.
- Use a clear area with nobody near the dog. Keep the physical remote in hand (L2+B = soft stop). Close the Unitree app, because only one WebRTC client can connect at a time.
- **Motion sickness.** Watching the video turn while your body stands still is a visual and vestibular mismatch. Meta's comfort guidance says that *"Motion sickness can occur when there is a mismatch between what the user sees and how they move"*. It recommends passthrough at the edges as a stable reference, and avoiding sudden acceleration ([Meta, Comfort](https://developers.meta.com/horizon/design/comfort/)). This is why the panel is world-locked by default (`VIDEO_ANCHOR = "world"`), with passthrough around it and the acceleration limits above. Stop at the first sign of discomfort.

## How it works

```
Go2 camera --WebRTC (unitree_webrtc_connect)--> Mac (this script) --JPEG over WebSocket--> Quest Browser (WebXR page)
Go2 <---- Move / StopMove / virtual remote ---- Mac <---- pitch, yaw, clutch 30x/s ------- XRViewerPose + trigger/pinch
Go2 ----- sportmodestate (mode: sit, prone, damping) ---> Mac
```

All decisions are made on the Mac: neutral, dead zones, ramps, modes, e-stop state and the dead-man. The page only draws the video and gauge and reports the head angles. With `VIDEO_ANCHOR = "head"` (default since v1.4.0) the panel follows your head. With `"world"` the panel stays fixed in the room about 1.5 m away and 60° wide (`PANEL_HFOV_DEG`; 100 fills most of the view), and each trigger pull moves it in front of you.

## Steering module: `steer_tilt.py` (use it in your own app)

The steering maths lives in **`steer_tilt.py`**: head angles in, walking command out. It has no network code and needs only the Python standard library, so a race, a demo or your own script can import it. Its master values (zones, dead zones, abort angles, smoothing, acceleration) are at the top of that file; `go2_metaquest3_gyro.py` keeps the safety side (modes, e-stop, dog state, dead-man) and decides when to send.

```python
import steer_tilt
steer = steer_tilt.TiltSteer()                      # or TiltSteer(FWD_ZONES=[(6, 0.2), (12, 0.4)])
(tx, ty, tz), events = steer.update(
    {"pitch": -14.0, "yaw": 5.0, "roll": 0.0, "held": True}, dt=0.05)   # deg; pitch + = head up, yaw + = left
x, y, z = steer.ramp(0.05)                           # acceleration-limited Move (1008): m/s, m/s, rad/s
steer.stop()                                         # after StopMove, or when your safety check blocks
```

`events` reports `"clutch"` (neutral set), `"release"` and `("abort", deg)` (tilted too far: send StopMove). The sister repo [unitree-go2air-control-metaquest3-handheld](https://github.com/emmalieker/unitree-go2air-control-metaquest3-handheld) has `steer_sticks.py` with the same interface (`NAME`, `INPUT`, `MASTER`, `update`, `engaged`, `ramp`, `stop`, `hud`), so an app can swap one steering method for another.

## Setup

```bash
pip install -r requirements.txt
python3 go2_metaquest3_gyro.py
```

1. **First test, no dog and no headset:** set `CAMERA_SOURCE = 0` and `ROBOT_CONNECT = False` (the defaults connect to the dog). Open `http://localhost:8444` in a Mac browser. Holding the mouse button and dragging stands in for the clutch and your head.
2. **Quest connection.** WebXR only runs in a secure context: https, or `http://localhost` ([W3C WebXR](https://www.w3.org/TR/webxr/)).
   - `QUEST_LINK = "usb"` (default): connect a USB-C cable, enable Quest developer mode and run `brew install android-platform-tools`. The script runs `adb reverse tcp:8444 tcp:8444`. In the Quest browser, open `http://localhost:8444` and press **Enter headset view**.
   - `QUEST_LINK = "wifi"`: the script makes a self-signed certificate in `certs/` (git-ignored) and prints `https://<Mac IP>:8444`. Accept the browser warning on the Quest.
   - `QUEST_LINK = "both"` (v1.2.7): USB `http://localhost:8444` and Wi-Fi `https://<Mac IP>:8450` (`WIFI_PORT`) at the same time. The race sets this for you.
3. **With the dog:** keep `CAMERA_SOURCE = "dog"` and `ROBOT_CONNECT = True` (defaults), and set `DRY_RUN = True` first. Then set `DRY_RUN = False` and switch to *move* with `m` + `y`.

The port is 8444, so this script and the gaze script (8443) don't collide. All settings are master values at the top of the script; the steering values are at the top of `steer_tilt.py`.

## Test in the digital twin first

```bash
python run_with_twin.py      # macOS and Windows: starts the twin if none is running, then this script
```
Use your venv's Python, e.g. `~/.venvs/go2/bin/python run_with_twin.py` (macOS) or `..\.venv\Scripts\python run_with_twin.py` (Windows).

`run_with_twin.py` puts the twin's `twin_shim/` first on `PYTHONPATH` and sets `GO2_TWIN=1`. The script then applies `TWIN_PRESET`: twin camera, `ROBOT_CONNECT = True`, `DRY_RUN = False`. If `GO2_TWIN=1` is set but the real `unitree_webrtc_connect` was loaded, the script refuses to start. Open `http://localhost:8444`, type `yes`, and press `m` + `y` for move mode. To test the auto stand-up, sit the twin with key `2` in its terminal, then tilt. If the twin lives somewhere else, set `TWIN_DIR=/path/to/unitree-go2air-digital-twin`.

## Use in the race

This script can be one of the steering methods of the [Go2 race](https://github.com/emmalieker/unitree-go2air-race-metaquest3) (race v2.0.0 or newer). You do not start it yourself: the race referee starts it when a player picks **HEAD TILT** in the race menu, and stops it again afterwards.

- The race hook is only active when the referee sets `GO2_RACE=1`. It then loads `race_link.py` and `race_hud.js` from the race folder (`GO2_RACE_DIR`). Run on its own, the script behaves exactly as before.
- In the race, steering is locked until GO, the race display (ready text, clock, laps, checkpoints, results) is drawn on top of this page, and the referee sets the ports, the twin address and the mode.
- Ready = hold **both triggers** until the text has filled green. Click **both sticks** = back to the race menu.

## Requirements

Go2 Air (tested family: firmware < 1.1.12, Wi-Fi STA mode), macOS or Windows, Python 3 (3.13 recommended), Meta Quest 3 with Quest Browser. Connection and video use [unitree_webrtc_connect](https://github.com/legion1581/unitree_webrtc_connect). The controller message format comes from [legion1581/unitree_ui – remote-control.md](https://github.com/legion1581/unitree_ui/blob/main/docs/remote-control.md).

## License

MIT. See [LICENSE](LICENSE) and [CITATION.cff](CITATION.cff).
