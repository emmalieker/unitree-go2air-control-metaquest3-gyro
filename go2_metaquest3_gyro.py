"""
go2_metaquest3_gyro.py - steer the Unitree Go2 Air by HEAD TILT in a Meta Quest 3, while you
watch the dog's live front camera.

How it works
  1. This script (on the Mac) receives the dog's front camera over Wi-Fi
     (unitree_webrtc_connect), or a local camera for testing (CAMERA_SOURCE).
  2. It serves a web page. In the Quest browser the page shows the video on a panel
     (passthrough around it) with a tilt gauge. The page reads the headset orientation
     (WebXR XRFrame.getViewerPose) and sends pitch / yaw + the clutch state ~POSE_SEND_HZ
     times per second over a WebSocket. In a desktop browser, holding the mouse button
     and dragging stands in for the head (testing).
  3. This script decides everything (safety, modes, when to send) and sends Move commands.
     The steering maths (dead zones, zones, smoothing, abort, ramp) is in steer_tilt.py,
     an importable module with its own master values: other apps (e.g. a race) can use it.

Steering (CLUTCH in steer_tilt.py: "none" = default, no button to hold | "hold" = only while
the controller trigger or hand pinch is held)
  head DOWN  = walk forward     head UP    = walk backward
  turn RIGHT = rotate right     turn LEFT  = rotate left
  - "none": neutral (straight ahead) = head pose when steering starts. Pulling the trigger (or a
    pinch) sets it again where you look now and, in the room-fixed view, moves the window in
    front of you (RECENTER_ON_TRIGGER). A too-far tilt stops the dog until your head is back
    inside the dead zone.
  - "hold": pressing the clutch sets "neutral" = where your head points at that moment.
  - Inside the dead zone nothing moves. SPEED_STYLE "zones": the speed steps up zone by
    zone (FWD_ZONES / BACK_ZONES / YAW_ZONES; 2 deg hysteresis so it doesn't flicker).
    SPEED_STYLE "linear": speed rises linearly to the full speed at the *_FULL_DEG angle.
  - No sideways walking unless STRAFE_ENABLED (then head roll = sideways).
  - Releasing the clutch = StopMove at once. So does: no pose message for POSE_LOST_STOP_S
    (headset off, page closed, Wi-Fi drop), a tilt beyond MAX_TILT_ABORT_DEG (head up: MAX_BACK_ABORT_DEG; latched
    until you release and press again), leaving move mode, or key 0.
  - Dog sitting or prone (read from the dog's sportmodestate) + clutch + tilt beyond the
    dead zone -> Reset / Stand up (L2+X) first, wait its measured finish time, then move.
    Damping (mode 7) is NOT auto-reset: press 1 on the Mac.

Modes (as in the action menu); the start mode is approved in the terminal with 'yes'
  stationary : nothing moves from the head (this script has no in-place actions).
  move       : head tilt WALKS and TURNS the dog.
  risky      : none in this script. Flips, handstand and two-leg moves are in
               go2_keyboard.py (locked by ALLOW_RISKY there).
  freeze     : NO body motion.

Inset window (top-right of the video; INSET_ON)
  twin    : third-person chase camera of the simulated dog (needs a twin that publishes
            CHASE_TOPIC; shows "waiting" otherwise).
  real dog: a transparent hole in the panel: the Quest passthrough shows through it.
            (Web pages get no camera pixels on Quest; Meta: "There is no way to get to the
            pixels of the passthrough content", developers.meta.com/horizon/documentation/web/webxr-mixed-reality/)
  Left X button (or Mac key v) cycles: inset on -> see-through (video faded
  to PEEK_ALPHA, room visible) -> off.

Right controller B: quick press = Sit <-> Stand up; hold RESET_HOLD_S = StopMove + Reset / Stand up
(L2+X). Blocked after Damping (key 0): only Mac key 1 resets then. Left X held TELEPORT_HOLD_S =
twin only: StopMove + dog back to its start (Mac key t). Right A = 1st <-> 3rd person (MAIN_VIEW, twin only; the chase cam becomes the
main view and the dog's own camera moves into the inset).

Mac preview (PREVIEW = "mirror"): the script opens http://localhost:PORT/?mirror=1 in the Mac
browser. It draws the SAME page as the headset (video, gauge, zones, inset, header), watch-only.

Keys on the Mac (mirror tab or preview window focused; keys send even in DRY_RUN)
  0 = DAMPING (L2+B, soft e-stop; head steering stays blocked until 1)
  1 = Reset / Stand up from a fall (L2+X)
  v = inset on / see-through / off (headset: left X)    h = screen room-fixed / head-centred (headset: left Y)
  s = Sit / Stand up toggle (headset: quick right B; hold B = Reset)
  c = 1st / 3rd person, twin only (headset: right A)    t = teleport to start, twin only (hold left X)    g = maze hint, twin only (hold left Y)
  m = pick next mode, then y to approve    q / Esc = quit

Quest setup (same as go2_metaquest3_gaze.py, but port SERVER_PORT)
  QUEST_LINK = "usb" : USB cable, Quest in developer mode, Android platform tools on the Mac
                       (brew install android-platform-tools). The script runs
                       'adb reverse tcp:PORT tcp:PORT'; open http://localhost:PORT in the
                       Quest browser (localhost counts as secure, which WebXR requires).
  QUEST_LINK = "wifi": self-signed certificate (openssl), https://<Mac IP>:PORT on the local
                       network; accept the browser warning.
  Then press "Enter headset view".

Digital twin: python run_with_twin.py (sets GO2_TWIN=1 -> TWIN_PRESET below, twin shim on PYTHONPATH).

Safety: clear area, nobody near the dog, physical remote in hand (L2+B = soft stop),
keyboard 0 on the Mac. Unitree app closed (one WebRTC client at a time).
The video lags (a few hundred ms, not measured). Watching a turning video while your body
stands still can cause motion sickness: stop at the first sign of discomfort.

Requires: pip install unitree_webrtc_connect aiohttp opencv-python numpy
Run:      python3 go2_metaquest3_gyro.py

v1.2.0 (2026-12-08): race hook. Started by go2_race_metaquest3.py (env GO2_RACE), the script
  takes the race's ports / twin address / performance values, adds the race display to its
  page and locks steering during the countdown (race_link.py, race_hud.js in the race repo).
  Started by hand it works exactly as before. CAMERA_SOURCE None = no camera (twin 3rd person).
v1.2.3 (2026-12-10): DRY_RUN default False again (user's choice).
v1.2.4 (2026-12-11): Windows-ready: Ctrl+Break (sent by the race on Windows) stops cleanly like Ctrl+C;
  Wi-Fi certificate without openssl ('cryptography' package).
v1.2.7 (2026-12-11): QUEST_LINK "both" = USB http (SERVER_PORT) + Wi-Fi https (WIFI_PORT); the race
  needs it to reach head tilt over Wi-Fi (with "usb" only the race menu stayed open after READY UP).
v1.2.6 (2026-12-11): race: X-hold teleport blocked between GO and the finish.
v1.3.0 (2026-12-14): steering maths and its master values moved to steer_tilt.py (TiltSteer);
  behaviour unchanged (same commands on 4000 random ticks). Edit steering values there.
v1.4.0 (2026-12-17, user: testers never found the trigger): no trigger needed by default
  (steer_tilt 1.1.0 CLUTCH "none"); the trigger re-sets straight ahead and recentres the
  room-fixed window (RECENTER_ON_TRIGGER; in the race only between GO and the finish);
  head-centred window by default (VIDEO_ANCHOR "head"; left Y switches).
v1.3.1 (2026-12-14): race: GO_SETS_NEUTRAL - a trigger held through GO (READY is both triggers now)
  gets a fresh neutral at GO, so looking down while waiting does not start the dog at once.
Author: Emma L. D. Lieker, 2026-12-04 (1.2.6-1.2.7: 2026-12-11, 1.3.0-1.3.1: 2026-12-14, 1.4.0: 2026-12-17), Version 1.4.0
"""

# =============================================================================
# MASTER VALUES  (edit only this block)
# =============================================================================
CONN_METHOD    = "LocalSTA"     # "LocalSTA" (home Wi-Fi) or "LocalAP"
ROBOT_IP       = None           # None = auto-discover; or "192.168.x.y"
SERIAL_NUMBER  = None           # optional, if several robots are on the network
DISCOVERY_S    = 3
CAMERA_SOURCE  = "dog"              # "dog" = the dog's front camera; 0 = laptop camera; 1, 2... = other cameras
ROBOT_CONNECT  = True          # False = test with a local camera, no robot (nothing is sent)
DRY_RUN        = False           # True = head steering sends nothing (keys 0/1 and StopMove still send)
DEFAULT_MODE   = "stationary" # "stationary" | "move" | "freeze"
CONFIRM_WINDOW_S = 5.0          # time to press y after m (mode changes)

QUEST_LINK     = "usb"          # "usb" (adb reverse, http://localhost) | "wifi" (self-signed https) | "both"
SERVER_PORT    = 8444           # gaze script uses 8443, so both can be installed side by side ("wifi": https here)
WIFI_PORT      = 8450           # "both": Wi-Fi https://<Mac IP>:WIFI_PORT next to USB http on SERVER_PORT (the race sets both)
VIDEO_WIDTH    = 1024           # px; frames are scaled to this width before JPEG
JPEG_QUALITY   = 70             # 0..100
VIDEO_MAX_FPS  = 20             # cap on frames sent to the headset (dog camera gives ~14)

