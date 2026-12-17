"""
steer_tilt.py - head-tilt steering for the Unitree Go2: Meta Quest 3 head pose in, walking command out.

What it does
  Turns the headset's head angles into a Sport API Move command (x m/s forward, y m/s left,
  z rad/s left). Tilt your head: down = forward, up = backward, left / right = turn.
  CLUTCH "none" (default): steering is on whenever the headset sends a pose. "Neutral" (straight
    ahead) is the head pose when steering starts and is set again by a recentre (trigger pull).
    Tilting too far stops the dog until the head comes back inside the dead zone.
  CLUTCH "hold": steering only while the trigger / pinch is held; each press sets neutral, and
    after a too-far tilt you release and press again.
  This file only does the maths. It opens no network connection and sends nothing, so any
  app can import it: go2_metaquest3_gyro.py (this repo), a race, or your own script.

Steering-module contract (same in steer_sticks.py of the handheld repo)
  NAME, INPUT     text: what the module is and what it reads
  MASTER          names of the master values below; override any of them per instance:
                  TiltSteer(FWD_ZONES=[(6, 0.2), (12, 0.4)])
  update(inp, dt) inp = dict(pitch, yaw, roll, held, press_pose, press_roll, recentre), angles
                  in deg (pitch + = head up, yaw + = head left, roll + = left ear down). held =
                  trigger held (CLUTCH "hold") or pose present (CLUTCH "none"); recentre True =
                  set neutral to this pose now. Returns (target (x, y, z), events). events:
                  "clutch" (steering started, neutral set), "neutral" (recentred), "release"
                  (steering stopped), ("abort", limit_deg) (tilted too far).
  engaged         True while the module wants the dog to move (clutch held, outside the dead zone)
  ramp(dt)        moves the sent command toward the target at the acceleration limits; returns (x, y, z)
  stop()          command back to zero at once (call after StopMove or when a safety gate blocks)
  hud()           values for a display: smoothed angles, zones, command
  The app stays in charge of safety: modes, e-stop, dog state, dead-man, and when to send.

Inputs   : head pitch / yaw / roll in degrees + clutch state, from the app (WebXR pose).
Outputs  : (x, y, z) for Sport API Move (1008); nothing is sent from here.
Requires : Python 3 standard library only.

v1.1.0 (2026-12-17): CLUTCH "none" (default, user's choice: testers did not find the trigger)
  = no trigger needed; recentre input; abort clears back inside the dead zone. "hold" = v1.0.0.
Author: Emma L. D. Lieker, 2026-12-14 (1.1.0: 2026-12-17), Version 1.1.0
"""
import math

# =============================================================================
# MASTER VALUES - edit these; everything below is derived from them.
# (Moved unchanged from go2_metaquest3_gyro.py 1.2.7; the user's chosen zones.)
# =============================================================================
CLUTCH             = "none"     # "none" = head steers whenever the headset is on (trigger = recentre) | "hold" = only while trigger held
NEUTRAL_ON_CLUTCH  = True       # True = neutral = head pose at the clutch press; False = level + straight ahead
SPEED_STYLE        = "zones"    # "zones" = speed steps per tilt zone | "linear" = ramp (values further down)
FWD_ZONES          = [(6, 0.2), (12, 0.4), (18, 0.6), (24, 0.8)]   # head DOWN (deg) -> forward m/s
BACK_ZONES         = [(8, 0.15), (16, 0.25)]                       # head UP (deg) -> backward m/s
YAW_ZONES          = [(10, 0.25), (26, 0.8), (40, 1.2)]            # head LEFT/RIGHT (deg) -> turn rad/s (max 1.5)
ZONE_HYST_DEG      = 2          # tilt this far back past a zone edge before dropping a zone
PITCH_DEADZONE_DEG = 8          # (linear only) head down/up inside this = no forward/backward
PITCH_FULL_DEG     = 25         # (linear only) head down/up this much = full FORWARD_MPS / BACKWARD_MPS
YAW_DEADZONE_DEG   = 10         # (linear only) head left/right inside this = no turning
YAW_FULL_DEG       = 35         # (linear only) head left/right this much = full TURN_YAW_RATE
FORWARD_MPS        = 0.3        # (linear only) m/s at full head-down
BACKWARD_MPS       = 0.2        # (linear only) m/s at full head-up
TURN_YAW_RATE      = 0.8        # (linear only) rad/s at full head turn (max 1.5)
STRAFE_ENABLED     = False      # False = never walk sideways (y = 0). True = head roll walks sideways
ROLL_DEADZONE_DEG  = 10         # (STRAFE_ENABLED only) ear-to-shoulder tilt inside this = none
ROLL_FULL_DEG      = 30         # (STRAFE_ENABLED only) this much = full STRAFE_MPS
STRAFE_MPS         = 0.15       # (STRAFE_ENABLED only) sideways m/s at full roll
MAX_TILT_ABORT_DEG = 50         # beyond this on either axis -> stop until the clutch is pressed again
MAX_BACK_ABORT_DEG = 35         # head UP beyond this -> same abort (narrower backward band)
COMBINE_AXES       = True       # True = walk and turn together; False = only the larger axis
SMOOTH_TAU_S       = 0.15       # head-angle smoothing time constant (jitter filter)
ACCEL_LIMIT        = 0.5        # m/s^2, ramp for speeding up AND slowing down while clutched
YAW_ACCEL_LIMIT    = 2.0        # rad/s^2
# =============================================================================