VIDEO_ANCHOR   = "head"         # "head" = panel follows your head (default, user 2026-12-17) | "world" = fixed in the room (left Y switches)
PANEL_DISTANCE_M = 1.5          # video panel distance in front of you
PANEL_HFOV_DEG = 60             # how wide the panel looks (60 = default; 100 = fills most of the view) (camera itself sees ~78 deg)
PANEL_RECENTER_ON_CLUTCH = True # "world": each clutch press moves the panel in front of you
POSE_SEND_HZ   = 30             # pose messages per second from the headset
INSET_ON       = True           # inset window on at start (left X button or Mac key v cycles on/see-through/off)
INSET_CORNER   = "top-right"    # "top-right" | "top-left"
INSET_WIDTH_FRAC = 0.30         # inset width as a fraction of the video width (16:9)
PEEK_ALPHA     = 0.15           # video opacity in "peek" (room visible through it, passthrough only)
ABORT_OUTLINE_PX = 6           # thickness of the red abort border of the tilt gauge
GAUGE_BACK_FRAC = 0.25         # share of the gauge height drawn for BACKWARD (display only; rest = forward)
# Controller buttons (xr-standard indices: 4 = A / X, 5 = B / Y)
BTN_VIEW       = 4              # right A : 1st person <-> 3rd person (twin only; Mac key c)
BTN_B          = 5              # right B : quick press = Sit <-> Stand up (Mac key s); hold = Reset
RESET_HOLD_S   = 0.5            # hold B this long -> Reset / Stand up (L2+X)
TELEPORT_HOLD_S = 0.5           # hold left X this long -> twin only: dog back to its start (quick X = inset)
BTN_INSET      = 4              # left X  : quick = inset on / see-through / off (Mac key v); hold = teleport
BTN_ANCHOR     = 5              # left Y  : quick = screen room-fixed <-> head-centred (Mac key h); hold = maze hint
HINT_HOLD_S    = 0.5            # hold left Y this long -> twin only: maze way-out hint on/off (twin v1.10.0+)
HINT_KEY       = "g"            # Mac key: maze hint on/off (twin only)
MAIN_VIEW      = "first"        # "first" = dog camera big, chase cam in inset | "third" = swapped (twin only)
VIEW_TOGGLE_KEY = "c"           # Mac key for 1st <-> 3rd person
TWIN_CMD_TOPIC = "rt/twin/cmd"  # twin only: X hold sends {"cmd": "reset"} = teleport to start, standing
TELEPORT_KEY   = "t"            # Mac key: teleport to start (twin only)
ANCHOR_TOGGLE_KEY = "h"         # Mac key: screen room-fixed <-> head-centred
SIT_KEY        = "s"            # Mac key: Sit <-> Stand up
INSET_TOGGLE_KEY = "v"          # Mac key: inset on / see-through / off
CHASE_TOPIC    = "rt/twin/chase_cam"   # twin only: third-person camera, JPEG base64 in data["jpg"]
POSE_LOST_STOP_S = 0.3          # no pose message this long -> StopMove (dead-man)

RECENTER_ON_TRIGGER = True      # CLUTCH "none": trigger / pinch = straight ahead is where you look now + room-fixed window in front
                                # (CLUTCH = "none" | "hold" is a steering value in steer_tilt.py)
# Steering values (zones, dead zones, abort angles, smoothing, acceleration) are the master
# values at the top of steer_tilt.py (next to this script). Edit them there.
MOVE_SEND_HZ   = 10             # Move commands per second

AUTO_RESET_WHEN_DOWN = True     # dog sitting / prone + tilt -> Reset (L2+X) first, then move
GO_SETS_NEUTRAL = True          # race: a clutch held through GO gets a fresh neutral (head pose at GO)
DOWN_MODES     = {10: "sitting", 6: "prone (locking posture)"}   # sportmodestate mode -> text (seen on the user's dog 2026-12-03)
DAMPING_MODES  = {7: "damping"} # never auto-reset from these: press 1
WAIT_MODES     = {8: "standing up"}   # dog busy recovering: steering waits until it leaves this mode
STATE_STALE_S  = 1.0            # robot connected but no sportmodestate this long -> steering blocked

# Seconds from the START of the press until the dog stopped moving
# (Go2 Air, 2026-12-03, 20 Hz sportmodestate; same values as go2_gesture.py / go2_keyboard.py).
MEASURED_FINISH_S = {"Soft emergency stop": 1.5, "Reset / Stand up from a fall": 1.2, "Sit Down": 1.2}
COOLDOWN_S     = 0.5            # safety margin after an action has finished
ESTOP_KEY      = "0"            # Mac key -> Damping (L2+B), every mode, even DRY_RUN
RESET_KEY      = "1"            # Mac key -> Reset / Stand up (L2+X)

PRESS_S        = 0.5            # button press duration
SEND_HZ        = 20             # virtual-remote frames per second (real remote ~20 Hz)
NEUTRAL_LEAD_S = 0.3            # neutral frames before an action
NEUTRAL_TAIL_S = 0.5            # neutral frames after an action
PREVIEW        = "mirror"       # "mirror" = Mac browser tab shows EXACTLY the headset page (keys work there)
                                #  | "opencv" = old OpenCV preview window (simpler drawing)
PREVIEW_SCALE  = 0.8            # (opencv only) preview window size factor
DESKTOP_RANGE_DEG = 60          # desktop test: mouse at the canvas edge = this many degrees
LOG_DIR        = "logs"         # relative = next to this script

TWIN_PRESET    = {              # applied only when started via run_with_twin.sh (GO2_TWIN=1)
    "ROBOT_CONNECT": True, "CAMERA_SOURCE": "dog", "DRY_RUN": False, "CONN_METHOD": "LocalSTA",
}
# =============================================================================

import os
import ssl
import sys
import csv
import json
import math
import time
import shutil
import webbrowser
import socket
import base64
import asyncio
import logging
import threading
import signal
import subprocess
from datetime import datetime

import cv2
import numpy as np
from aiohttp import web, WSMsgType

if hasattr(signal, "SIGBREAK"):   # Windows: the race stops this script with Ctrl+Break = same clean stop as Ctrl+C
    signal.signal(signal.SIGBREAK, signal.default_int_handler)

# ---- Steering module: its master values become this script's globals --------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steer_tilt
globals().update({_k: getattr(steer_tilt, _k) for _k in steer_tilt.MASTER})

# ---- Twin preset (before anything is derived) --------------------------------
_TWIN = os.environ.get("GO2_TWIN") == "1"
if _TWIN:
    import unitree_webrtc_connect as _u
    if "twin_shim" not in (getattr(_u, "__file__", "") or ""):
        sys.exit("GO2_TWIN=1 but the REAL unitree_webrtc_connect was loaded. Use run_with_twin.sh.")
    globals().update(TWIN_PRESET)

# ---- Race hook: only when go2_race_metaquest3.py started this script (env GO2_RACE) ----
def _race_hook():
    """The race's settings (ports, twin address, performance) + its display; None = no race."""
    if not os.environ.get("GO2_RACE"):
        return None
    sys.path.insert(0, os.environ.get("GO2_RACE_DIR", ""))
    import race_link
    return race_link.load(globals())


_RACE = _race_hook()

# ---- Derived values ---------------------------------------------------------
logging.basicConfig(level=logging.FATAL)
_HERE      = os.path.dirname(os.path.abspath(__file__))
_LOG_DIR   = LOG_DIR if os.path.isabs(LOG_DIR) else os.path.join(_HERE, LOG_DIR)
_LOG_PATH  = os.path.join(_LOG_DIR, f"go2_metaquest3_gyro_{datetime.now():%Y%m%d_%H%M%S}.csv")
_CERT_DIR  = os.path.join(_HERE, "certs")
_TOPIC_WC  = "rt/wirelesscontroller"
_TOPIC_SPORT = "rt/api/sport/request"   # Sport API: Move 1008, StopMove 1003
_TOPIC_STATE = "rt/lf/sportmodestate"   # body state ~20 Hz (mode: 10 sit, 6 prone, 7 damping)
_MODES     = ["freeze", "stationary", "move"]          # increasing permission
_MODE_CYCLE = ["stationary", "move", "freeze"]         # order offered by key m
_MODE_TEXT = {
    "stationary": "Head steering is OFF (this script has no in-place actions).",
    "move":       "Head tilt WALKS and TURNS the dog" + (" while the clutch is held" if CLUTCH == "hold" else
                  " (no button needed; trigger = look straight ahead again)") + ". Large clear area only.",
    "freeze":     "NO body motion. Head steering is blocked.",
}
_KEYS_BITMAP = ["R1", "L1", "Start", "Select", "R2", "L2", "F1", "F2",
                "A", "B", "X", "Y", "Up", "Right", "Down", "Left"]  # bits 0..15
_ESTOP = ("Soft emergency stop", ["L2", "B"])
_RESET = ("Reset / Stand up from a fall", ["L2", "X"])
_SIT   = ("Sit Down", ["R1", "B"])
_NEUTRAL   = {"lx": 0.0, "ly": 0.0, "rx": 0.0, "ry": 0.0, "keys": 0}
_DT        = 1.0 / SEND_HZ
_CONTROL_HZ = 2 * MOVE_SEND_HZ                          # control loop rate
_PANEL_W_M = 2 * PANEL_DISTANCE_M * math.tan(math.radians(PANEL_HFOV_DEG) / 2)
_GREEN, _RED, _YEL, _WHITE, _GREY = (0, 200, 0), (0, 0, 255), (0, 200, 255), (255, 255, 255), (150, 150, 150)

if not 0 < TURN_YAW_RATE <= 1.5 or not all(0 < v <= 1.5 for _, v in YAW_ZONES):
    sys.exit("TURN_YAW_RATE and YAW_ZONES rates must be between 0 and 1.5 rad/s")
if not 0 < MAX_BACK_ABORT_DEG <= MAX_TILT_ABORT_DEG:
    sys.exit("Need 0 < MAX_BACK_ABORT_DEG <= MAX_TILT_ABORT_DEG")
if not all(0 < v <= 1.0 for _, v in FWD_ZONES + BACK_ZONES):
    sys.exit("FWD_ZONES / BACK_ZONES speeds must be between 0 and 1.0 m/s")
for _n, _z, _lim in (("FWD_ZONES", FWD_ZONES, MAX_TILT_ABORT_DEG), ("BACK_ZONES", BACK_ZONES, MAX_BACK_ABORT_DEG),
                     ("YAW_ZONES", YAW_ZONES, MAX_TILT_ABORT_DEG)):
    _a = [a for a, _ in _z]
    if not _z or _a != sorted(set(_a)) or _a[0] < 0 or _a[-1] >= _lim:
        sys.exit(f"{_n}: start angles must rise, be >= 0 and below its abort limit ({_lim} deg)")
if SPEED_STYLE not in ("zones", "linear"):
    sys.exit('SPEED_STYLE must be "zones" or "linear"')
if not 0.1 <= GAUGE_BACK_FRAC <= 0.5:
    sys.exit("GAUGE_BACK_FRAC must be 0.1..0.5")