NAME = "head tilt"
INPUT = "head pitch/yaw/roll (deg) + clutch (trigger or pinch held)"
MASTER = ("CLUTCH", "NEUTRAL_ON_CLUTCH", "SPEED_STYLE", "FWD_ZONES", "BACK_ZONES", "YAW_ZONES", "ZONE_HYST_DEG",
          "PITCH_DEADZONE_DEG", "PITCH_FULL_DEG", "YAW_DEADZONE_DEG", "YAW_FULL_DEG",
          "FORWARD_MPS", "BACKWARD_MPS", "TURN_YAW_RATE", "STRAFE_ENABLED", "ROLL_DEADZONE_DEG",
          "ROLL_FULL_DEG", "STRAFE_MPS", "MAX_TILT_ABORT_DEG", "MAX_BACK_ABORT_DEG", "COMBINE_AXES",
          "SMOOTH_TAU_S", "ACCEL_LIMIT", "YAW_ACCEL_LIMIT")
_NO_ZONES = {"f": 0, "b": 0, "y": 0}


def wrap180(a):
    return (a + 180.0) % 360.0 - 180.0


def ramp(angle, dead, full):
    """Signed angle (deg) -> -1..1: 0 inside the dead zone, linear to +-1 at the full angle."""
    a = abs(angle)
    if a <= dead:
        return 0.0
    return math.copysign(min(1.0, (a - dead) / (full - dead)), angle)


def step_toward(cur, target, max_step):
    return cur + max(-max_step, min(max_step, target - cur))