if INSET_CORNER not in ("top-right", "top-left") or not 0.1 <= INSET_WIDTH_FRAC <= 0.5:
    sys.exit('INSET_CORNER must be "top-right"/"top-left", INSET_WIDTH_FRAC 0.1..0.5')
_INSET_CYCLE = ["on", "peek", "off"]
if not 0 <= PITCH_DEADZONE_DEG < PITCH_FULL_DEG < MAX_TILT_ABORT_DEG:
    sys.exit("Need 0 <= PITCH_DEADZONE_DEG < PITCH_FULL_DEG < MAX_TILT_ABORT_DEG")
if not 0 <= YAW_DEADZONE_DEG < YAW_FULL_DEG < MAX_TILT_ABORT_DEG:
    sys.exit("Need 0 <= YAW_DEADZONE_DEG < YAW_FULL_DEG < MAX_TILT_ABORT_DEG")
if DEFAULT_MODE not in _MODES:
    sys.exit(f"DEFAULT_MODE must be one of {_MODE_CYCLE}")
if QUEST_LINK not in ("usb", "wifi", "both"):
    sys.exit('QUEST_LINK must be "usb", "wifi" or "both"')
if VIDEO_ANCHOR not in ("world", "head"):
    sys.exit('VIDEO_ANCHOR must be "world" or "head"')
if PREVIEW not in ("mirror", "opencv"):
    sys.exit('PREVIEW must be "mirror" or "opencv"')
_DOG_CAM = CAMERA_SOURCE == "dog"
if not _DOG_CAM and CAMERA_SOURCE is not None and not isinstance(CAMERA_SOURCE, int):
    sys.exit('CAMERA_SOURCE must be "dog", a camera number (0, 1, ...) or None (twin: 3rd person only)')
if _DOG_CAM and not ROBOT_CONNECT:
    sys.exit('ROBOT_CONNECT = False needs a local camera (CAMERA_SOURCE = 0, 1, ...)')
_FINISH = {lab: MEASURED_FINISH_S.get(lab, 2.0) for lab, _ in (_ESTOP, _RESET, _SIT)}


def keys_mask(names):
    return sum(1 << _KEYS_BITMAP.index(n) for n in names)


def allowed_to_move(mode):
    return mode == "move"


# ---- Sending (runs in the asyncio thread) ------------------------------------
class Sender:
    def __init__(self, conn, log):
        self.conn, self.log = conn, log          # conn.datachannel exists only after conn.connect()

    @property
    def ps(self):
        return self.conn.datachannel.pub_sub

    def _row(self, topic, data, note):
        self.log.writerow([datetime.now().isoformat(timespec="milliseconds"), topic, data, note])

    def sport(self, api_id, param, note):
        """Fire-and-forget Sport API request (Move 1008 / StopMove 1003)."""
        req = {"header": {"identity": {"id": int(time.time() * 1000) % 2147483648, "api_id": api_id}},
               "parameter": json.dumps(param)}
        self.ps.publish_without_callback(_TOPIC_SPORT, req, "req")
        self._row(_TOPIC_SPORT, json.dumps({"api_id": api_id, **param}), note)

    async def hold(self, keys, seconds, note):
        frame = {**_NEUTRAL, "keys": keys}
        for _ in range(max(1, round(seconds * SEND_HZ))):
            self.ps.publish_without_callback(_TOPIC_WC, frame)
            self._row(_TOPIC_WC, json.dumps(frame), note)
            await asyncio.sleep(_DT)

    async def press(self, label, buttons):
        await self.hold(0, NEUTRAL_LEAD_S, "neutral")
        await self.hold(keys_mask(buttons), PRESS_S, label)
        await self.hold(0, NEUTRAL_TAIL_S, "neutral")


# ---- Head-tilt control (all state lives in the asyncio thread) ---------------
class Control:
    def __init__(self, mode, sender, log):
        self.mode, self.sender, self.log = mode, sender, log
        self.pose = None                         # (pitch, yaw, clutch, t_received)
        self.src = "-"
        self.steer = steer_tilt.TiltSteer(**{k: globals()[k] for k in steer_tilt.MASTER})
        self.press_pose = None                   # head pose in the message where the clutch went down
        self.press_roll = 0.0
        self.recentre_req = False                # trigger pulled (CLUTCH "none"): new neutral next tick
        self.race_locked = False                 # race lock seen on the last tick (GO = lock -> unlock)
        self.inset = "on" if INSET_ON else "off"
        self.sat = False                         # True after Y sent Sit (until a stand-up is sent)
        self.view_mode = MAIN_VIEW if _TWIN else "first"   # real dog: no 3rd-person camera
        self.anchor = VIDEO_ANCHOR               # "world" | "head", flipped live by Y / key h
        self.roll = 0.0                          # raw head roll (deg) of the last pose
        self.moving, self.last_move, self.last_tick = False, 0.0, None
        self.task, self.busy_until = None, 0.0
        self.estopped = False
        self.dog_mode, self.dog_t = None, 0.0    # from sportmodestate
        self.pending = None                      # (mode, until) waiting for y
        self.msg, self.msg_until = "", 0.0
        self.quit = False
        self.view = {"mode": mode, "status": "starting", "alert": "", "clutch": False,
                     "pitch": 0.0, "yaw": 0.0, "x": 0.0, "z": 0.0, "recenter": 0}
        self.recenter_n = 0

    # -- steering state (kept in self.steer) --
    clutch = property(lambda self: self.steer.clutch)
    abort_latched = property(lambda self: self.steer.abort_latched)
    zones = property(lambda self: self.steer.zones)
    x = property(lambda self: self.steer.x)
    y = property(lambda self: self.steer.y)
    z = property(lambda self: self.steer.z)

    # -- helpers --
    def note(self, text, now=None):
        now = time.monotonic() if now is None else now
        self.msg, self.msg_until = text, now + 3.0
        self.log.writerow([datetime.now().isoformat(timespec="milliseconds"), "-", "-", text])
        print(text)

    def busy(self, now):
        return now < self.busy_until

    def _cancel_task(self):
        if self.task is not None and not self.task.done():
            self.task.cancel()
        self.task = None

    def dispatch(self, action, now, force=False):
        label, buttons = action
        if action is _RESET or action is _ESTOP:
            self.sat = False
        self.busy_until = now + NEUTRAL_LEAD_S + _FINISH[label] + COOLDOWN_S
        if self.sender is None:
            return self.note(f"NO ROBOT: would send {label}", now)
        if DRY_RUN and not force:
            return self.note(f"DRY RUN: would send {label}", now)
        self._cancel_task()
        self.task = asyncio.ensure_future(self.sender.press(label, buttons))
        self.note(f"SENT: {label}", now)

    def send_move(self, x, y, z):
        y = y if STRAFE_ENABLED else 0.0                 # belt and braces: no sideways unless enabled
        note = f"head pitch {self.view['pitch']:+.0f} yaw {self.view['yaw']:+.0f} zones {self.zones}"
        if self.sender is None or DRY_RUN:
            self.log.writerow([datetime.now().isoformat(timespec="milliseconds"), "-", "-",
                               f"{'dry run' if self.sender else 'no robot'}: Move x={x:.3f} y={y:.3f} z={z:.3f} ({note})"])
            return
        self.sender.sport(1008, {"x": round(x, 3), "y": round(y, 3), "z": round(z, 3)}, note)

    def stop_move(self, note):
        """StopMove is always sent when a robot is connected (also in DRY_RUN: harmless)."""
        if self.sender is not None:
            self.sender.sport(1003, {}, note)
        else:
            self.log.writerow([datetime.now().isoformat(timespec="milliseconds"), "-", "-", f"no robot: StopMove ({note})"])
        self.moving = False
        self.steer.stop()

    def halt(self, now, why):
        self._cancel_task()
        self.stop_move(why)
        self.note(f"HALT ({why})", now)

    # -- inputs --
    def on_pose(self, pitch, yaw, clutch, src, roll=0.0):
        if clutch and not (self.pose and self.pose[2]):
            self.press_pose = (pitch, yaw)       # pose AT the press (before the next tick)
            self.press_roll = roll
        self.pose, self.src, self.roll = (pitch, yaw, bool(clutch), time.monotonic()), src, roll

    def headset_reset(self):
        """Right B held: StopMove, then Reset (L2+X). Not after Damping. (Teleport = left X hold.)"""
        now = time.monotonic()
        if self.estopped:
            return self.note(f"B blocked: E-STOPPED, press {RESET_KEY} on the Mac", now)
        self._cancel_task()
        self.stop_move("B reset")
        self.pending = None
        self.dispatch(_RESET, now)

    def teleport(self):
        """Left X held (twin only): StopMove + rt/twin/cmd reset = dog back to its start, standing."""
        now = time.monotonic()
        if not _TWIN:
            return self.note("X hold: teleport works only in the twin", now)
        if self.estopped:
            return self.note(f"X hold blocked: E-STOPPED, press {RESET_KEY} on the Mac", now)
        if _RACE is not None and _RACE.racing():
            return self.note("X hold blocked during the race (READY puts the dog on its start)", now)
        self._cancel_task()
        self.stop_move("X teleport")
        self.pending, self.sat = None, False
        if self.sender is not None:
            self.sender.ps.publish_without_callback(TWIN_CMD_TOPIC, {"cmd": "reset"})
            self.sender._row(TWIN_CMD_TOPIC, '{"cmd": "reset"}', "X hold: twin back to start")
        self.note("twin: back to start", now)

    def hint(self):
        """Left Y held (twin only): rt/twin/cmd hint = maze way-out hint on/off. Does not move the dog."""
        now = time.monotonic()
        if not _TWIN:
            return self.note("Y hold: maze hint works only in the twin", now)
        if self.sender is not None:
            self.sender.ps.publish_without_callback(TWIN_CMD_TOPIC, {"cmd": "hint"})
            self.sender._row(TWIN_CMD_TOPIC, '{"cmd": "hint"}', "Y hold: maze hint toggle")
        self.note("twin: maze hint on/off", now)

    def sit_toggle(self):
        """Quick right B / key s: standing -> Sit (R1+B); sitting or prone -> Stand up (L2+X)."""
        now = time.monotonic()
        if self.estopped:
            return self.note(f"Y blocked: E-STOPPED, press {RESET_KEY} on the Mac", now)
        if self.mode == "freeze":
            return self.note("Y blocked in freeze (no body motion)", now)
        if self.busy(now):
            return self.note("Y ignored: action still running", now)
        down = self.dog_mode in DOWN_MODES or self.sat     # own memory: the dog's mode can lag
        self._cancel_task()
        self.stop_move("Y")
        self.dispatch(_RESET if down else _SIT, now)
        self.sat = not down                      # (dispatch of _RESET already cleared it)

    def toggle_view(self):
        if not _TWIN:
            return self.note("3rd person needs the twin (no chase camera on the real dog)")
        self.view_mode = "third" if self.view_mode == "first" else "first"
        self.note(f"view: {self.view_mode} person")

    def toggle_anchor(self):
        self.anchor = "head" if self.anchor == "world" else "world"
        self.recenter_n += 1                     # room-fixed screen re-appears in front of you
        self.note(f"screen: {'head-centred' if self.anchor == 'head' else 'room-fixed'}")

    def toggle_inset(self):
        self.inset = _INSET_CYCLE[(_INSET_CYCLE.index(self.inset) + 1) % len(_INSET_CYCLE)]
        self.note(f"inset: {self.inset}")

    def on_state(self, msg):
        if _RACE is not None:
            _RACE.on_state(msg)                          # position for the race
        d = msg.get("data", {}) if isinstance(msg, dict) else {}
        if isinstance(d, dict) and d.get("mode") is not None:
            self.dog_mode, self.dog_t = int(d["mode"]), time.monotonic()

    def key(self, ch):
        now = time.monotonic()
        if ch == ESTOP_KEY:
            self._cancel_task()
            self.stop_move("e-stop key")
            self.pending, self.estopped = None, True
            self.dispatch(_ESTOP, now, force=True)
        elif ch == RESET_KEY:
            self.stop_move("reset key")
            self.pending, self.estopped = None, False
            self.dispatch(_RESET, now, force=True)
        elif ch == VIEW_TOGGLE_KEY:
            self.toggle_view()
        elif ch == TELEPORT_KEY:
            self.teleport()
        elif ch == HINT_KEY:
            self.hint()
        elif ch == SIT_KEY:
            self.sit_toggle()
        elif ch == ANCHOR_TOGGLE_KEY:
            self.toggle_anchor()
        elif ch == INSET_TOGGLE_KEY:
            self.toggle_inset()
        elif ch == "m":
            nxt = _MODE_CYCLE[(_MODE_CYCLE.index(self.mode) + 1) % len(_MODE_CYCLE)]
            self.pending = (nxt, now + CONFIRM_WINDOW_S)
            print(f"\nMode {nxt.upper()}: {_MODE_TEXT[nxt]}\nPress y in the preview window to approve.")
        elif ch == "y" and self.pending and now <= self.pending[1]:
            self.mode, self.pending = self.pending[0], None
            if self.moving and not allowed_to_move(self.mode):
                self.stop_move("mode change")
            self.note(f"mode approved: {self.mode}", now)
        elif ch in ("q", "\x1b"):
            self.quit = True

    def _recentre_ok(self):
        """Trigger recentre allowed: RECENTER_ON_TRIGGER, or in a race between GO and the finish."""
        return CLUTCH == "none" and (RECENTER_ON_TRIGGER or (_RACE is not None and _RACE.racing()))

    def trigger(self):
        """Trigger / pinch pulled (CLUTCH "none"): straight ahead = here, room-fixed window in front."""
        if not self._recentre_ok():
            return
        self.recentre_req = True
        self.recenter_n += 1

    # -- one control step --
    def tick(self, now):
        dt = 0.0 if self.last_tick is None else min(0.2, now - self.last_tick)
        self.last_tick = now
        pose_ok = self.pose is not None and now - self.pose[3] <= POSE_LOST_STOP_S
        pitch, yaw, held = (self.pose[0], self.pose[1], self.pose[2]) if pose_ok else (0.0, 0.0, False)
        if CLUTCH == "none":
            held = pose_ok                       # no button: steering is on while the headset sends a pose
        blocked = ""

        # Race GO (lock ends) with the clutch held: re-press it now, so neutral = head pose at GO.
        race_locked = _RACE is not None and _RACE.locked()
        if GO_SETS_NEUTRAL and self.race_locked and not race_locked and held:
            if CLUTCH == "none":
                self.recentre_req = True
            else:
                self.steer.clutch, self.steer.abort_latched = False, False
                self.press_pose, self.press_roll = (pitch, yaw), self.roll
        self.race_locked = race_locked

        # Steering module: clutch edges, neutral, abort, smoothing, zones -> target (tx, ty, tz).
        was_clutched = self.clutch
        (tx, ty, tz), events = self.steer.update(
            {"pitch": pitch, "yaw": yaw, "roll": self.roll, "held": held,
             "press_pose": self.press_pose, "press_roll": self.press_roll, "recentre": self.recentre_req}, dt)
        self.recentre_req = False
        for ev in events:
            if ev == "clutch":
                if CLUTCH == "hold":
                    self.recenter_n += 1
                self.note("steering on: straight ahead set" if CLUTCH == "none" else "clutch: neutral set", now)
            elif ev == "neutral":
                if self.moving:
                    self.stop_move("recentred")
                self.note("straight ahead set (trigger)", now)
            elif isinstance(ev, tuple) and ev[0] == "abort":
                self.halt(now, f"tilt beyond {ev[1]} deg - " +
                          ("look straight ahead again" if CLUTCH == "none" else "release and press again"))
        if not held and (was_clutched or self.moving):
            self.stop_move("pose lost" if not pose_ok else "clutch released")
        wants = tx != 0.0 or ty != 0.0 or tz != 0.0

        # Gates (any gate -> stop now, no ramp).
        state_fresh = self.sender is None or now - self.dog_t <= STATE_STALE_S
        if self.clutch and wants:
            if _RACE is not None and _RACE.locked():
                blocked = _RACE.LOCK_TEXT                # race countdown / race menu
            elif self.estopped:
                blocked = f"E-STOPPED: press {RESET_KEY} on the Mac"
            elif not allowed_to_move(self.mode):
                blocked = f"steering blocked in {self.mode}"
            elif not state_fresh:
                blocked = "no dog state (sportmodestate)"
            elif self.busy(now):
                blocked = "waiting for the action to finish"
            elif self.sender is not None and self.dog_mode in WAIT_MODES:
                blocked = f"dog {WAIT_MODES[self.dog_mode]}: wait"
            elif self.sender is not None and self.dog_mode in DAMPING_MODES:
                blocked = f"dog in {DAMPING_MODES[self.dog_mode]}: press {RESET_KEY} on the Mac"
            elif self.sender is not None and self.dog_mode in DOWN_MODES:
                if AUTO_RESET_WHEN_DOWN:
                    self.dispatch(_RESET, now)
                    blocked = f"dog {DOWN_MODES[self.dog_mode]}: standing up first"
                else:
                    blocked = f"dog {DOWN_MODES[self.dog_mode]}: press {RESET_KEY} first"
        if blocked:
            if self.moving:
                self.stop_move(blocked)
            tx = ty = tz = 0.0
        elif self.clutch:
            self.steer.ramp(dt)
            active = abs(self.x) > 1e-3 or abs(self.y) > 1e-3 or abs(self.z) > 1e-3
            if active and now - self.last_move >= 1.0 / MOVE_SEND_HZ - 1e-3:
                self.send_move(self.x, self.y, self.z)
                self.moving, self.last_move = True, now
            elif not active and self.moving:
                self.stop_move("head back in dead zone")

        if self.pending and now > self.pending[1]:
            self.pending = None
            self.note("mode confirmation timed out", now)
        dog = ("-" if self.sender is None else
               DOWN_MODES.get(self.dog_mode) or DAMPING_MODES.get(self.dog_mode) or
               WAIT_MODES.get(self.dog_mode) or f"mode {self.dog_mode}")
        status = ("E-STOPPED" if self.estopped else
                  f"moving x {self.x:+.2f} m/s  z {self.z:+.2f} rad/s" +
                  (f"  y {self.y:+.2f}" if STRAFE_ENABLED else "") +
                  (f"  zone F{self.zones['f']} B{self.zones['b']} T{self.zones['y']}" if SPEED_STYLE == "zones" else "")
                  if self.moving else
                  f"busy {self.busy_until - now:.1f}s" if self.busy(now) else
                  ("tilt head to steer" + (", trigger = straight ahead" if self._recentre_ok() else "") if CLUTCH == "none" else
                   "clutch held" if self.clutch else "hold trigger + tilt head to steer"))
        if blocked:
            status += f" | {blocked}"
        if now < self.msg_until:
            status += f" | {self.msg}"
        if not pose_ok:
            status += " | no headset pose"
        if self.sender is not None:
            status += f" | dog: {dog}"
        if DRY_RUN:
            status += " | DRY RUN"
        hud = self.steer.hud()
        sp, sy = hud["pitch"], hud["yaw"]
        self.view = {"mode": self.mode, "status": status, "clutch": self.clutch,
                     "pitch": sp, "yaw": sy, "x": self.x, "z": self.z, "recenter": self.recenter_n,
                     "zones": dict(self.zones), "inset": self.inset, "anchor": self.anchor, "view": self.view_mode,
                     "alert": (f"E-STOP - press {RESET_KEY} on the Mac" if self.estopped else
                               f"press y on the Mac to approve {self.pending[0].upper()}" if self.pending else
                               ("tilt too far - look straight ahead again" if CLUTCH == "none" else
                                "tilt too far - release the clutch") if self.abort_latched else "")}