class TiltSteer:
    """Head tilt -> Move command. One instance per headset. See the module docstring."""

    def __init__(self, **overrides):
        bad = set(overrides) - set(MASTER)
        if bad:
            raise ValueError(f"unknown steer_tilt value(s): {', '.join(sorted(bad))}")
        g = globals()
        self.c = {k: overrides.get(k, g[k]) for k in MASTER}
        if self.c["CLUTCH"] not in ("none", "hold"):
            raise ValueError('CLUTCH must be "none" or "hold"')
        self.clutch = False              # clutch as used (False after an abort until re-pressed)
        self.abort_latched = False
        self.neutral = (0.0, 0.0)
        self.neutral_roll = 0.0
        self.sm = None                   # smoothed (pitch_rel, yaw_rel)
        self.zones = dict(_NO_ZONES)     # current speed zones (hysteresis memory)
        self.target = (0.0, 0.0, 0.0)
        self.x = self.y = self.z = 0.0   # ramped command

    # -- pure maps (use this instance's values) --
    def zone_index(self, a, zones, prev=0):
        """|angle| -> zone number (0 = dead zone, 1..n). Dropping a zone needs ZONE_HYST_DEG extra."""
        n = sum(1 for start, _ in zones if a >= start)
        if n < prev and a >= zones[prev - 1][0] - self.c["ZONE_HYST_DEG"]:
            n = prev
        return n

    def zones_to_cmd(self, pitch_rel, yaw_rel, prev):
        """Zone style. prev = {"f","b","y"} last zones (hysteresis). Returns (x, z, new zones)."""
        c = self.c
        fz, bz, yz = c["FWD_ZONES"], c["BACK_ZONES"], c["YAW_ZONES"]
        zf = self.zone_index(-pitch_rel, fz, prev["f"]) if pitch_rel < 0 else 0
        zb = self.zone_index(pitch_rel, bz, prev["b"]) if pitch_rel > 0 else 0
        zy = self.zone_index(abs(yaw_rel), yz, prev["y"])
        x = fz[zf - 1][1] if zf else (-bz[zb - 1][1] if zb else 0.0)
        z = math.copysign(yz[zy - 1][1], yaw_rel) if zy else 0.0
        if not c["COMBINE_AXES"] and x and z:
            fp = (zf / len(fz)) if zf else (zb / len(bz))
            if fp >= zy / len(yz):
                z = 0.0
            else:
                x = 0.0
        return x, z, {"f": zf, "b": zb, "y": zy}

    def head_to_cmd(self, pitch_rel, yaw_rel):
        """Linear style. Relative head angles (deg; pitch + = up, yaw + = left) -> (x m/s, z rad/s)."""
        c = self.c
        p = ramp(pitch_rel, c["PITCH_DEADZONE_DEG"], c["PITCH_FULL_DEG"])
        y = ramp(yaw_rel, c["YAW_DEADZONE_DEG"], c["YAW_FULL_DEG"])
        if not c["COMBINE_AXES"]:
            if abs(p) >= abs(y):
                y = 0.0
            else:
                p = 0.0
        x = -p * (c["FORWARD_MPS"] if p < 0 else c["BACKWARD_MPS"])   # head down (p < 0) -> forward
        return x, y * c["TURN_YAW_RATE"]                              # head left (+) -> turn left

    def strafe_cmd(self, roll_rel):
        """Head roll (deg, + = left ear down) -> sideways m/s (+ = left). 0 unless STRAFE_ENABLED."""
        c = self.c
        if not c["STRAFE_ENABLED"]:
            return 0.0
        return ramp(roll_rel, c["ROLL_DEADZONE_DEG"], c["ROLL_FULL_DEG"]) * c["STRAFE_MPS"]

    def in_dead_zone(self, pitch_rel, yaw_rel):
        """True when the head is back where no zone (or linear ramp) moves the dog."""
        c = self.c
        if c["SPEED_STYLE"] == "zones":
            return (-c["FWD_ZONES"][0][0] < pitch_rel < c["BACK_ZONES"][0][0]
                    and abs(yaw_rel) < c["YAW_ZONES"][0][0])
        return abs(pitch_rel) < c["PITCH_DEADZONE_DEG"] and abs(yaw_rel) < c["YAW_DEADZONE_DEG"]

    # -- contract --
    def update(self, inp, dt):
        c, events = self.c, []
        pitch, yaw = inp.get("pitch", 0.0), inp.get("yaw", 0.0)
        roll, held = inp.get("roll", 0.0), bool(inp.get("held"))
        free = c["CLUTCH"] == "none"
        if free and held and inp.get("recentre"):                         # trigger: new straight ahead
            self.neutral, self.neutral_roll = (pitch, yaw), roll
            self.sm, self.zones, self.abort_latched = (0.0, 0.0), dict(_NO_ZONES), False
            self.x = self.y = self.z = 0.0
            if self.clutch:
                events.append("neutral")
        if free and self.abort_latched and held and self.in_dead_zone(
                wrap180(pitch - self.neutral[0]), wrap180(yaw - self.neutral[1])):
            self.abort_latched = False                                    # head back near centre
            self.neutral_roll = roll
            self.clutch, self.sm, self.zones = True, (0.0, 0.0), dict(_NO_ZONES)
            events.append("clutch")
        elif held and not self.clutch and not self.abort_latched:          # clutch down: new neutral
            self.clutch = True
            if c["NEUTRAL_ON_CLUTCH"]:
                self.neutral = (pitch, yaw) if free else (inp.get("press_pose") or (pitch, yaw))
                pr = None if free else inp.get("press_roll")
                self.neutral_roll = roll if pr is None else pr
            else:
                self.neutral, self.neutral_roll = (0.0, 0.0), 0.0
            self.sm, self.zones = (0.0, 0.0), dict(_NO_ZONES)
            self.x = self.y = self.z = 0.0
            events.append("clutch")
        elif not held:
            if self.clutch:
                events.append("release")
            self.clutch, self.abort_latched = False, False

        rel_p = wrap180(pitch - self.neutral[0]) if self.clutch else 0.0
        rel_y = wrap180(yaw - self.neutral[1]) if self.clutch else 0.0
        if self.clutch and (max(abs(rel_p), abs(rel_y)) > c["MAX_TILT_ABORT_DEG"]
                            or rel_p > c["MAX_BACK_ABORT_DEG"]):
            self.clutch, self.abort_latched = False, True
            lim = c["MAX_BACK_ABORT_DEG"] if rel_p > c["MAX_BACK_ABORT_DEG"] else c["MAX_TILT_ABORT_DEG"]
            events.append(("abort", lim))
            self.stop()
        if self.clutch:
            a = 1.0 - math.exp(-dt / c["SMOOTH_TAU_S"]) if c["SMOOTH_TAU_S"] > 0 else 1.0
            sp, sy = self.sm or (rel_p, rel_y)
            self.sm = (sp + a * (rel_p - sp), sy + a * (rel_y - sy))
            if c["SPEED_STYLE"] == "zones":
                tx, tz, self.zones = self.zones_to_cmd(*self.sm, self.zones)
            else:
                tx, tz = self.head_to_cmd(*self.sm)
            ty = self.strafe_cmd(wrap180(roll - self.neutral_roll))
        else:
            tx = ty = tz = 0.0
            self.zones = dict(_NO_ZONES)
        self.target = (tx, ty, tz)
        return self.target, events

    @property
    def engaged(self):
        return self.clutch and any(v != 0.0 for v in self.target)

    def ramp(self, dt):
        tx, ty, tz = self.target
        a, ya = self.c["ACCEL_LIMIT"] * dt, self.c["YAW_ACCEL_LIMIT"] * dt
        self.x, self.y, self.z = step_toward(self.x, tx, a), step_toward(self.y, ty, a), step_toward(self.z, tz, ya)
        return self.x, self.y, self.z

    def stop(self):
        self.x = self.y = self.z = 0.0

    def hud(self):
        sp, sy = self.sm if self.clutch and self.sm else (0.0, 0.0)
        return {"pitch": sp, "yaw": sy, "zones": dict(self.zones), "clutch": self.clutch,
                "abort": self.abort_latched, "x": self.x, "y": self.y, "z": self.z}