# ---- Web page (served to the Quest browser) ----------------------------------
PAGE = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Go2 head-tilt control</title>
<style>body{margin:0;background:#111;color:#eee;font:16px system-ui,sans-serif}
#bar{padding:10px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
button{font-size:20px;padding:10px 18px;border-radius:8px}canvas{display:block;max-width:100%;cursor:grab;touch-action:none}</style>
</head><body><div id="bar"><button id="xr" disabled>Checking WebXR...</button><span id="info">connecting...</span>
<span id="hint">Desktop test: hold the mouse button and drag (= clutch + head).</span></div>
<canvas id="c"></canvas>
<script>
const CFG = __CFG__;
const MIRROR = new URLSearchParams(location.search).has('mirror');   // Mac preview: watch only, keys -> Mac keys
const cv = document.getElementById('c'), ctx = cv.getContext('2d');
const info = document.getElementById('info'), btn = document.getElementById('xr');
cv.width = CFG.canvas_w; cv.height = Math.round(CFG.canvas_w * 9 / 16);
let img = null, chase = null, st = {}, head = {pitch: 0, yaw: 0, roll: 0}, clutch = false, ws = null, xrOn = false, seq = 0, shownSeq = 0;

function connect() {
  ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws' + (MIRROR ? '?mirror=1' : ''));
  ws.binaryType = 'arraybuffer';
  ws.onopen = () => { info.textContent = 'connected'; };
  ws.onclose = () => { info.textContent = 'disconnected - retrying'; setTimeout(connect, 1000); };
  ws.onmessage = async (e) => {
    if (typeof e.data === 'string') { st = JSON.parse(e.data); return; }
    const kind = new Uint8Array(e.data, 0, 1)[0];          // 0 = dog video, 1 = chase camera
    if (kind === 1) { const b = await createImageBitmap(new Blob([e.data.slice(1)], {type: 'image/jpeg'}));
                      if (chase) chase.close(); chase = b; return; }
    const my = ++seq;
    const bmp = await createImageBitmap(new Blob([e.data.slice(1)], {type: 'image/jpeg'}));
    if (my < shownSeq) { bmp.close(); return; }
    shownSeq = my;
    if (img) img.close();
    img = bmp;
    const h = Math.round(cv.width * bmp.height / bmp.width);
    if (cv.height !== h) cv.height = h;
  };
}
connect();

function sendPose(src, ok) {
  if (ws && ws.readyState === 1)
    ws.send(JSON.stringify(ok ? {pitch: head.pitch, yaw: head.yaw, roll: head.roll || 0, clutch, src} : {lost: true, src}));
}
function sendHint() { if (ws && ws.readyState === 1) ws.send(JSON.stringify({hint: true})); }
function sendTeleport() { if (ws && ws.readyState === 1) ws.send(JSON.stringify({teleport: true})); }
function sendReset() { if (ws && ws.readyState === 1) ws.send(JSON.stringify({reset: true})); }
function sendView() { if (ws && ws.readyState === 1) ws.send(JSON.stringify({toggle: 'view'})); }
function sendSit() { if (ws && ws.readyState === 1) ws.send(JSON.stringify({toggle: 'sit'})); }
function sendAnchor() { if (ws && ws.readyState === 1) ws.send(JSON.stringify({toggle: 'anchor'})); }
function sendToggle() { if (ws && ws.readyState === 1) ws.send(JSON.stringify({toggle: 'inset'})); }

function label(text, x, y, size, maxW, color) {
  ctx.font = `bold ${size}px system-ui,sans-serif`;
  if (maxW) { const w = ctx.measureText(text).width; if (w > maxW) { size = Math.floor(size * maxW / w); ctx.font = `bold ${size}px system-ui,sans-serif`; } }
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
  ctx.lineWidth = Math.max(3, size / 6); ctx.strokeStyle = 'rgba(0,0,0,0.8)'; ctx.strokeText(text, x, y);
  ctx.fillStyle = color || '#fff'; ctx.fillText(text, x, y);
}

const ZCOL = ['rgba(60,220,60,0.95)', 'rgba(255,220,0,0.95)', 'rgba(255,140,0,0.95)', 'rgba(255,80,200,0.95)'];
function gauge(W, H) {       // tilt gauge: red box = abort limit, grey = dead zone, coloured = speed zones
  const S = Math.round(H * 0.34), x0 = W - S - 16, y0 = H - S - 16, cx = x0 + S / 2;
  const k = (S / 2) / CFG.abort;                                 // px per degree (sideways)
  const kb = S * CFG.back_frac / CFG.back_abort, kf = S * (1 - CFG.back_frac) / CFG.abort;  // px/deg up, down
  const cy = y0 + S * CFG.back_frac;                            // backward drawn small (GAUGE_BACK_FRAC)
  ctx.fillStyle = 'rgba(0,0,0,0.55)'; ctx.fillRect(x0, y0, S, S);
  const Z = CFG.zones, z = st.zones || {f: 0, b: 0, y: 0};
  if (Z) {                     // zone i edge: yaw start, fwd start (down), back start (up, or abort if none)
    ctx.fillStyle = 'rgba(255,255,255,0.18)';
    const nf = Z.fwd.length, fl = Z.fwd[nf - 1];                 // last forward zone: tint from its edge to the bottom
    ctx.fillStyle = ZCOL[(nf - 1) % ZCOL.length].replace('0.95', '0.22');
    ctx.fillRect(x0, cy + fl * kf, S, S - (cy - y0) - fl * kf);
    ctx.fillStyle = 'rgba(255,255,255,0.18)';
    ctx.fillRect(cx - Z.yaw[0] * k, cy - Z.back[0] * kb, 2 * Z.yaw[0] * k, Z.back[0] * kb + Z.fwd[0] * kf);
    const n = Math.max(Z.fwd.length, Z.back.length, Z.yaw.length);
    for (let i = 1; i < n; i++) {
      const ya = Z.yaw[Math.min(i, Z.yaw.length - 1)], fa = Z.fwd[Math.min(i, Z.fwd.length - 1)];
      const ba = i < Z.back.length ? Z.back[i] : CFG.back_abort;
      const on = Math.max(z.f, z.b, z.y) > i;
      ctx.strokeStyle = ZCOL[(i - 1) % ZCOL.length]; ctx.lineWidth = on ? 4 : 2;
      ctx.strokeRect(cx - ya * k, cy - ba * kb, 2 * ya * k, ba * kb + fa * kf);
    }
  } else {
    ctx.fillStyle = 'rgba(255,255,255,0.18)';
    ctx.fillRect(cx - CFG.yaw_dz * k, cy - CFG.pitch_dz * kb, 2 * CFG.yaw_dz * k, CFG.pitch_dz * (kb + kf));
    ctx.strokeStyle = 'rgba(0,200,255,0.9)'; ctx.lineWidth = 2;
    ctx.strokeRect(cx - CFG.yaw_full * k, cy - CFG.pitch_full * kb, 2 * CFG.yaw_full * k, CFG.pitch_full * (kb + kf));
  }
  ctx.strokeStyle = 'rgba(255,60,60,0.95)'; ctx.lineWidth = CFG.abort_px; ctx.strokeRect(x0, y0, S, S);
  label('FORWARD', cx, y0 + S - 12, 14); label('BACKWARD', cx, y0 + 12, 14);
  label('L', x0 + 12, cy, 14); label('R', x0 + S - 12, cy, 14);
  // dot: head down (pitch < 0) is drawn DOWN, head left (yaw > 0) drawn LEFT
  const px = cx - Math.max(-CFG.abort, Math.min(CFG.abort, st.yaw || 0)) * k;
  const pp = Math.max(-CFG.abort, Math.min(CFG.back_abort, st.pitch || 0)), py = cy - pp * (pp > 0 ? kb : kf);
  const zmax = Math.max(z.f || 0, z.b || 0, z.y || 0);
  ctx.fillStyle = !st.clutch ? '#888' : (zmax ? ZCOL[(zmax - 1) % ZCOL.length] : '#fff');
  ctx.beginPath(); ctx.arc(px, py, 9, 0, 2 * Math.PI); ctx.fill();
  if (zmax) label(`zone ${zmax}`, cx, cy, 14);
}

function inset(W, H, top) {  // top-right (or left) window: chase camera (twin) or passthrough hole
  const w = Math.round(W * CFG.inset_w), h = Math.round(w * 9 / 16), m = 12;
  const x = CFG.inset_corner === 'top-left' ? m : W - w - m, y = top + m;
  const third = CFG.chase && st.view === 'third';
  if (CFG.chase) {
    const pic = third ? img : chase;            // 3rd person: the dog camera goes small
    ctx.fillStyle = '#000'; ctx.fillRect(x, y, w, h);
    if (pic) ctx.drawImage(pic, x, y, w, h); else label(third ? 'dog camera: waiting' : 'chase camera: waiting', x + w / 2, y + h / 2, 16, w - 10);
  } else {
    ctx.clearRect(x, y, w, h);                 // alpha 0 -> headset passthrough shows through
    if (!xrOn) label('passthrough (in headset)', x + w / 2, y + h / 2, 16, w - 10, '#aaa');
  }
  ctx.lineWidth = 3; ctx.strokeStyle = '#fff'; ctx.strokeRect(x, y, w, h);
  label(!CFG.chase ? 'ROOM' : (third ? 'DOG VIEW' : 'TWIN VIEW'), x + 40, y + 14, 12);
}

function draw() {
  const W = cv.width, H = cv.height;
  const peek = st.inset === 'peek';
  ctx.clearRect(0, 0, W, H);                   // transparent: passthrough shows where nothing is drawn
  ctx.globalAlpha = peek ? CFG.peek_alpha : 1;
  if (!peek || !CFG.passthrough) { ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H); }
  const main = (CFG.chase && st.view === 'third') ? chase : img;
  if (main) ctx.drawImage(main, 0, 0, W, H); else label('waiting for video...', W / 2, H / 2, 36);
  ctx.globalAlpha = 1;
  if (peek) label('SEE THROUGH', W / 2, H * 0.15, Math.round(H * 0.04));
  const fs = Math.round(H * 0.04);
  if (st.inset === 'on') inset(W, H, fs * 1.8);
  const s = `${(st.mode || '-').toUpperCase()}  |  ${st.status || 'waiting for server'}`;
  ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(0, 0, W, fs * 1.8);
  label(s, W / 2, fs * 0.9, fs, W - 20);
  if (st.alert) { ctx.fillStyle = 'rgba(180,0,0,0.75)'; ctx.fillRect(0, H / 2 - fs, W, fs * 2);
                  label(st.alert, W / 2, H / 2, fs, W - 20); }
  ctx.lineWidth = 4; ctx.strokeStyle = st.clutch ? '#3f3' : 'rgba(255,255,255,0.35)';
  ctx.strokeRect(2, 2, W - 4, H - 4);
  gauge(W, H);
}

// ---- Desktop test: mouse button = clutch, drag = head ----
function mouseHead(e) { const r = cv.getBoundingClientRect();
  head = {yaw: -((e.clientX - r.left) / r.width - 0.5) * 2 * CFG.desk_range,
          pitch: -((e.clientY - r.top) / r.height - 0.5) * 2 * CFG.desk_range}; }
cv.addEventListener('pointerdown', (e) => { if (xrOn || MIRROR) return; mouseHead(e); clutch = true; sendPose('mouse', true); });  // send now: neutral = press point
cv.addEventListener('pointermove', (e) => { if (!xrOn) mouseHead(e); });
for (const ev of ['pointerup', 'pointerleave', 'pointercancel']) cv.addEventListener(ev, () => { if (!xrOn) clutch = false; });
setInterval(() => { if (!xrOn && !MIRROR) sendPose('mouse', document.visibilityState === 'visible'); }, 1000 / CFG.send_hz);
document.addEventListener('keydown', (e) => {
  if (MIRROR) { const k = e.key === 'Escape' ? '\x1b' : e.key;          // same keys as the Mac preview window
    if (k.length === 1 && !e.repeat && ws && ws.readyState === 1) ws.send(JSON.stringify({key: k})); return; }
  if (e.key === CFG.toggle_key) sendToggle();
  if (e.key === 'b' && !e.repeat) sendReset();
  if (e.key === CFG.teleport_key && !e.repeat) sendTeleport();        // desktop test: = hold X
  if (e.key === CFG.hint_key && !e.repeat) sendHint();                // desktop test: = hold Y
  if (e.key === CFG.anchor_key && !e.repeat) sendAnchor();
  if (e.key === CFG.sit_key && !e.repeat) sendSit();
  if (e.key === CFG.view_key && !e.repeat) sendView(); });          // desktop test: b = controller B
function loop2d() { if (xrOn) return; draw(); requestAnimationFrame(loop2d); }
requestAnimationFrame(loop2d);

// ---- Headset: WebXR viewer pose -> pitch / yaw ----
let xrMode = null;
async function initXR() {
  if (!window.isSecureContext) { btn.textContent = 'WebXR needs https or http://localhost'; return; }
  if (!navigator.xr) { btn.textContent = 'No WebXR here - use the mouse to test'; return; }
  if (await navigator.xr.isSessionSupported('immersive-ar')) xrMode = 'immersive-ar';
  else if (await navigator.xr.isSessionSupported('immersive-vr')) xrMode = 'immersive-vr';
  if (!xrMode) { btn.textContent = 'No immersive WebXR - use the mouse to test'; return; }
  btn.disabled = false;
  btn.textContent = 'Enter headset view (' + (xrMode === 'immersive-ar' ? 'passthrough' : 'VR') + ')';
  btn.onclick = startXR;
}
if (MIRROR) { btn.style.display = 'none'; document.getElementById('hint').textContent =
  `MAC MIRROR of the headset view.  Keys here: ${CFG.estop_key} = DAMPING  ${CFG.reset_key} = RESET  m = mode (y approves)  v = inset  h = screen  c = 1st/3rd person  s = sit/stand  ${CFG.teleport_key} = teleport (twin)  ${CFG.hint_key} = maze hint (twin)  q = quit`; }
else initXR();

function compile(gl, type, src) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; }

function mul(a, b) {                     // 4x4 column-major a * b
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s; }
  return o;
}
function worldPanel(p, sx, sy) {         // translate(C) * rotY(th) * scale(sx, sy, 1)
  const c = Math.cos(p.th), s = Math.sin(p.th);
  return new Float32Array([c * sx, 0, -s * sx, 0, 0, sy, 0, 0, s, 0, c, 0, p.C[0], p.C[1], p.C[2], 1]);
}
function headPanel(m, sx, sy, D) {       // viewer transform * translate(0, 0, -D) * scale(sx, sy, 1)
  return mul(m, new Float32Array([sx, 0, 0, 0, 0, sy, 0, 0, 0, 0, 1, 0, 0, 0, -D, 1]));
}
function headAngles(m) {                 // forward = -Z of the viewer: pitch + = up, yaw + = left
  const f = [-m[8], -m[9], -m[10]];
  return {pitch: Math.asin(Math.max(-1, Math.min(1, f[1]))) * 180 / Math.PI,
          yaw: Math.atan2(-f[0], -f[2]) * 180 / Math.PI,
          roll: Math.asin(Math.max(-1, Math.min(1, m[1]))) * 180 / Math.PI};   // + = left ear down
}

async function startXR() {
  const session = await navigator.xr.requestSession(xrMode, {requiredFeatures: ['local']});
  const gl = document.createElement('canvas').getContext('webgl', {xrCompatible: true, alpha: true});
  session.updateRenderState({baseLayer: new XRWebGLLayer(session, gl)});
  const ref = await session.requestReferenceSpace('local');
  const prog = gl.createProgram();
  gl.attachShader(prog, compile(gl, gl.VERTEX_SHADER,
    'attribute vec2 a;uniform mat4 P,V,M;varying vec2 t;void main(){t=(a+1.0)*0.5;gl_Position=P*V*M*vec4(a,0.0,1.0);}'));
  gl.attachShader(prog, compile(gl, gl.FRAGMENT_SHADER,
    'precision mediump float;varying vec2 t;uniform sampler2D s;void main(){gl_FragColor=texture2D(s,t);}'));
  gl.linkProgram(prog); gl.useProgram(prog);
  const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const aLoc = gl.getAttribLocation(prog, 'a'); gl.enableVertexAttribArray(aLoc);
  gl.vertexAttribPointer(aLoc, 2, gl.FLOAT, false, 0, 0);
  const uP = gl.getUniformLocation(prog, 'P'), uV = gl.getUniformLocation(prog, 'V'), uM = gl.getUniformLocation(prog, 'M');
  const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
                        [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]])
    gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);   // transparent canvas pixels -> passthrough
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  let bSince = null, bFired = false, xSince = null, xFired = false, ySince = null, yFired = false; const prevBtn = {};
  let panel = null, lastSend = 0, seenRecenter = st.recenter || 0, recenter = true;
  session.addEventListener('selectstart', () => {               // trigger / pinch down
    if (CFG.clutch_hold) { clutch = true; sendPose('xr', true); }  // hold: send now (neutral)
    else if (ws && ws.readyState === 1) ws.send(JSON.stringify({toggle: 'recenter'})); });  // none: straight ahead here
  session.addEventListener('selectend', () => { clutch = false; });      // released
  session.addEventListener('end', () => { xrOn = false; clutch = false; sendPose('xr', false); requestAnimationFrame(loop2d); });
  xrOn = true; clutch = false;
  session.requestAnimationFrame(function onFrame(t, frame) {
    session.requestAnimationFrame(onFrame);
    const pose = frame.getViewerPose(ref);
    const ok = !!pose && session.visibilityState === 'visible';
    if (!pose) { if (t - lastSend >= 1000 / CFG.send_hz) { sendPose('xr', false); lastSend = t; } return; }
    const m = pose.transform.matrix;
    head = headAngles(m);
    const pressed = (hand, idx) => { for (const src of session.inputSources) { const g = src.gamepad;
      if (src.handedness === hand && g && g.buttons.length > idx && g.buttons[idx].pressed) return true; } return false; };
    const edge = (name, now) => { const was = prevBtn[name]; prevBtn[name] = now; return now && !was; };
    if (edge('A', pressed('right', CFG.btn.view))) sendView();      // right A: 1st <-> 3rd person
    const xDown = pressed('left', CFG.btn.inset);                  // left X: quick = inset cycle, hold = teleport (twin)
    if (xDown) { if (xSince === null) xSince = t;
                 if (!xFired && t - xSince >= CFG.teleport_hold * 1000) { sendTeleport(); xFired = true; } }
    else { if (xSince !== null && !xFired) sendToggle(); xSince = null; xFired = false; }
    const yDown = pressed('left', CFG.btn.anchor);                 // left Y: quick = room-fixed <-> head-centred, hold = maze hint (twin)
    if (yDown) { if (ySince === null) ySince = t;
                 if (!yFired && t - ySince >= CFG.hint_hold * 1000) { sendHint(); yFired = true; } }
    else { if (ySince !== null && !yFired) sendAnchor(); ySince = null; yFired = false; }
    const bDown = pressed('right', CFG.btn.b);                      // right B: quick = sit/stand, hold = reset
    if (bDown) { if (bSince === null) bSince = t;
                 if (!bFired && t - bSince >= CFG.reset_hold * 1000) { sendReset(); bFired = true; } }
    else { if (bSince !== null && !bFired) sendSit(); bSince = null; bFired = false; }
    if (t - lastSend >= 1000 / CFG.send_hz) { sendPose('xr', ok); lastSend = t; }
    if (CFG.recenter_on_clutch && (st.recenter || 0) !== seenRecenter) { seenRecenter = st.recenter; recenter = true; }
    if (recenter) { const th = head.yaw * Math.PI / 180, D = CFG.dist, P = [m[12], m[13], m[14]];
      panel = {th, C: [P[0] - Math.sin(th) * D, P[1], P[2] - Math.cos(th) * D]}; recenter = false; }
    draw();
    const Wm = CFG.panel_w, Hm = Wm * cv.height / cv.width;
    const layer = session.renderState.baseLayer;
    gl.bindFramebuffer(gl.FRAMEBUFFER, layer.framebuffer);
    gl.clearColor(0, 0, 0, xrMode === 'immersive-ar' ? 0 : 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, cv);
    gl.uniformMatrix4fv(uM, false, (st.anchor || CFG.anchor) === 'head' ? headPanel(m, Wm / 2, Hm / 2, CFG.dist)
                                                          : worldPanel(panel, Wm / 2, Hm / 2));
    for (const view of pose.views) {
      const vp = layer.getViewport(view); gl.viewport(vp.x, vp.y, vp.width, vp.height);
      gl.uniformMatrix4fv(uP, false, view.projectionMatrix);
      gl.uniformMatrix4fv(uV, false, view.transform.inverse.matrix);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
  });
}
</script></body></html>"""


def page_html():
    cfg = {"dist": PANEL_DISTANCE_M, "panel_w": round(_PANEL_W_M, 4), "send_hz": POSE_SEND_HZ,
           "canvas_w": VIDEO_WIDTH, "anchor": VIDEO_ANCHOR, "recenter_on_clutch": PANEL_RECENTER_ON_CLUTCH, "clutch_hold": CLUTCH == "hold",
           "pitch_dz": PITCH_DEADZONE_DEG, "pitch_full": PITCH_FULL_DEG, "yaw_dz": YAW_DEADZONE_DEG,
           "yaw_full": YAW_FULL_DEG, "abort": MAX_TILT_ABORT_DEG, "back_abort": MAX_BACK_ABORT_DEG, "back_frac": GAUGE_BACK_FRAC, "desk_range": DESKTOP_RANGE_DEG,
           "zones": ({"fwd": [a for a, _ in FWD_ZONES], "back": [a for a, _ in BACK_ZONES],
                      "yaw": [a for a, _ in YAW_ZONES]} if SPEED_STYLE == "zones" else None),
           "inset_w": INSET_WIDTH_FRAC, "inset_corner": INSET_CORNER, "peek_alpha": PEEK_ALPHA,
           "chase": _TWIN, "abort_px": ABORT_OUTLINE_PX,
           "btn": {"view": BTN_VIEW, "b": BTN_B, "inset": BTN_INSET, "anchor": BTN_ANCHOR}, "view_key": VIEW_TOGGLE_KEY,
           "estop_key": ESTOP_KEY, "reset_key": RESET_KEY, "sit_key": SIT_KEY, "anchor_key": ANCHOR_TOGGLE_KEY, "reset_hold": RESET_HOLD_S, "teleport_hold": TELEPORT_HOLD_S, "teleport_key": TELEPORT_KEY, "hint_hold": HINT_HOLD_S, "hint_key": HINT_KEY, "passthrough": not _TWIN, "toggle_key": INSET_TOGGLE_KEY}
    html = PAGE.replace("__CFG__", json.dumps(cfg))
    return _RACE.inject(html) if _RACE is not None else html      # + race display


def encode_jpeg(img):
    h, w = img.shape[:2]
    if w != VIDEO_WIDTH:
        img = cv2.resize(img, (VIDEO_WIDTH, round(h * VIDEO_WIDTH / w)))
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    return buf.tobytes() if ok else None


def parse_pose(text):
    """WebSocket text -> (pitch, yaw, clutch, roll) | "toggle" | None (lost / invalid)."""
    d = json.loads(text)
    if d.get("toggle") == "inset":
        return "toggle"
    if d.get("toggle") == "anchor":
        return "anchor"
    if d.get("toggle") == "recenter":
        return "recenter"
    if d.get("toggle") == "sit":
        return "sit"
    if d.get("toggle") == "view":
        return "view"
    if d.get("reset") is True:
        return "reset"
    if d.get("teleport") is True:
        return "teleport"
    if d.get("hint") is True:
        return "hint"
    if d.get("lost"):
        return None
    p, y, r = float(d["pitch"]), float(d["yaw"]), float(d.get("roll", 0.0))
    if not (math.isfinite(p) and math.isfinite(y) and math.isfinite(r)):
        return None
    return p, y, bool(d.get("clutch")), r


def make_app(ctl, latest):
    clients = {"ws": None}

    async def index(_request):
        return web.Response(text=page_html(), content_type="text/html")

    async def push(ws):
        last_n = last_c = -1
        while not ws.closed:
            img, n = latest["img"], latest["n"]
            if img is not None and n != last_n:
                last_n, jpg = n, encode_jpeg(img)
                if jpg:
                    await ws.send_bytes(b"\x00" + jpg)
            cj, cn = latest.get("chase"), latest.get("chase_n", 0)
            if cj is not None and cn != last_c and (ctl.inset == "on" or ctl.view_mode == "third"):
                last_c = cn
                await ws.send_bytes(b"\x01" + cj)
            await ws.send_str(json.dumps(_RACE.add_view(ctl.view) if _RACE is not None else ctl.view))
            await asyncio.sleep(1.0 / VIDEO_MAX_FPS)

    async def ws_handler(request):
        ws = web.WebSocketResponse(heartbeat=2.0)
        await ws.prepare(request)
        if request.query.get("mirror"):                   # Mac preview: video + state out, keys in
            ctl.note("Mac mirror connected")
            pusher = asyncio.ensure_future(push(ws))
            try:
                async for msg in ws:
                    if msg.type == WSMsgType.TEXT:
                        try:
                            k = json.loads(msg.data).get("key")
                        except (ValueError, AttributeError):
                            k = None
                        if isinstance(k, str) and len(k) == 1:
                            ctl.key(k)
            finally:
                pusher.cancel()
            return ws
        old, clients["ws"] = clients["ws"], ws            # one controller at a time
        if old is not None:
            await old.close()
        ctl.note(f"viewer connected from {request.remote}")
        pusher = asyncio.ensure_future(push(ws))
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    if _RACE is not None and _RACE.page_msg(msg.data):
                        continue                                 # ready / race menu
                    try:
                        p = parse_pose(msg.data)
                    except (ValueError, TypeError, KeyError):
                        p = None
                    if p == "toggle":
                        ctl.toggle_inset()
                    elif p == "view":
                        ctl.toggle_view()
                    elif p == "sit":
                        ctl.sit_toggle()
                    elif p == "anchor":
                        ctl.toggle_anchor()
                    elif p == "recenter":
                        ctl.trigger()
                    elif p == "reset":
                        ctl.headset_reset()
                    elif p == "teleport":
                        ctl.teleport()
                    elif p == "hint":
                        ctl.hint()
                    elif p is None:
                        ctl.pose = None                    # lost -> dead-man stops next tick
                    else:
                        ctl.on_pose(p[0], p[1], p[2], "ws", p[3])
        finally:
            pusher.cancel()
            if clients["ws"] is ws:
                clients["ws"] = None
                ctl.pose = None
            ctl.note("viewer disconnected")
        return ws

    app = web.Application()
    app.add_routes([web.get("/", index), web.get("/ws", ws_handler)])
    return app


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))                   # no packet is sent
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def _make_cert(cert, key, cn):
    """Self-signed certificate: openssl if on PATH (macOS, Linux), else the 'cryptography' package (Windows)."""
    if shutil.which("openssl"):
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key,
                        "-out", cert, "-days", "825", "-subj", f"/CN={cn}"], check=True, capture_output=True)
        return
    try:
        import datetime as _dt
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
    except ImportError:
        sys.exit("No openssl and no 'cryptography' package for the Wi-Fi certificate: pip install cryptography")
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
    now = _dt.datetime.now(_dt.timezone.utc)
    c = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(now)
         .not_valid_after(now + _dt.timedelta(days=825)).sign(k, hashes.SHA256()))
    with open(key, "wb") as fh:
        fh.write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                 serialization.NoEncryption()))
    with open(cert, "wb") as fh:
        fh.write(c.public_bytes(serialization.Encoding.PEM))


def ssl_context():
    cert, key = os.path.join(_CERT_DIR, "cert.pem"), os.path.join(_CERT_DIR, "key.pem")
    if not (os.path.exists(cert) and os.path.exists(key)):
        os.makedirs(_CERT_DIR, exist_ok=True)
        print("Making a self-signed certificate (once)...")
        _make_cert(cert, key, "go2-metaquest3-gyro")
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ctx.load_cert_chain(cert, key)
    return ctx


def resolve_ip():
    from unitree_webrtc_connect import discover_ip_sn
    if CONN_METHOD != "LocalSTA" or ROBOT_IP:
        return ROBOT_IP
    found = discover_ip_sn(timeout=DISCOVERY_S, device_type="Go2", sn=SERIAL_NUMBER) or {}
    if SERIAL_NUMBER in found:
        return found[SERIAL_NUMBER]
    if len(found) == 1 and not SERIAL_NUMBER:
        return next(iter(found.values()))
    sys.exit(f"Robot not found uniquely ({found}). Set ROBOT_IP or SERIAL_NUMBER.")


def draw_preview(img, view, chase=None):
    """Mac preview: video, status and the same tilt gauge as the headset."""
    h, w = img.shape[:2]
    out = img.copy()
    S = int(h * 0.34)
    x0, y0 = w - S - 16, h - S - 16
    kb = S * GAUGE_BACK_FRAC / MAX_BACK_ABORT_DEG                 # px/deg up (backward drawn small)
    kf = S * (1 - GAUGE_BACK_FRAC) / MAX_TILT_ABORT_DEG           # px/deg down
    cx, cy, k = x0 + S // 2, int(y0 + S * GAUGE_BACK_FRAC), (S / 2) / MAX_TILT_ABORT_DEG
    cv2.rectangle(out, (x0, y0), (x0 + S, y0 + S), _RED, max(2, ABORT_OUTLINE_PX // 2))
    if SPEED_STYLE == "zones":                       # zone edges: yaw / fwd (down) / back (up)
        fa, ba, ya = [a for a, _ in FWD_ZONES], [a for a, _ in BACK_ZONES], [a for a, _ in YAW_ZONES]
        cols = [_GREY, _GREEN, _YEL, (0, 140, 255)]
        for i in range(max(len(fa), len(ba), len(ya))):
            yy, ff = ya[min(i, len(ya) - 1)], fa[min(i, len(fa) - 1)]
            bb = ba[i] if i < len(ba) else MAX_BACK_ABORT_DEG
            cv2.rectangle(out, (int(cx - yy * k), int(cy - bb * kb)), (int(cx + yy * k), int(cy + ff * kf)),
                          cols[min(i, len(cols) - 1)], 1)
    else:
        cv2.rectangle(out, (int(cx - YAW_DEADZONE_DEG * k), int(cy - PITCH_DEADZONE_DEG * kb)),
                      (int(cx + YAW_DEADZONE_DEG * k), int(cy + PITCH_DEADZONE_DEG * kf)), _GREY, 1)
        cv2.rectangle(out, (int(cx - YAW_FULL_DEG * k), int(cy - PITCH_FULL_DEG * kb)),
                      (int(cx + YAW_FULL_DEG * k), int(cy + PITCH_FULL_DEG * kf)), _YEL, 1)
    lim = MAX_TILT_ABORT_DEG
    pp = max(-lim, min(MAX_BACK_ABORT_DEG, view["pitch"]))
    p = (int(cx - max(-lim, min(lim, view["yaw"])) * k), int(cy - pp * (kb if pp > 0 else kf)))
    cv2.circle(out, p, 8, _GREEN if view["clutch"] else _GREY, -1)
    cv2.putText(out, "FORWARD", (cx - 36, y0 + S - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, _WHITE, 1)
    cv2.putText(out, f"MODE: {view['mode'].upper()}", (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, _YEL, 2)
    cv2.putText(out, view["status"][:110], (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, _WHITE, 2)
    if view["alert"]:
        cv2.putText(out, view["alert"], (20, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.8, _RED, 2)
    cv2.putText(out, f"{ESTOP_KEY} = DAMPING   {RESET_KEY} = RESET   {INSET_TOGGLE_KEY} = inset ({view.get('inset', '-')})   {ANCHOR_TOGGLE_KEY} = screen ({view.get('anchor', '-')})   {SIT_KEY} = sit/stand   m = mode   q = quit",
                (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.55, _WHITE, 2)
    if view.get("inset") == "on":                    # same inset as the headset
        iw = int(w * INSET_WIDTH_FRAC); ih = iw * 9 // 16
        ix = 12 if INSET_CORNER == "top-left" else w - iw - 12
        iy = 80
        if _TWIN and chase is not None:
            out[iy:iy + ih, ix:ix + iw] = cv2.resize(chase, (iw, ih))
            cv2.putText(out, "TWIN VIEW", (ix + 6, iy + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, _WHITE, 2)
        else:
            cv2.rectangle(out, (ix, iy), (ix + iw, iy + ih), (40, 40, 40), -1)
            cv2.putText(out, "chase camera: waiting" if _TWIN else "ROOM (passthrough, headset only)",
                        (ix + 6, iy + ih // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.5, _WHITE, 1)
        cv2.rectangle(out, (ix, iy), (ix + iw, iy + ih), _WHITE, 2)
    if PREVIEW_SCALE != 1.0:
        out = cv2.resize(out, None, fx=PREVIEW_SCALE, fy=PREVIEW_SCALE)
    return out


# ---- Main -------------------------------------------------------------------
def main():
    mode = DEFAULT_MODE
    if _TWIN:
        print("\n*** DIGITAL TWIN preset: commands go to go2_twin.py, not the dog ***")
    print(f"\n=== MODE: {mode.upper()} ===\n{_MODE_TEXT[mode]}")
    if not (_RACE is not None and _RACE.approved) and \
            input(f"Type 'yes' to approve mode '{mode}': ").strip().lower() != "yes":
        sys.exit("Mode not approved. Nothing was sent.")
    os.makedirs(_LOG_DIR, exist_ok=True)

    # WebRTC, the web server and the control loop run in one background asyncio loop;
    # OpenCV stays on the main thread (macOS requires GUI calls on the main thread).
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    latest = {"img": None, "n": 0}

    async def on_track(track):
        while True:
            frame = await track.recv()
            latest["img"], latest["n"] = frame.to_ndarray(format="bgr24"), latest["n"] + 1

    fh = open(_LOG_PATH, "w", newline="")
    log = csv.writer(fh)
    log.writerow(["wall_time", "topic", "data_json", "note"])
    log.writerow([datetime.now().isoformat(timespec="milliseconds"), "-", "-",
                  f"mode approved: {mode}; camera: {CAMERA_SOURCE}; dry run: {DRY_RUN}; twin: {_TWIN}"])

    conn = cap = None
    if ROBOT_CONNECT:
        from unitree_webrtc_connect import UnitreeWebRTCConnection, WebRTCConnectionMethod
        ip = resolve_ip()
        print(f"Connecting via {CONN_METHOD} to {ip}...")
        conn = UnitreeWebRTCConnection(getattr(WebRTCConnectionMethod, CONN_METHOD), ip=ip)
    ctl = Control(mode, Sender(conn, log) if conn else None, log)
    if conn is not None:
        async def setup():
            await conn.connect()
            conn.datachannel.pub_sub.subscribe(_TOPIC_STATE, ctl.on_state)
            if _TWIN:
                def on_chase(msg):
                    d = msg.get("data", {}) if isinstance(msg, dict) else {}
                    if isinstance(d, dict) and d.get("jpg"):
                        latest["chase"] = base64.b64decode(d["jpg"])
                        latest["chase_n"] = latest.get("chase_n", 0) + 1
                conn.datachannel.pub_sub.subscribe(CHASE_TOPIC, on_chase)
            if _DOG_CAM:
                conn.video.add_track_callback(on_track)
                conn.video.switchVideoChannel(True)
        asyncio.run_coroutine_threadsafe(setup(), loop).result(timeout=30)
    if _RACE is not None:
        _RACE.start(loop, conn, ctl.key)                 # talk to the race referee
    if not _DOG_CAM and CAMERA_SOURCE is not None:
        cap = cv2.VideoCapture(CAMERA_SOURCE)
        if not cap.isOpened():
            sys.exit(f"Camera {CAMERA_SOURCE} could not be opened (macOS: allow camera access "
                     "for your terminal in System Settings > Privacy & Security > Camera).")
        print(f"Using local camera {CAMERA_SOURCE}.")

    async def control_loop():
        while not ctl.quit:
            try:
                ctl.tick(time.monotonic())
            except Exception as e:                       # never keep moving on a bug
                ctl.halt(time.monotonic(), f"control error: {e!r}")
            await asyncio.sleep(1.0 / _CONTROL_HZ)

    async def start_server():
        runner = web.AppRunner(make_app(ctl, latest))
        await runner.setup()
        if QUEST_LINK == "both":                         # USB http + Wi-Fi https, one app
            await web.TCPSite(runner, "127.0.0.1", SERVER_PORT).start()
            await web.TCPSite(runner, "0.0.0.0", WIFI_PORT, ssl_context=ssl_context()).start()
        else:
            host = "127.0.0.1" if QUEST_LINK == "usb" else "0.0.0.0"
            await web.TCPSite(runner, host, SERVER_PORT,
                              ssl_context=ssl_context() if QUEST_LINK == "wifi" else None).start()
        asyncio.ensure_future(control_loop())
        return runner
    runner = asyncio.run_coroutine_threadsafe(start_server(), loop).result(timeout=30)

    if QUEST_LINK in ("usb", "both"):
        url = f"http://localhost:{SERVER_PORT}"
        if shutil.which("adb"):
            r = subprocess.run(["adb", "reverse", f"tcp:{SERVER_PORT}", f"tcp:{SERVER_PORT}"],
                               capture_output=True, text=True)
            print("adb reverse: " + ("OK" if r.returncode == 0 else (r.stderr.strip() or "failed")
                                     + " (Quest plugged in, developer mode on, USB debugging allowed?)"))
        else:
            print(f"adb not found: {'winget install Google.PlatformTools' if sys.platform == 'win32' else 'brew install android-platform-tools'}, then run "
                  f"'adb reverse tcp:{SERVER_PORT} tcp:{SERVER_PORT}'")
        if QUEST_LINK == "both":
            url += f"  or Wi-Fi https://{lan_ip()}:{WIFI_PORT}"
    else:
        url = f"https://{lan_ip()}:{SERVER_PORT}"
    print(f"\nQuest browser: open {url}  (Mac test: http{'s' if QUEST_LINK == 'wifi' else ''}://localhost:{SERVER_PORT}, "
          "hold mouse + drag = clutch + head)")
    print(f"Mode {mode}{'' if ROBOT_CONNECT else ', NO ROBOT'}{', DRY RUN' if DRY_RUN else ''}. "
          f"Keys in the Mac preview: {ESTOP_KEY} = DAMPING, {RESET_KEY} = RESET, {INSET_TOGGLE_KEY} = inset, m = mode (y approves), q = quit. "
          f"Log: {_LOG_PATH}")

    win = "Go2 Quest head tilt"
    if PREVIEW == "mirror":
        murl = f"http{'s' if QUEST_LINK == 'wifi' else ''}://localhost:{SERVER_PORT}/?mirror=1"
        print(f"Mac preview (exact headset view, keys work there): {murl}  |  Ctrl+C here also stops + quits")
        webbrowser.open(murl)
    else:
        blank = np.full((360, 640, 3), 40, np.uint8)
        cv2.putText(blank, "waiting for video...  q = quit", (20, 180), cv2.FONT_HERSHEY_SIMPLEX, 0.8, _WHITE, 2)
        cv2.imshow(win, blank)
    seen_n = chase_n = 0
    chase_img = None
    try:
        while not ctl.quit:
            if cap is not None:
                ok, frame = cap.read()
                if ok:
                    latest["img"], latest["n"] = frame, latest["n"] + 1
            if PREVIEW == "mirror":
                time.sleep(0.01)
                continue
            if latest["img"] is not None and latest["n"] != seen_n:
                seen_n = latest["n"]
                if latest.get("chase_n", 0) != chase_n and latest.get("chase") is not None:
                    chase_n = latest["chase_n"]
                    chase_img = cv2.imdecode(np.frombuffer(latest["chase"], np.uint8), cv2.IMREAD_COLOR)
                cv2.imshow(win, draw_preview(latest["img"], ctl.view, chase_img))
            k = cv2.waitKey(10) & 0xFF
            if k != 255:
                loop.call_soon_threadsafe(ctl.key, chr(k))
    except KeyboardInterrupt:
        pass
    finally:
        ctl.quit = True
        try:
            def _final():
                ctl._cancel_task()
                ctl.stop_move("quit")
            loop.call_soon_threadsafe(_final)
            time.sleep(0.2)
            if conn is not None:
                asyncio.run_coroutine_threadsafe(ctl.sender.hold(0, NEUTRAL_TAIL_S, "neutral"), loop).result(5)
                asyncio.run_coroutine_threadsafe(conn.disconnect(), loop).result(5)
            asyncio.run_coroutine_threadsafe(runner.cleanup(), loop).result(5)
        except Exception:
            pass
        if PREVIEW == "opencv":
            cv2.destroyAllWindows()
        if cap is not None:
            cap.release()
        fh.close()
        print(f"Log saved: {_LOG_PATH}")


if __name__ == "__main__":
    main()
