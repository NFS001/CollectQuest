"""
CollectQuest – 3D First-Person Edition
======================================
Collect all required shapes before time runs out!
You have 5 hearts. Traps and enemies hurt you.

CONTROLS:
  W / A / S / D       : move forward / strafe left / back / strafe right
  Mouse               : look around (first-person)
  SPACE               : jump
  LEFT CLICK or F     : shoot (once gun is unlocked)
  Arrow LEFT / RIGHT  : turn / orbit camera
  C                   : cycle camera (first-person, angled 3rd-person, top-down)
  M or TAB            : toggle mouse look lock
  V                   : toggle sound effects (mute / unmute)
  R                   : restart
"""

from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import random
import math
import time
import os
import tempfile
import wave
import struct
import ctypes

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False

# ─────────────────────────────────────────────────────────────
#  WINDOW SIZE
# ─────────────────────────────────────────────────────────────
WINDOW_W      = 1000
WINDOW_H      = 800
is_fullscreen = False

# ─────────────────────────────────────────────────────────────
#  GAME NUMBERS
# ─────────────────────────────────────────────────────────────
TILE_SIZE         = 90       # size of each floor tile
BLOCK_DEPTH       = 28.0     # thickness of base 3D floor blocks
STEP_HEIGHT       = 18.0     # height of raised step blocks
PILLAR_HEIGHT     = 115.0    # height of 3D obstacle pillars
PILLAR_PROB       = 0.09     # chance a non-item/non-powerup tile is a 3D pillar
STEP_PROB         = 0.18     # chance a safe tile is raised

BASE_RENDER_RAD   = 8        # how many tiles around player are shown
BLIND_RENDER_RAD  = 3        # render radius when blind trap is active
GAME_DURATION     = 105      # seconds to finish the game (tight!)
MAX_BONUS_TIME    = 15.0     # max total bonus seconds per run
PLAYER_WALK_SPEED = 200.0    # calm, controllable 3D walk speed (units/s)
PLAYER_RADIUS     = 20.0     # collision radius against pillars/ledges
EYE_HEIGHT        = 62.0     # first-person camera height above tile surface
GRAVITY           = 980.0    # downward acceleration (units/s^2)
JUMP_SPEED        = 360.0    # initial upward velocity on jump
MAX_HEALTH        = 5        # starting hearts

DASH_COOLDOWN     = 2.6      # seconds between dashes
DASH_DURATION     = 0.22     # seconds dash lasts
DASH_SPEED_MULT   = 2.4      # speed multiplier while dashing
TRAP_FUSE_TIME    = 0.55     # tight reaction window before trap snaps!
COMBO_WINDOW      = 9.0      # seconds to chain item pickups for combo bonus

ITEM_PROB         = 0.025    # 2.5% chance a new tile has a collectible (scarce!)
POWERUP_PROB      = 0.018    # 1.8% chance a new tile has a power-up (rare!)

# Trap chance increases with level
TRAP_PROB_BY_LEVEL = {1: 0.11, 2: 0.18, 3: 0.28}

# Level visual themes: (name, sky_rgb, safe_rgb, unseen_rgb, pillar_rgb, sun_dir)
LEVEL_THEMES = {
    1: ("EMERALD DAY",   (0.13, 0.23, 0.40), (0.24, 0.56, 0.26), (0.15, 0.18, 0.26), (0.34, 0.36, 0.42), (0.45, 0.35, 1.0)),
    2: ("AMBER SUNSET",  (0.28, 0.13, 0.18), (0.58, 0.36, 0.20), (0.20, 0.13, 0.18), (0.42, 0.24, 0.22), (0.65, 0.25, 0.70)),
    3: ("NEON MIDNIGHT", (0.05, 0.04, 0.12), (0.14, 0.24, 0.42), (0.08, 0.08, 0.16), (0.22, 0.16, 0.36), (0.25, 0.50, 1.0)),
}

# ─────────────────────────────────────────────────────────────
#  SHAPE GOALS  –  how many of each shape to collect
# ─────────────────────────────────────────────────────────────
SHAPE_QUOTA = {
    "sphere":  3,
    "cube":    2,
    "cone":    2,
    "torus":   2,
    "diamond": 3,
    "star":    3,
}
SHAPES = list(SHAPE_QUOTA.keys())

SHAPE_COLOR = {
    "sphere":  (0.90, 0.20, 0.95),
    "cube":    (0.20, 0.85, 1.00),
    "cone":    (1.00, 0.50, 0.00),
    "torus":   (0.10, 1.00, 0.55),
    "diamond": (1.00, 0.92, 0.10),
    "star":    (1.00, 0.35, 0.55),
}

# ─────────────────────────────────────────────────────────────
#  TRAP TYPES
# ─────────────────────────────────────────────────────────────
TRAP_TYPES  = ["damage", "slow", "blind", "score"]
TRAP_COLORS = {
    "damage": (0.85, 0.05, 0.05),
    "slow":   (0.95, 0.80, 0.05),
    "blind":  (0.55, 0.05, 0.85),
    "score":  (0.05, 0.45, 0.90),
}
TRAP_LABELS = {
    "damage": "DMG  -1 heart",
    "slow":   "SLOW  35% speed 5s",
    "blind":  "BLIND fog 4s",
    "score":  "SCORE -2 items",
}

# ─────────────────────────────────────────────────────────────
#  POWER-UP TYPES
# ─────────────────────────────────────────────────────────────
POWERUP_TYPES  = ["shield", "reveal", "speed", "magnet"]
POWERUP_COLORS = {
    "shield": (0.10, 0.60, 1.00),
    "reveal": (1.00, 0.90, 0.10),
    "speed":  (0.10, 1.00, 0.85),
    "magnet": (1.00, 0.35, 0.85),
}
POWERUP_LABELS = {
    "shield": "SHIELD  trap immune 5s",
    "reveal": "REVEAL  area revealed",
    "speed":  "SPEED   fast sprint 6s",
    "magnet": "MAGNET  auto-pull 7s",
}

# ─────────────────────────────────────────────────────────────
#  CAMERA
# ─────────────────────────────────────────────────────────────
CAMERA_MODES      = ["angled", "first_person", "top_down"]
camera_mode_idx   = 0       # start in 3rd-person over-the-shoulder camera
camera_angle      = 45.0    # fallback orbit angle
fovY              = 65.0
CAMERA_DIST       = 145.0   # PUBG-style 3rd-person over-the-shoulder distance
CAMERA_HEIGHT     = 82.0    # eye-level over-the-shoulder height
SHOULDER_OFFSET   = 26.0    # right-shoulder horizontal offset so crosshair is clear
MOUSE_SENSITIVITY = 0.18    # degrees per pixel of mouse movement

# ─────────────────────────────────────────────────────────────
#  ENEMY NUMBERS
# ─────────────────────────────────────────────────────────────
ENEMY_SPAWN_PROGRESS = 0.40   # enemies appear after 40% progress
ENEMY_BASE_SPEED     = 90.0   # world units / sec
ENEMY_FAST_SPEED     = 155.0  # world units / sec
ENEMY_SHOOT_RANGE    = 460.0
ENEMY_SHOOT_CD       = 2.5    # enemy shoots every 2.5 seconds
BULLET_HIT_RADIUS    = 40.0
PLAYER_SHOOT_CD      = 0.16   # CS:GO-style AK-47 rapid fire rate

# Gun position numbers
GUN_BASE_DIST = 18.0
GUN_LENGTH    = 42.0
GUN_HEIGHT    = 52.0
GUN_TIP_DIST  = GUN_BASE_DIST + GUN_LENGTH

# ─────────────────────────────────────────────────────────────
#  GAME STATE VARIABLES
# ─────────────────────────────────────────────────────────────
player_grid         = [0, 0]          # current tile (col, row)
player_world        = [0.0, 0.0]      # smooth world X, Y position
player_z            = 0.0             # vertical height above z=0
player_vz           = 0.0             # vertical velocity
player_grounded     = True
player_yaw          = 0.0             # horizontal look angle (0 = +Y)
player_pitch        = -6.0            # vertical look angle (-82..82)
player_facing       = 0.0             # body rotation in degrees (3rd-person)
player_moving       = False
bob_phase           = 0.0

player_health   = MAX_HEALTH
shape_collected = {s: 0 for s in SHAPES}
tiles_collected = 0                   # total tiles collected (never goes down)

game_state    = "menu"                # "menu", "playing", "win", "lose_hp", "lose_time"
start_time    = time.time()
time_left     = float(GAME_DURATION)
bonus_time    = 0.0
current_level = 1

status_effects = []   # list of {"type": ..., "until": ...}
tile_map  = {}        # stores all generated tiles
anim_time = 0.0       # increases each frame, used for animations

particles   = []      # 3D particle bursts
armed_traps = []      # telegraphed traps about to detonate
drops       = []      # enemy drops (heal, time, shape)

combo_count = 0
combo_until = 0.0
dash_until  = 0.0
last_dash   = -10.0

flash_color = (0.0, 0.0, 0.0, 0.0)   # screen flash color (r, g, b, a)
flash_until = 0.0

event_msg       = ""      # short message shown in middle of screen
event_msg_until = 0.0

enemies   = []   # list of enemy dicts
bullets   = []   # enemy bullets
p_bullets = []   # player bullets

gun_acquired       = False
gun_relative_angle = 0.0   # extra rotation from Q/E (3rd-person)
last_player_shot   = 0.0
hitmarker_until    = 0.0
last_cam_eye       = [0.0, -255.0, 155.0]
last_cam_dir       = [0.0, 1.0, -0.2]

# Input & timing state
keys_down         = set()
special_keys_down = set()
mouse_down        = False
mouse_locked      = True
warping_pointer   = False
last_frame_time   = None

# Shared OpenGL resources (created once in init_gl)
quadric         = None
LIST_UNIT_BOX   = 0
LIST_TORUS      = 0
LIST_DIAMOND    = 0
LIST_STAR       = 0
LIST_SHADOW     = 0

# Sound system state
sound_enabled    = True
SOUNDS           = {}   # name -> filepath
last_tick_second = -1
last_sound_prio  = 0
last_sound_until = 0.0

SOUND_PRIORITY = {
    "reveal":      1,
    "tick":        2,
    "jump":        3,
    "dash":        3,
    "shoot":       4,
    "enemy_hit":   4,
    "trap_arm":    5,
    "dodge":       5,
    "collect":     6,
    "powerup":     6,
    "enemy_kill":  6,
    "enemy_roar":  7,
    "trap":        7,
    "hurt":        7,
    "enemy_spawn": 7,
    "level_up":    8,
    "win":         9,
    "lose":        9,
}

DUFF_LOOP_DURATION = 2.0
duff_opened        = False
duff_next_play     = 0.0


def _mci(cmd):
    try:
        ctypes.windll.winmm.mciSendStringW(cmd, None, 0, None)
    except Exception:
        pass


def _write_duff_loop_wav(filepath, sample_rate=22050):
    """Synthesize a pure Halal Duff (frame drum) percussion rhythm loop (no melodic instruments)."""
    total_samples = int(sample_rate * DUFF_LOOP_DURATION)
    buf = [0.0] * total_samples
    # 8-beat Duff pattern: (time_sec, is_dum_bass, amplitude)
    # "Dum" = deep open center skin hit; "Tak" = crisp rim slap
    pattern = [
        (0.00, True,  0.52),
        (0.25, False, 0.28),
        (0.50, False, 0.34),
        (0.75, True,  0.40),
        (1.00, True,  0.52),
        (1.25, False, 0.30),
        (1.50, False, 0.36),
        (1.75, False, 0.26),
    ]
    for t_start, is_dum, amp in pattern:
        start_idx = int(t_start * sample_rate)
        dur = 0.22 if is_dum else 0.10
        n_hit = int(dur * sample_rate)
        for k in range(n_hit):
            idx = start_idx + k
            if idx >= total_samples:
                break
            dt = k / sample_rate
            if is_dum:
                # Deep resonant membrane decay (115Hz -> 62Hz)
                freq = 62.0 + 53.0 * math.exp(-dt * 28.0)
                env = math.exp(-dt * 14.0) * min(1.0, dt * 250.0)
                val = math.sin(2.0 * math.pi * freq * dt)
            else:
                # Crisp rim tap ("tak") with soft skin transient
                freq = 210.0 + 90.0 * math.exp(-dt * 45.0)
                env = math.exp(-dt * 32.0) * min(1.0, dt * 400.0)
                val = 0.7 * math.sin(2.0 * math.pi * freq * dt) + 0.3 * math.sin(2.0 * math.pi * 430.0 * dt)
            buf[idx] += val * amp * env

    with wave.open(filepath, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for v in buf:
            sample = int(max(-1.0, min(1.0, v)) * 32767)
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def update_duff_music():
    """Keep the Halal Duff percussion loop playing smoothly on an independent MCI channel."""
    global duff_next_play
    if not duff_opened:
        return
    now = time.time()
    if (not sound_enabled) or game_state != "playing":
        if duff_next_play > 0.0:
            _mci("stop duff_bgm")
            duff_next_play = 0.0
        return
    if now >= duff_next_play:
        _mci("play duff_bgm from 0")
        duff_next_play = now + DUFF_LOOP_DURATION - 0.04


# ─────────────────────────────────────────────────────────────
#  SYNTHESIZED SOUND EFFECTS (non-blocking WAV files)
# ─────────────────────────────────────────────────────────────
def _write_wav(filepath, segments, sample_rate=22050):
    """Write a 16-bit mono WAV file from (f_start, f_end, dur_s, vol, wave_type) segments."""
    with wave.open(filepath, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for f0, f1, dur, vol, wtype in segments:
            n = max(1, int(sample_rate * dur))
            phase = 0.0
            for i in range(n):
                t = i / n
                freq = f0 + (f1 - f0) * t
                phase += 2.0 * math.pi * freq / sample_rate
                env = min(1.0, i / (sample_rate * 0.005 + 1)) * (1.0 - t)
                if wtype == "square":
                    val = 1.0 if math.sin(phase) >= 0 else -1.0
                elif wtype == "noise":
                    val = random.uniform(-1.0, 1.0)
                else:
                    val = math.sin(phase)
                sample = int(max(-1.0, min(1.0, val * vol * env)) * 32767)
                frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def init_sounds():
    """Pre-synthesize all game sound effects & Duff percussion loop once at startup."""
    global duff_opened
    if not HAS_WINSOUND:
        return
    sfx_dir = os.path.join(tempfile.gettempdir(), "collectquest_sfx")
    os.makedirs(sfx_dir, exist_ok=True)
    specs = {
        "reveal":      [(340, 460, 0.045, 0.35, "sine")],
        "jump":        [(240, 520, 0.10,  0.50, "sine")],
        "dash":        [(600, 180, 0.12,  0.52, "noise")],
        "shoot":       [(260, 70, 0.055, 0.65, "noise"),
                        (160, 55, 0.045, 0.55, "square")],
        "collect":     [(523, 523, 0.07,  0.62, "sine"),
                        (659, 659, 0.07,  0.62, "sine"),
                        (784, 784, 0.12,  0.68, "sine")],
        "powerup":     [(440, 880, 0.09,  0.62, "sine"),
                        (660, 1240, 0.14, 0.68, "sine")],
        "trap_arm":    [(780, 980, 0.09,  0.68, "square"),
                        (780, 980, 0.09,  0.68, "square")],
        "dodge":       [(587, 880, 0.10,  0.58, "sine")],
        "trap":        [(260, 100, 0.22,  0.75, "square")],
        "hurt":        [(160, 60,  0.24,  0.80, "square")],
        "enemy_spawn": [(330, 330, 0.10,  0.68, "square"),
                        (220, 220, 0.18,  0.70, "square")],
        "enemy_roar":  [(115, 58,  0.22,  0.78, "square"),
                        (95,  48,  0.22,  0.80, "square")],
        "enemy_hit":   [(520, 180, 0.08,  0.62, "noise")],
        "enemy_kill":  [(420, 140, 0.09,  0.65, "square"),
                        (680, 980, 0.12,  0.62, "sine")],
        "tick":        [(1100, 950, 0.05, 0.50, "sine")],
        "level_up":    [(440, 440, 0.08,  0.62, "sine"),
                        (554, 554, 0.08,  0.62, "sine"),
                        (659, 880, 0.16,  0.68, "sine")],
        "win":         [(523, 523, 0.09,  0.68, "sine"),
                        (659, 659, 0.09,  0.68, "sine"),
                        (784, 784, 0.09,  0.68, "sine"),
                        (1046, 1046, 0.26, 0.72, "sine")],
        "lose":        [(392, 370, 0.14,  0.68, "square"),
                        (311, 293, 0.14,  0.68, "square"),
                        (247, 175, 0.26,  0.72, "square")],
    }
    for name, segs in specs.items():
        path = os.path.join(sfx_dir, name + ".wav")
        _write_wav(path, segs)
        SOUNDS[name] = path

    duff_path = os.path.join(sfx_dir, "duff_loop.wav")
    _write_duff_loop_wav(duff_path)
    _mci("close duff_bgm")
    _mci(f'open "{duff_path}" type waveaudio alias duff_bgm')
    duff_opened = True


def play_sound(name):
    """Play a pre-synthesized WAV sound asynchronously without cutting off higher-priority sounds."""
    global last_sound_prio, last_sound_until
    if not sound_enabled or not HAS_WINSOUND:
        return
    path = SOUNDS.get(name)
    if not path:
        return
    now = time.time()
    prio = SOUND_PRIORITY.get(name, 1)
    if now < last_sound_until and prio < last_sound_prio:
        return
    last_sound_prio = prio
    last_sound_until = now + (0.28 if prio >= 6 else 0.12)
    try:
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
    except RuntimeError:
        pass


# ─────────────────────────────────────────────────────────────
#  STATUS EFFECTS
# ─────────────────────────────────────────────────────────────
def has_effect(etype):
    now = time.time()
    for e in status_effects:
        if e["type"] == etype and e["until"] > now:
            return True
    return False


def add_effect(etype, duration):
    global status_effects
    now = time.time()
    # Remove old copy of this effect first
    status_effects = [e for e in status_effects if e["type"] != etype]
    status_effects.append({"type": etype, "until": now + duration, "duration": float(duration)})


def tick_effects():
    global status_effects
    now = time.time()
    status_effects = [e for e in status_effects if e["until"] > now]


def consume_shield():
    """Consume the active shield on 1 hit/trap so it shatters instead of giving endless immunity."""
    global status_effects
    if not has_effect("shield"):
        return False
    status_effects = [e for e in status_effects if e["type"] != "shield"]
    spawn_particles(player_world[0], player_world[1], player_z + 36.0, (0.25, 0.85, 1.0), count=16, speed=200.0)
    play_sound("dodge")
    return True


# ─────────────────────────────────────────────────────────────
#  LEVEL & PROGRESS
# ─────────────────────────────────────────────────────────────
def total_target():
    return sum(SHAPE_QUOTA.values())


def total_collected():
    return sum(min(shape_collected[s], SHAPE_QUOTA[s]) for s in SHAPES)


def progress_fraction():
    total = total_target()
    if total == 0:
        return 0.0
    return min(1.0, total_collected() / total)


def update_level():
    global current_level
    prev_level = current_level
    p = progress_fraction()
    if p >= 0.70:
        current_level = 3
    elif p >= 0.40:
        current_level = 2
    else:
        current_level = 1
    if current_level > prev_level:
        play_sound("level_up")


def trap_prob():
    return TRAP_PROB_BY_LEVEL[current_level]


# ─────────────────────────────────────────────────────────────
#  TILE HELPERS
# ─────────────────────────────────────────────────────────────
def choose_item_shape():
    # 55% chance to pick a needed shape, 45% any shape so specific shapes require hunting
    needed = [s for s in SHAPES if shape_collected[s] < SHAPE_QUOTA[s]]
    if needed and random.random() < 0.55:
        return random.choice(needed)
    return random.choice(SHAPES)


def spawn_particles(wx, wy, wz, color, count=14, speed=190.0):
    """Spawn 3D cube particles with gravity."""
    r, g, b = color
    for _ in range(count):
        ang = random.uniform(0, 2.0 * math.pi)
        spd = random.uniform(0.35, 1.0) * speed
        particles.append({
            "x": wx, "y": wy, "z": wz,
            "vx": math.cos(ang) * spd,
            "vy": math.sin(ang) * spd,
            "vz": random.uniform(80.0, 260.0),
            "r": r, "g": g, "b": b,
            "life": random.uniform(0.45, 0.85),
            "size": random.uniform(4.5, 9.0),
        })


def update_particles(dt):
    for p in particles[:]:
        p["life"] -= dt
        if p["life"] <= 0:
            particles.remove(p)
            continue
        p["vz"] -= 620.0 * dt
        p["x"]  += p["vx"] * dt
        p["y"]  += p["vy"] * dt
        p["z"]  += p["vz"] * dt
        if p["z"] < 0.0:
            p["z"] = 0.0
            p["vz"] *= -0.35


def tile_dist(c1, r1, c2, r2):
    return math.sqrt((c1 - c2) ** 2 + (r1 - r2) ** 2)


def get_tile(col, row):
    """
    Return the tile at (col, row). If it does not exist yet, create it.
    Tiles are created randomly as: item, powerup, trap, pillar, or safe.
    """
    key = (col, row)
    if key not in tile_map:
        # Starting area (3x3 around origin) is always flat and safe
        if abs(col) <= 1 and abs(row) <= 1 and (col == 0 and row == 0):
            tile_map[key] = {
                "revealed": True, "visible": True, "type": "safe",
                "trap_type": None, "shape": None, "powerup": None,
                "height": 0.0, "pillar": False,
            }
            return tile_map[key]

        near_spawn = abs(col) <= 2 and abs(row) <= 2
        r = random.random()

        if r < ITEM_PROB:
            tile_map[key] = {
                "revealed": False, "visible": False, "type": "item",
                "trap_type": None, "shape": choose_item_shape(), "powerup": None,
                "height": STEP_HEIGHT if random.random() < 0.25 else 0.0,
                "pillar": False,
            }
        elif r < ITEM_PROB + POWERUP_PROB:
            tile_map[key] = {
                "revealed": False, "visible": False, "type": "powerup",
                "trap_type": None, "shape": None, "powerup": random.choice(POWERUP_TYPES),
                "height": 0.0, "pillar": False,
            }
        elif (not near_spawn) and r < ITEM_PROB + POWERUP_PROB + trap_prob():
            tile_map[key] = {
                "revealed": False, "visible": False, "type": "trap",
                "trap_type": random.choice(TRAP_TYPES), "shape": None, "powerup": None,
                "height": 0.0, "pillar": False,
            }
        elif (not near_spawn) and random.random() < PILLAR_PROB:
            tile_map[key] = {
                "revealed": True, "visible": True, "type": "pillar",
                "trap_type": None, "shape": None, "powerup": None,
                "height": PILLAR_HEIGHT, "pillar": True,
            }
        else:
            tile_map[key] = {
                "revealed": False, "visible": False, "type": "safe",
                "trap_type": None, "shape": None, "powerup": None,
                "height": STEP_HEIGHT if random.random() < STEP_PROB else 0.0,
                "pillar": False,
            }

    # Ensure required keys always exist
    tile = tile_map[key]
    if "visible" not in tile:
        tile["visible"] = tile["revealed"]
    if "height" not in tile:
        tile["height"] = 0.0
    if "pillar" not in tile:
        tile["pillar"] = False

    return tile


def set_event(msg, duration=2.5):
    global event_msg, event_msg_until
    event_msg       = msg
    event_msg_until = time.time() + duration


def apply_trap(trap_type):
    global player_health, game_state, flash_color, flash_until, hitmarker_until

    if consume_shield():
        set_event("SHIELD SHATTERED! Blocked 1 trap!", 1.8)
        return

    if trap_type == "damage":
        player_health -= 1
        flash_color = (0.8, 0.0, 0.0, 0.5)
        flash_until = time.time() + 0.4
        set_event("! DAMAGE  -1 heart")
        if player_health <= 0:
            game_state = "lose_hp"
            play_sound("lose")
        else:
            play_sound("hurt")

    elif trap_type == "slow":
        add_effect("slow", 5.0)
        flash_color = (0.8, 0.75, 0.0, 0.35)
        flash_until = time.time() + 0.4
        set_event("~ SLOW  speed reduced for 5s")
        play_sound("trap")

    elif trap_type == "blind":
        add_effect("blind", 4.0)
        flash_color = (0.3, 0.0, 0.6, 0.55)
        flash_until = time.time() + 0.5
        set_event("* BLIND  fog of war 4s")
        play_sound("trap")

    elif trap_type == "score":
        deducted = 0
        candidates = [s for s in SHAPES if shape_collected[s] > 0]
        random.shuffle(candidates)
        for s in candidates:
            if deducted >= 2:
                break
            shape_collected[s] = max(0, shape_collected[s] - 1)
            deducted += 1
        flash_color = (0.0, 0.25, 0.75, 0.40)
        flash_until = time.time() + 0.4
        set_event(f"$ SCORE  -{deducted} item(s) lost")
        play_sound("trap")


def apply_powerup(ptype, col, row):
    global flash_color, flash_until
    flash_until = time.time() + 0.4
    play_sound("powerup")
    spawn_particles(col * TILE_SIZE, row * TILE_SIZE, 20.0, POWERUP_COLORS[ptype], count=16)

    if ptype == "shield":
        add_effect("shield", 3.5)
        flash_color = (0.0, 0.5, 1.0, 0.35)
        set_event("SHIELD! Absorbs 1 hit or trap (3.5s)", 1.6)

    elif ptype == "reveal":
        for dc in range(-3, 4):
            for dr in range(-3, 4):
                if math.sqrt(dc * dc + dr * dr) <= 3.2:
                    get_tile(col + dc, row + dr)["visible"] = True
        flash_color = (1.0, 0.9, 0.0, 0.35)
        set_event("RADAR REVEAL! Nearby tiles uncovered!", 1.6)

    elif ptype == "speed":
        add_effect("speed", 4.0)
        flash_color = (0.1, 1.0, 0.85, 0.30)
        set_event("SPEED BOOST! 75% faster (4s)!", 1.6)

    elif ptype == "magnet":
        add_effect("magnet", 4.0)
        flash_color = (1.0, 0.35, 0.85, 0.30)
        set_event("MAGNET ACTIVE! Pulling nearby shapes (4s)!", 1.6)


def collect_item_tile(col, row, tile):
    """Collect an item tile, update combo streak & bonus time, and check win."""
    global game_state, tiles_collected, combo_count, combo_until, bonus_time
    shape = tile["shape"]
    shape_collected[shape] += 1
    tiles_collected += 1
    tile["type"] = "collected"
    tile["revealed"] = True
    tile["visible"] = True
    spawn_particles(col * TILE_SIZE, row * TILE_SIZE, tile["height"] + 32.0, SHAPE_COLOR[shape], count=18)

    now = time.time()
    if now <= combo_until:
        combo_count += 1
    else:
        combo_count = 1
    combo_until = now + COMBO_WINDOW

    if combo_count >= 2:
        add_t = min(2.0, max(0.0, MAX_BONUS_TIME - bonus_time))
        bonus_time += add_t
        if add_t > 0:
            set_event(f"COMBO x{combo_count}!  +{int(add_t)}s BONUS TIME", 1.8)
        else:
            set_event(f"COMBO x{combo_count}!", 1.5)
    else:
        set_event(f"Collected {shape.upper()}! ({min(shape_collected[shape], SHAPE_QUOTA[shape])}/{SHAPE_QUOTA[shape]})", 1.5)

    if all(shape_collected[s] >= SHAPE_QUOTA[s] for s in SHAPES):
        game_state = "win"
        play_sound("win")
    else:
        play_sound("collect")


def reveal_tile(col, row):
    """Called when player steps onto a tile. Arms traps with a fuse so player can jump/run!"""
    global game_state, tiles_collected
    tile = get_tile(col, row)
    if tile["revealed"]:
        return
    tile["revealed"] = True
    tile["visible"]  = True
    if game_state != "playing":
        return

    if tile["type"] == "trap":
        if consume_shield():
            set_event("SHIELD SHATTERED! Blocked 1 trap!", 1.8)
            return
        now = time.time()
        fuse = TRAP_FUSE_TIME * (0.75 if current_level >= 3 else 1.0)
        armed_traps.append({
            "col": col, "row": row,
            "trap_type": tile["trap_type"],
            "arm_time": now,
            "trigger_time": now + fuse,
        })
        play_sound("trap_arm")
        trap_warn = {
            "damage": "! SPIKE TRAP — JUMP (SPACE) OR DASH !",
            "slow":   "! TAR TRAP — JUMP OR DASH OFF !",
            "blind":  "! SMOKE MINE — JUMP OR DASH OFF !",
            "score":  "! DRAIN TRAP — JUMP OR DASH OFF !",
        }
        set_event(trap_warn.get(tile["trap_type"], "! TRAP ARMED — JUMP OR DASH !"), fuse)

    elif tile["type"] == "item":
        collect_item_tile(col, row, tile)

    elif tile["type"] == "powerup":
        apply_powerup(tile["powerup"], col, row)
        tile["type"] = "collected"

    else:
        play_sound("reveal")


def update_armed_traps():
    now = time.time()
    for at in armed_traps[:]:
        if now >= at["trigger_time"]:
            armed_traps.remove(at)
            if game_state != "playing":
                continue
            tc, tr = at["col"], at["row"]
            tile_h = get_tile(tc, tr)["height"]
            on_tile = (player_grid[0] == tc and player_grid[1] == tr)
            if on_tile and player_z <= tile_h + 14.0:
                spawn_particles(tc * TILE_SIZE, tr * TILE_SIZE, tile_h + 12.0,
                                TRAP_COLORS[at["trap_type"]], count=16)
                apply_trap(at["trap_type"])
            else:
                play_sound("dodge")
                get_tile(tc, tr)["type"] = "collected"
                set_event("TRAP DODGED! Tile disarmed!", 1.4)
                spawn_particles(tc * TILE_SIZE, tr * TILE_SIZE, tile_h + 12.0, (0.3, 1.0, 0.4), count=10)


def update_magnet():
    if not has_effect("magnet") or game_state != "playing":
        return
    pc, pr = player_grid
    for dc in range(-2, 3):
        for dr in range(-2, 3):
            t = get_tile(pc + dc, pr + dr)
            if t["type"] == "item" and t["shape"]:
                collect_item_tile(pc + dc, pr + dr, t)


def update_drops(dt):
    global player_health, bonus_time, game_state
    if game_state != "playing":
        return
    px, py = player_world
    for d in drops[:]:
        dx = d["x"] - px
        dy = d["y"] - py
        if math.sqrt(dx * dx + dy * dy) < 42.0 and abs(player_z - d["z"]) < 48.0:
            kind = d["kind"]
            if kind == "heal":
                player_health = min(MAX_HEALTH, player_health + 1)
                set_event("+1 HEART from enemy drop!", 2.2)
                spawn_particles(d["x"], d["y"], d["z"] + 20.0, (1.0, 0.2, 0.3), count=14)
            elif kind == "time":
                add_t = min(4.0, max(0.0, MAX_BONUS_TIME - bonus_time))
                bonus_time += add_t
                set_event(f"+{int(add_t)}s BONUS TIME!" if add_t > 0 else "TIME CAP REACHED!", 1.8)
                spawn_particles(d["x"], d["y"], d["z"] + 20.0, (0.2, 1.0, 0.6), count=14)
            elif kind == "shape":
                sh = d["shape"]
                shape_collected[sh] += 1
                set_event(f"BONUS {sh.upper()} from enemy drop!", 2.2)
                spawn_particles(d["x"], d["y"], d["z"] + 20.0, SHAPE_COLOR[sh], count=16)
                if all(shape_collected[s] >= SHAPE_QUOTA[s] for s in SHAPES):
                    game_state = "win"
                    play_sound("win")
                    drops.remove(d)
                    return
            play_sound("powerup")
            drops.remove(d)


# ─────────────────────────────────────────────────────────────
#  ENEMY SYSTEM
# ─────────────────────────────────────────────────────────────
def enemy_move_speed():
    if current_level >= 3:
        return ENEMY_FAST_SPEED
    return ENEMY_BASE_SPEED


def _make_enemy(col, row):
    if current_level >= 3:
        kind = random.choice(["rusher", "sniper"])
    elif current_level == 2:
        kind = random.choice(["drone", "sniper"])
    else:
        kind = "drone"
    hp = 3 if kind == "rusher" else 2
    return {
        "x": float(col * TILE_SIZE),
        "y": float(row * TILE_SIZE),
        "kind": kind,
        "health": hp,
        "last_shot": time.time() - random.uniform(0, ENEMY_SHOOT_CD * 0.6),
        "patrol_angle": random.uniform(0, 2 * math.pi),
    }


def spawn_enemy_drop(e):
    """Drop a helpful 3D pickup when an enemy is defeated."""
    ec = int(round(e["x"] / TILE_SIZE))
    er = int(round(e["y"] / TILE_SIZE))
    gz = get_tile(ec, er)["height"]
    needed = [s for s in SHAPES if shape_collected[s] < SHAPE_QUOTA[s]]
    r = random.random()
    if player_health < MAX_HEALTH and r < 0.45:
        drops.append({"x": e["x"], "y": e["y"], "z": gz, "kind": "heal", "shape": None})
    elif needed and r < 0.78:
        drops.append({"x": e["x"], "y": e["y"], "z": gz, "kind": "shape", "shape": random.choice(needed)})
    else:
        drops.append({"x": e["x"], "y": e["y"], "z": gz, "kind": "time", "shape": None})


def maybe_spawn_enemies():
    global gun_acquired
    if progress_fraction() < ENEMY_SPAWN_PROGRESS:
        return
    max_enemies = current_level + 1
    if len(enemies) >= max_enemies:
        return

    for _ in range(50):
        angle = random.uniform(0, 2 * math.pi)
        d     = random.uniform(3, 14)
        col   = int(player_grid[0] + math.cos(angle) * d)
        row   = int(player_grid[1] + math.sin(angle) * d)
        if not get_tile(col, row)["pillar"]:
            enemies.append(_make_enemy(col, row))
            if not gun_acquired:
                gun_acquired = True
                set_event("!! ENEMIES INCOMING  CLICK or F = shoot", 4.0)
            play_sound("enemy_spawn")
            break


def update_enemies(dt):
    now    = time.time()
    px, py = player_world
    spd    = enemy_move_speed()

    for e in enemies:
        dx   = px - e["x"]
        dy   = py - e["y"]
        dist = math.sqrt(dx * dx + dy * dy)
        kind = e.get("kind", "drone")

        if dist > 1.0:
            if kind == "sniper":
                chase = 0.25 if dist > 260 else -0.15
            elif kind == "rusher":
                chase = 0.95
            else:
                chase = 0.50
            nx = e["x"] + (dx / dist) * spd * chase * dt
            ny = e["y"] + (dy / dist) * spd * chase * dt
            e["patrol_angle"] += 1.2 * dt
            nx += math.cos(e["patrol_angle"]) * spd * 0.35 * dt
            ny += math.sin(e["patrol_angle"]) * spd * 0.35 * dt

            ec = int(round(nx / TILE_SIZE))
            er = int(round(ny / TILE_SIZE))
            if not get_tile(ec, er)["pillar"]:
                e["x"] = nx
                e["y"] = ny

        # Enemy approaching roar when closing in on player
        if dist < 330.0 and now - e.get("last_roar", 0.0) > 4.5:
            e["last_roar"] = now
            play_sound("enemy_roar")
            if now >= event_msg_until:
                set_event("! HUNTER APPROACHING !", 1.2)

        # Enemy shoots in 3D toward player's chest height
        cd = ENEMY_SHOOT_CD * (0.85 if kind == "sniper" else 1.0)
        rng = ENEMY_SHOOT_RANGE * (1.3 if kind == "sniper" else 1.0)
        if dist < rng and now - e["last_shot"] > cd:
            e["last_shot"] = now
            if dist > 1.0:
                ec = int(round(e["x"] / TILE_SIZE))
                er = int(round(e["y"] / TILE_SIZE))
                ez = get_tile(ec, er)["height"] + 34.0
                tz = player_z + 36.0
                dz = tz - ez
                dist3 = math.sqrt(dx * dx + dy * dy + dz * dz)
                spd_b = 380.0 if kind == "sniper" else (330.0 if current_level >= 3 else 250.0)
                bullets.append({
                    "x": e["x"], "y": e["y"], "z": ez,
                    "vx": (dx / dist3) * spd_b,
                    "vy": (dy / dist3) * spd_b,
                    "vz": (dz / dist3) * spd_b,
                })


def update_bullets(dt):
    global player_health, game_state, flash_color, flash_until, hitmarker_until
    px, py = player_world
    pz = player_z + 36.0

    # Enemy bullets – hurt player
    for b in bullets[:]:
        b["x"] += b["vx"] * dt
        b["y"] += b["vy"] * dt
        b["z"] += b.get("vz", 0.0) * dt
        dx = b["x"] - px
        dy = b["y"] - py
        dz = b["z"] - pz
        if math.sqrt(dx * dx + dy * dy + dz * dz) < BULLET_HIT_RADIUS:
            if consume_shield():
                set_event("SHIELD SHATTERED! Blocked 1 shot!", 1.5)
            else:
                player_health -= 1
                flash_color = (0.8, 0.0, 0.0, 0.6)
                flash_until = time.time() + 0.4
                set_event("! Enemy hit  -1 heart", 2.0)
                spawn_particles(px, py, pz, (1.0, 0.15, 0.15), count=14)
                if player_health <= 0:
                    game_state = "lose_hp"
                    play_sound("lose")
                else:
                    play_sound("hurt")
            if b in bullets:
                bullets.remove(b)
            continue
        bc = int(round(b["x"] / TILE_SIZE))
        br = int(round(b["y"] / TILE_SIZE))
        if get_tile(bc, br)["pillar"] and b["z"] < PILLAR_HEIGHT:
            spawn_particles(b["x"], b["y"], b["z"], (1.0, 0.4, 0.2), count=6, speed=90.0)
            if b in bullets:
                bullets.remove(b)
            continue
        if abs(b["x"] - px) > 1400 or abs(b["y"] - py) > 1400 or b["z"] < -10:
            if b in bullets:
                bullets.remove(b)

    # Player bullets – hurt enemies
    for b in p_bullets[:]:
        b["x"] += b["vx"] * dt
        b["y"] += b["vy"] * dt
        b["z"] += b.get("vz", 0.0) * dt
        hit = False
        for e in enemies[:]:
            dx = b["x"] - e["x"]
            dy = b["y"] - e["y"]
            ec = int(round(e["x"] / TILE_SIZE))
            er = int(round(e["y"] / TILE_SIZE))
            ez = get_tile(ec, er)["height"] + 30.0
            dz = b["z"] - ez
            if math.sqrt(dx * dx + dy * dy + dz * dz) < BULLET_HIT_RADIUS:
                e["health"] -= 1
                hitmarker_until = time.time() + 0.16
                spawn_particles(b["x"], b["y"], b["z"], (1.0, 0.78, 0.25), count=8, speed=140.0)
                if e["health"] <= 0 and e in enemies:
                    enemies.remove(e)
                    spawn_particles(e["x"], e["y"], ez, (1.0, 0.25, 0.1), count=24, speed=240.0)
                    spawn_enemy_drop(e)
                    play_sound("enemy_kill")
                    spawn_replacement_enemy()
                else:
                    play_sound("enemy_hit")
                hit = True
                break
        bc = int(round(b["x"] / TILE_SIZE))
        br = int(round(b["y"] / TILE_SIZE))
        if (not hit) and get_tile(bc, br)["pillar"] and b["z"] < PILLAR_HEIGHT:
            spawn_particles(b["x"], b["y"], b["z"], (0.2, 0.9, 1.0), count=6, speed=90.0)
            hit = True
        if hit or abs(b["x"] - px) > 1400 or abs(b["y"] - py) > 1400 or b["z"] < -10:
            if b in p_bullets:
                p_bullets.remove(b)


def spawn_replacement_enemy():
    """Spawn a new enemy far from player after killing one."""
    for _ in range(60):
        angle = random.uniform(0, 2 * math.pi)
        d     = random.uniform(10, 18)
        col   = int(player_grid[0] + math.cos(angle) * d)
        row   = int(player_grid[1] + math.sin(angle) * d)
        if not get_tile(col, row)["pillar"]:
            enemies.append(_make_enemy(col, row))
            set_event("!! New enemy spawned!", 2.0)
            break


# ─────────────────────────────────────────────────────────────
#  GUN HELPERS
# ─────────────────────────────────────────────────────────────
def player_forward_angle():
    # When player_facing = 0, forward is +Y direction = 90 degrees in math
    return (90 + player_facing) % 360


def actual_gun_angle():
    return (player_forward_angle() + gun_relative_angle) % 360


def gun_direction():
    angle = math.radians(actual_gun_angle())
    dx = math.cos(angle)
    dy = math.sin(angle)
    return dx, dy


def gun_tip_position():
    dx, dy = gun_direction()
    px, py = player_world
    tip_x = px + dx * GUN_TIP_DIST
    tip_y = py + dy * GUN_TIP_DIST
    return tip_x, tip_y


def look_direction_3d(yaw_deg, pitch_deg):
    """Unit 3D look vector where yaw=0 faces +Y, yaw=+90 faces -X (left), pitch=+ up."""
    yr = math.radians(90.0 + yaw_deg)
    pr = math.radians(pitch_deg)
    cp = math.cos(pr)
    return math.cos(yr) * cp, math.sin(yr) * cp, math.sin(pr)


def _camera_aim_target():
    """Compute the 3D world point under the center crosshair, snapping to enemies near the ray."""
    ex, ey, ez = last_cam_eye
    dx, dy, dz = last_cam_dir
    best_t = 900.0
    # Check if an enemy is close to the crosshair ray
    for e in enemies:
        ec = int(round(e["x"] / TILE_SIZE))
        er = int(round(e["y"] / TILE_SIZE))
        ez_e = get_tile(ec, er)["height"] + 30.0
        vx = e["x"] - ex
        vy = e["y"] - ey
        vz = ez_e - ez
        proj = vx * dx + vy * dy + vz * dz
        if proj > 40.0:
            px_r = ex + dx * proj - e["x"]
            py_r = ey + dy * proj - e["y"]
            pz_r = ez + dz * proj - ez_e
            perp = math.sqrt(px_r * px_r + py_r * py_r + pz_r * pz_r)
            if perp < 52.0 and proj < best_t:
                best_t = proj
    return ex + dx * best_t, ey + dy * best_t, ez + dz * best_t


def player_shoot():
    global last_player_shot, player_facing
    now = time.time()
    if not gun_acquired:
        return
    if game_state != "playing":
        return
    if now - last_player_shot < PLAYER_SHOOT_CD:
        return
    last_player_shot = now
    play_sound("shoot")
    bullet_speed = 1800.0
    mode = CAMERA_MODES[camera_mode_idx]
    if mode in ("first_person", "angled"):
        tx, ty, tz = _camera_aim_target()
        px, py = player_world
        if mode == "angled":
            player_facing = player_yaw
            yr = math.radians(90.0 + player_yaw)
            # Muzzle at AK-47 barrel tip
            sx = px + math.cos(yr) * 34.0 + math.sin(yr) * 11.0
            sy = py + math.sin(yr) * 34.0 - math.cos(yr) * 11.0
            sz = player_z + 44.0
        else:
            dx_l, dy_l, dz_l = last_cam_dir
            sx = px + dx_l * 24.0
            sy = py + dy_l * 24.0
            sz = player_z + EYE_HEIGHT - 6.0 + dz_l * 24.0
        vx = tx - sx
        vy = ty - sy
        vz = tz - sz
        mag = max(1.0, math.sqrt(vx * vx + vy * vy + vz * vz))
        vx /= mag; vy /= mag; vz /= mag
        # Subtle CS:GO-style movement/rapid-fire spread
        spread = 0.022 if player_moving else 0.005
        vx += random.uniform(-spread, spread)
        vy += random.uniform(-spread, spread)
        vz += random.uniform(-spread * 0.5, spread * 0.5)
        spawn_particles(sx, sy, sz, (1.0, 0.78, 0.20), count=4, speed=80.0)
        p_bullets.append({
            "x": sx, "y": sy, "z": sz,
            "vx": vx * bullet_speed,
            "vy": vy * bullet_speed,
            "vz": vz * bullet_speed,
        })
    else:
        tip_x, tip_y = gun_tip_position()
        dx, dy = gun_direction()
        p_bullets.append({
            "x": tip_x, "y": tip_y, "z": player_z + GUN_HEIGHT,
            "vx": dx * bullet_speed,
            "vy": dy * bullet_speed,
            "vz": 0.0,
        })


# ─────────────────────────────────────────────────────────────
#  RESET
# ─────────────────────────────────────────────────────────────
def reset_game():
    global player_grid, player_world, player_z, player_vz, player_grounded
    global player_yaw, player_pitch, player_facing, player_moving, bob_phase
    global player_health, shape_collected, tiles_collected, game_state
    global start_time, time_left, tile_map, anim_time
    global status_effects, flash_color, flash_until, event_msg, event_msg_until
    global enemies, bullets, p_bullets, gun_acquired, last_player_shot
    global current_level, gun_relative_angle, camera_mode_idx, camera_angle
    global last_frame_time, last_tick_second, bonus_time
    global combo_count, combo_until, dash_until, last_dash, hitmarker_until, mouse_down

    player_grid[:]  = [0, 0]
    player_world[:] = [0.0, 0.0]
    player_z        = 0.0
    player_vz       = 0.0
    player_grounded = True
    player_yaw      = 0.0
    player_pitch    = -6.0
    player_facing   = 0.0
    player_moving   = False
    bob_phase       = 0.0
    player_health   = MAX_HEALTH
    shape_collected = {s: 0 for s in SHAPES}
    tiles_collected = 0
    game_state      = "playing"
    start_time      = time.time()
    time_left       = float(GAME_DURATION)
    bonus_time      = 0.0
    tile_map.clear()
    status_effects  = []
    particles.clear()
    armed_traps.clear()
    drops.clear()
    combo_count     = 0
    combo_until     = 0.0
    dash_until      = 0.0
    last_dash       = -10.0
    flash_color     = (0.0, 0.0, 0.0, 0.0)
    flash_until     = 0.0
    event_msg       = ""
    event_msg_until = 0.0
    enemies.clear()
    bullets.clear()
    p_bullets.clear()
    gun_acquired       = False
    last_player_shot   = 0.0
    hitmarker_until    = 0.0
    mouse_down         = False
    current_level      = 1
    gun_relative_angle = 0.0
    camera_mode_idx    = 0
    camera_angle       = 45.0
    anim_time          = 0.0
    last_frame_time    = None
    last_tick_second   = -1
    tile_map[(0, 0)] = {
        "revealed": True, "visible": True, "type": "safe",
        "trap_type": None, "shape": None, "powerup": None,
        "height": 0.0, "pillar": False,
    }
    set_mouse_lock(CAMERA_MODES[camera_mode_idx] in ("angled", "first_person"))


# Build the starting tile
tile_map[(0, 0)] = {
    "revealed": True, "visible": True, "type": "safe",
    "trap_type": None, "shape": None, "powerup": None,
    "height": 0.0, "pillar": False,
}


# ─────────────────────────────────────────────────────────────
#  TEXT HELPER  (same pattern as 3D_OpenGL_Intro)
# ─────────────────────────────────────────────────────────────
def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18, color=(1, 1, 1)):
    glColor3f(color[0], color[1], color[2])
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_W, 0, WINDOW_H)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


# ─────────────────────────────────────────────────────────────
#  SCREEN QUAD  (for HUD bars and overlays)
# ─────────────────────────────────────────────────────────────
def draw_screen_quad(x, y, w, h, r, g, b, a=1.0):
    if w <= 0:
        return
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_W, 0, WINDOW_H)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glColor4f(r, g, b, a)
    glBegin(GL_QUADS)
    glVertex2f(x,     y)
    glVertex2f(x + w, y)
    glVertex2f(x + w, y + h)
    glVertex2f(x,     y + h)
    glEnd()
    glDisable(GL_BLEND)
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


# ─────────────────────────────────────────────────────────────
#  SHAPE DRAWING HELPERS
# ─────────────────────────────────────────────────────────────
def draw_torus_manual(R=22, r=9, nring=16, nseg=20):
    for i in range(nring):
        a0 = 2 * math.pi * i       / nring
        a1 = 2 * math.pi * (i + 1) / nring
        glBegin(GL_QUAD_STRIP)
        for j in range(nseg + 1):
            b = 2 * math.pi * j / nseg
            for a in (a0, a1):
                x = (R + r * math.cos(b)) * math.cos(a)
                y = (R + r * math.cos(b)) * math.sin(a)
                z = r * math.sin(b)
                glVertex3f(x, y, z)
        glEnd()


def draw_diamond():
    s = 18
    h = 28
    base = [(s, s, 0), (-s, s, 0), (-s, -s, 0), (s, -s, 0)]
    glBegin(GL_TRIANGLES)
    for i in range(4):
        b0 = base[i]
        b1 = base[(i + 1) % 4]
        glVertex3f(0, 0,  h)
        glVertex3f(b0[0], b0[1], b0[2])
        glVertex3f(b1[0], b1[1], b1[2])
        glVertex3f(0, 0, -h)
        glVertex3f(b1[0], b1[1], b1[2])
        glVertex3f(b0[0], b0[1], b0[2])
    glEnd()


def draw_star():
    R_out = 22
    R_in  = 10
    depth = 8
    pts   = 6
    verts = []
    for k in range(pts * 2):
        a  = math.pi / pts * k
        rr = R_out if k % 2 == 0 else R_in
        verts.append((rr * math.cos(a), rr * math.sin(a)))

    for z in (depth, -depth):
        glBegin(GL_TRIANGLE_FAN)
        glVertex3f(0, 0, z)
        for vx, vy in verts:
            glVertex3f(vx, vy, z)
        glVertex3f(verts[0][0], verts[0][1], z)
        glEnd()

    n = len(verts)
    glBegin(GL_QUADS)
    for i in range(n):
        x0, y0 = verts[i]
        x1, y1 = verts[(i + 1) % n]
        glVertex3f(x0, y0,  depth)
        glVertex3f(x1, y1,  depth)
        glVertex3f(x1, y1, -depth)
        glVertex3f(x0, y0, -depth)
    glEnd()


def draw_unit_box_with_normals():
    """Draw a 1x1x1 cube centered at origin with outward normals for 3D lighting."""
    glBegin(GL_QUADS)
    # Top (+Z)
    glNormal3f(0, 0, 1)
    glVertex3f(-0.5, -0.5,  0.5); glVertex3f( 0.5, -0.5,  0.5)
    glVertex3f( 0.5,  0.5,  0.5); glVertex3f(-0.5,  0.5,  0.5)
    # Bottom (-Z)
    glNormal3f(0, 0, -1)
    glVertex3f(-0.5,  0.5, -0.5); glVertex3f( 0.5,  0.5, -0.5)
    glVertex3f( 0.5, -0.5, -0.5); glVertex3f(-0.5, -0.5, -0.5)
    # Front (+Y)
    glNormal3f(0, 1, 0)
    glVertex3f(-0.5,  0.5, -0.5); glVertex3f(-0.5,  0.5,  0.5)
    glVertex3f( 0.5,  0.5,  0.5); glVertex3f( 0.5,  0.5, -0.5)
    # Back (-Y)
    glNormal3f(0, -1, 0)
    glVertex3f(-0.5, -0.5,  0.5); glVertex3f(-0.5, -0.5, -0.5)
    glVertex3f( 0.5, -0.5, -0.5); glVertex3f( 0.5, -0.5,  0.5)
    # Right (+X)
    glNormal3f(1, 0, 0)
    glVertex3f( 0.5, -0.5, -0.5); glVertex3f( 0.5,  0.5, -0.5)
    glVertex3f( 0.5,  0.5,  0.5); glVertex3f( 0.5, -0.5,  0.5)
    # Left (-X)
    glNormal3f(-1, 0, 0)
    glVertex3f(-0.5, -0.5,  0.5); glVertex3f(-0.5,  0.5,  0.5)
    glVertex3f(-0.5,  0.5, -0.5); glVertex3f(-0.5, -0.5, -0.5)
    glEnd()


def init_gl():
    """Initialize lighting, fog, shared quadric, and compiled display lists."""
    global quadric, LIST_UNIT_BOX, LIST_TORUS, LIST_DIAMOND, LIST_STAR, LIST_SHADOW

    quadric = gluNewQuadric()
    gluQuadricNormals(quadric, GLU_SMOOTH)

    glEnable(GL_DEPTH_TEST)
    glEnable(GL_NORMALIZE)
    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)

    # Warm directional sun + soft ambient fill so 3D blocks have depth
    glLightfv(GL_LIGHT0, GL_POSITION, (0.45, 0.35, 1.0, 0.0))
    glLightfv(GL_LIGHT0, GL_AMBIENT,  (0.45, 0.45, 0.50, 1.0))
    glLightfv(GL_LIGHT0, GL_DIFFUSE,  (0.85, 0.85, 0.80, 1.0))
    glLightfv(GL_LIGHT0, GL_SPECULAR, (0.25, 0.25, 0.25, 1.0))
    glEnable(GL_LIGHT0)

    # Compile static geometry into display lists for lag-free rendering
    LIST_UNIT_BOX = glGenLists(5)
    LIST_TORUS    = LIST_UNIT_BOX + 1
    LIST_DIAMOND  = LIST_UNIT_BOX + 2
    LIST_STAR     = LIST_UNIT_BOX + 3
    LIST_SHADOW   = LIST_UNIT_BOX + 4

    glNewList(LIST_UNIT_BOX, GL_COMPILE)
    draw_unit_box_with_normals()
    glEndList()

    glNewList(LIST_TORUS, GL_COMPILE)
    draw_torus_manual()
    glEndList()

    glNewList(LIST_DIAMOND, GL_COMPILE)
    draw_diamond()
    glEndList()

    glNewList(LIST_STAR, GL_COMPILE)
    draw_star()
    glEndList()

    glNewList(LIST_SHADOW, GL_COMPILE)
    glNormal3f(0, 0, 1)
    glBegin(GL_TRIANGLE_FAN)
    glVertex3f(0, 0, 0)
    for i in range(17):
        a = 2.0 * math.pi * i / 16
        glVertex3f(math.cos(a) * 18.0, math.sin(a) * 18.0, 0)
    glEnd()
    glEndList()


def draw_floating_object(shape, col, row, base_z=0.0):
    """Bobbing and spinning collectible above a 3D tile."""
    phase = col * 1.7 + row * 1.1
    bob   = math.sin(anim_time * 2.4 + phase) * 8.0
    spin  = math.fmod(anim_time * 85, 360.0)

    # Subtle ground shadow on top of the tile
    glPushMatrix()
    glTranslatef(0.0, 0.0, base_z + 0.6)
    glDisable(GL_LIGHTING)
    glColor3f(0.04, 0.05, 0.07)
    glCallList(LIST_SHADOW)
    glEnable(GL_LIGHTING)
    glPopMatrix()

    r, g, b = SHAPE_COLOR[shape]
    glColor3f(r, g, b)
    glTranslatef(0.0, 0.0, base_z + 38.0 + bob)

    if shape == "sphere":
        glRotatef(spin, 0.3, 0.6, 1.0)
        gluSphere(quadric, 18, 18, 18)
    elif shape == "cube":
        glRotatef(spin, 1.0, 0.6, 0.4)
        glutSolidCube(32)
    elif shape == "cone":
        glRotatef(spin, 0.0, 0.0, 1.0)
        glRotatef(-90, 1, 0, 0)
        gluCylinder(quadric, 18, 0, 38, 16, 4)
    elif shape == "torus":
        glRotatef(spin, 0.5, 1.0, 0.2)
        glCallList(LIST_TORUS)
    elif shape == "diamond":
        glRotatef(spin, 0.0, 0.0, 1.0)
        glCallList(LIST_DIAMOND)
    elif shape == "star":
        glRotatef(spin, 0.0, 0.0, 1.0)
        glCallList(LIST_STAR)


def draw_floating_powerup(ptype, col, row, base_z=0.0):
    """Cartoonish 3D animated power-up icons floating above power-up tiles."""
    phase = col * 1.3 + row * 1.9
    bob   = math.sin(anim_time * 2.8 + phase) * 7.0
    spin  = math.fmod(anim_time * 95.0, 360.0)

    # Subtle ground shadow
    glPushMatrix()
    glTranslatef(0.0, 0.0, base_z + 0.6)
    glDisable(GL_LIGHTING)
    glColor3f(0.04, 0.05, 0.07)
    glCallList(LIST_SHADOW)
    glEnable(GL_LIGHTING)
    glPopMatrix()

    glTranslatef(0.0, 0.0, base_z + 38.0 + bob)
    glRotatef(spin, 0, 0, 1)

    if ptype == "magnet":
        # Cartoonish Red & White U-shaped Horseshoe Magnet
        # Red curved arch (top/back of U)
        glColor3f(0.95, 0.14, 0.16)
        glPushMatrix()
        glTranslatef(0, 8, 0)
        glScalef(26, 8, 10)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()
        # Left & Right Red Arms
        for sx in (-10, 10):
            glPushMatrix()
            glTranslatef(sx, 0, 0)
            glScalef(8, 16, 10)
            glCallList(LIST_UNIT_BOX)
            glPopMatrix()
            # White/Silver Magnet Tips
            glColor3f(0.95, 0.96, 0.98)
            glPushMatrix()
            glTranslatef(sx, -11, 0)
            glScalef(8.5, 7, 10.5)
            glCallList(LIST_UNIT_BOX)
            glPopMatrix()
            glColor3f(0.95, 0.14, 0.16)

    elif ptype == "speed":
        # Classic 3D Flash Lightning Bolt (extruded zig-zag silhouette)
        bolt_pts = [
            (  3.0,  22.0),  # top-right tip
            (-11.0,   1.0),  # mid-left outer corner
            ( -1.0,   1.0),  # mid-left inner notch
            ( -6.0, -22.0),  # bottom tip
            ( 11.0,  -2.0),  # mid-right outer corner
            (  1.5,  -2.0),  # mid-right inner notch
        ]
        # Front & back faces (golden yellow)
        glColor3f(1.0, 0.90, 0.10)
        for y_off, ny in ((3.5, 1.0), (-3.5, -1.0)):
            glNormal3f(0.0, ny, 0.0)
            glBegin(GL_TRIANGLES)
            # Upper triangle + lower triangle
            for tri in ((0, 1, 2), (0, 2, 4), (2, 3, 4), (0, 4, 5)):
                for idx_p in tri:
                    px_b, pz_b = bolt_pts[idx_p]
                    glVertex3f(px_b, y_off, pz_b)
            glEnd()
        # Extruded sides (bright orange-gold)
        glColor3f(1.0, 0.65, 0.05)
        n_b = len(bolt_pts)
        glBegin(GL_QUADS)
        for i in range(n_b):
            x0, z0 = bolt_pts[i]
            x1, z1 = bolt_pts[(i + 1) % n_b]
            glNormal3f(z1 - z0, 0.0, x0 - x1)
            glVertex3f(x0,  3.5, z0); glVertex3f(x1,  3.5, z1)
            glVertex3f(x1, -3.5, z1); glVertex3f(x0, -3.5, z0)
        glEnd()

    elif ptype == "shield":
        # Classic 3D Heater / Knight Shield Crest (broad top, pointed bottom V-tip)
        shield_pts = [
            (-14.0,  16.0),  # top-left
            (  0.0,  19.0),  # top-center arch
            ( 14.0,  16.0),  # top-right
            ( 13.0,  -2.0),  # mid-right
            (  0.0, -19.0),  # bottom V-point
            (-13.0,  -2.0),  # mid-left
        ]
        # Outer metallic silver-blue rim
        glColor3f(0.75, 0.88, 0.98)
        for y_off, ny in ((3.0, 1.0), (-3.0, -1.0)):
            glNormal3f(0.0, ny, 0.0)
            glBegin(GL_TRIANGLE_FAN)
            glVertex3f(0.0, y_off, 1.0)
            for sx, sz in shield_pts:
                glVertex3f(sx, y_off, sz)
            glVertex3f(shield_pts[0][0], y_off, shield_pts[0][1])
            glEnd()
        n_s = len(shield_pts)
        glColor3f(0.50, 0.65, 0.80)
        glBegin(GL_QUADS)
        for i in range(n_s):
            x0, z0 = shield_pts[i]
            x1, z1 = shield_pts[(i + 1) % n_s]
            glNormal3f(z1 - z0, 0.0, x0 - x1)
            glVertex3f(x0,  3.0, z0); glVertex3f(x1,  3.0, z1)
            glVertex3f(x1, -3.0, z1); glVertex3f(x0, -3.0, z0)
        glEnd()
        # Inner bright cyan shield face
        glColor3f(0.10, 0.68, 1.0)
        for y_off, ny in ((3.8, 1.0), (-3.8, -1.0)):
            glNormal3f(0.0, ny, 0.0)
            glBegin(GL_TRIANGLE_FAN)
            glVertex3f(0.0, y_off, 1.0)
            for sx, sz in shield_pts:
                glVertex3f(sx * 0.72, y_off, sz * 0.72)
            glVertex3f(shield_pts[0][0] * 0.72, y_off, shield_pts[0][1] * 0.72)
            glEnd()

    else:  # reveal
        # 3D Magnifying Glass (dark handle + golden rim + glowing lens)
        # Handle
        glPushMatrix()
        glTranslatef(-9.0, 0.0, -12.0)
        glRotatef(-40.0, 0, 1, 0)
        glColor3f(0.38, 0.22, 0.10)
        glScalef(4.5, 4.5, 16.0)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()
        # Golden rim
        glPushMatrix()
        glTranslatef(3.0, 0.0, 4.0)
        glRotatef(90.0, 1, 0, 0)
        glColor3f(1.0, 0.86, 0.15)
        glScalef(0.62, 0.62, 0.40)
        glCallList(LIST_TORUS)
        glPopMatrix()
        # Glowing cyan-blue lens
        glPushMatrix()
        glTranslatef(3.0, 0.0, 4.0)
        glColor3f(0.45, 0.92, 1.0)
        glScalef(10.0, 2.2, 10.0)
        gluSphere(quadric, 1.0, 12, 12)
        glPopMatrix()


# ─────────────────────────────────────────────────────────────
#  REALISTIC 3D TRAP MARKERS
# ─────────────────────────────────────────────────────────────
def draw_trap_marker(trap_type):
    if trap_type == "damage":
        # 5 sharp 3D metallic/red spikes rising from the tile
        for sx, sy in ((0, 0), (-18, -18), (18, -18), (-18, 18), (18, 18)):
            glPushMatrix()
            glTranslatef(sx, sy, 0.5)
            glColor3f(0.85, 0.12, 0.12)
            gluCylinder(quadric, 7.0, 0.5, 22.0, 8, 2)
            glPopMatrix()

    elif trap_type == "slow":
        # Bubbling dark amber/tar pool
        glPushMatrix()
        glTranslatef(0, 0, 1.0)
        glColor3f(0.32, 0.22, 0.04)
        gluCylinder(quadric, 28, 28, 2.5, 16, 1)
        glColor3f(0.95, 0.72, 0.08)
        for bx, by, ph in ((-10, 8, 0.0), (12, -6, 2.0), (0, -14, 4.0)):
            bob_s = 3.0 + 1.5 * math.sin(anim_time * 5.0 + ph)
            glPushMatrix()
            glTranslatef(bx, by, 3.0)
            gluSphere(quadric, bob_s, 8, 8)
            glPopMatrix()
        glPopMatrix()

    elif trap_type == "blind":
        # Purple smoke canister + rising gas puffs
        glPushMatrix()
        glTranslatef(0, 0, 1.0)
        glColor3f(0.35, 0.10, 0.55)
        gluCylinder(quadric, 9, 9, 14, 10, 2)
        glColor3f(0.68, 0.20, 0.95)
        for idx, (gx, gy) in enumerate(((-8, 6), (8, -6), (0, 0))):
            gz = 16.0 + ((anim_time * 18.0 + idx * 7.0) % 18.0)
            glPushMatrix()
            glTranslatef(gx, gy, gz)
            gluSphere(quadric, 6.0, 8, 8)
            glPopMatrix()
        glPopMatrix()

    elif trap_type == "score":
        # Spinning blue-red drain vortex rings
        glPushMatrix()
        glTranslatef(0, 0, 5.0)
        glRotatef(anim_time * 180.0, 0, 0, 1)
        glColor3f(0.15, 0.55, 1.0)
        glScalef(1.1, 1.1, 0.35)
        glCallList(LIST_TORUS)
        glPopMatrix()


# ─────────────────────────────────────────────────────────────
#  TILE DRAWING (layered 3D arena blocks)
# ─────────────────────────────────────────────────────────────
def draw_tile(col, row, tile):
    wx    = col * TILE_SIZE
    wy    = row * TILE_SIZE
    size  = TILE_SIZE - 2.0
    half  = size * 0.5
    ttype = tile["type"]
    top_z = tile.get("height", 0.0)
    total_h = BLOCK_DEPTH + top_z
    _, _, safe_rgb, unseen_rgb, pillar_rgb, _ = LEVEL_THEMES[current_level]

    glPushMatrix()
    glTranslatef(wx, wy, 0.0)

    # Top cap colour from current level theme
    if ttype == "pillar":
        cr, cg, cb = pillar_rgb
    elif not tile.get("visible", tile["revealed"]):
        cr, cg, cb = unseen_rgb
    elif ttype in ("safe", "collected", "powerup"):
        cr, cg, cb = safe_rgb
    elif ttype == "trap":
        tr, tg, tb = TRAP_COLORS[tile["trap_type"]]
        cr, cg, cb = tr * 0.42, tg * 0.42, tb * 0.42
    else:
        ir, ig, ib = SHAPE_COLOR[tile["shape"]]
        cr, cg, cb = ir * 0.32, ig * 0.32, ib * 0.32

    # Pulsing red/yellow highlight if this trap is currently armed!
    is_armed = any(at["col"] == col and at["row"] == row for at in armed_traps)
    if is_armed:
        pulse = 0.5 + 0.5 * math.sin(anim_time * 24.0)
        cr, cg, cb = 0.95, 0.25 + 0.65 * pulse, 0.05

    # Two-tone layered 3D block (earth/stone base + 6-unit top cap)
    cap_h = min(6.0, total_h)
    base_h = total_h - cap_h
    if base_h > 0.5:
        glPushMatrix()
        glTranslatef(0.0, 0.0, (top_z - cap_h) - base_h * 0.5)
        glScalef(size, size, base_h)
        glColor3f(cr * 0.58, cg * 0.52, cb * 0.48)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()

    glPushMatrix()
    glTranslatef(0.0, 0.0, top_z - cap_h * 0.5)
    glScalef(size, size, cap_h)
    glColor3f(cr, cg, cb)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Crisp voxel top-edge outline
    glDisable(GL_LIGHTING)
    glColor3f(0.06, 0.07, 0.10)
    glLineWidth(1)
    glBegin(GL_LINE_LOOP)
    glVertex3f(-half, -half, top_z + 0.4)
    glVertex3f( half, -half, top_z + 0.4)
    glVertex3f( half,  half, top_z + 0.4)
    glVertex3f(-half,  half, top_z + 0.4)
    glEnd()
    glEnable(GL_LIGHTING)

    # Floating collectible object above item tiles
    if ttype == "item" and tile["shape"]:
        glPushMatrix()
        draw_floating_object(tile["shape"], col, row, base_z=top_z)
        glPopMatrix()

    # Floating 3D cartoonish power-up icon above uncollected power-up tiles
    if ttype == "powerup" and tile["powerup"]:
        glPushMatrix()
        draw_floating_powerup(tile["powerup"], col, row, base_z=top_z)
        glPopMatrix()

    # Realistic 3D trap marker shown after stepping on it
    if tile["revealed"] and ttype == "trap":
        glPushMatrix()
        glTranslatef(0.0, 0.0, top_z)
        draw_trap_marker(tile["trap_type"])
        glPopMatrix()

    # Sparkle dots on collected tiles
    if tile["revealed"] and ttype == "collected":
        glDisable(GL_LIGHTING)
        glColor3f(0.55, 1.0, 0.55)
        glPointSize(5)
        glBegin(GL_POINTS)
        for ddx, ddy in [(-18,-18),(18,-18),(0,22),(-22,6),(22,6),(0,-24),(10,14),(-10,14)]:
            glVertex3f(ddx, ddy, top_z + 2.0)
        glEnd()
        glPointSize(1)
        glEnable(GL_LIGHTING)

    glPopMatrix()


def draw_grid():
    pc, pr = player_grid
    if has_effect("blind"):
        rad = BLIND_RENDER_RAD
    else:
        rad = BASE_RENDER_RAD
    for dc in range(-rad, rad + 1):
        for dr in range(-rad, rad + 1):
            draw_tile(pc + dc, pr + dr, get_tile(pc + dc, pr + dr))


# ─────────────────────────────────────────────────────────────
#  PLAYER CHARACTER
# ─────────────────────────────────────────────────────────────
def draw_ak47():
    """Draw a detailed 3D AK-47 rifle oriented along +Z (barrel forward)."""
    # Wooden buttstock
    glColor3f(0.48, 0.26, 0.12)
    glPushMatrix()
    glTranslatef(0, -0.6, -11.0)
    glScalef(2.6, 4.4, 9.0)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Dark steel receiver
    glColor3f(0.16, 0.17, 0.20)
    glPushMatrix()
    glTranslatef(0, 0.3, -1.5)
    glScalef(2.8, 4.2, 11.5)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Pistol grip
    glColor3f(0.42, 0.22, 0.10)
    glPushMatrix()
    glTranslatef(0, -3.2, -5.0)
    glRotatef(-20, 1, 0, 0)
    glScalef(2.2, 5.5, 3.0)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Curved banana magazine
    glColor3f(0.24, 0.22, 0.18)
    glPushMatrix()
    glTranslatef(0, -4.5, 1.5)
    glRotatef(18, 1, 0, 0)
    glScalef(2.1, 7.2, 3.4)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(0, -8.8, 3.6)
    glRotatef(36, 1, 0, 0)
    glScalef(2.1, 5.0, 3.2)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Wooden handguard
    glColor3f(0.52, 0.28, 0.12)
    glPushMatrix()
    glTranslatef(0, 0.4, 8.0)
    glScalef(2.9, 3.6, 8.0)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Long dark barrel & gas tube
    glColor3f(0.14, 0.15, 0.18)
    glPushMatrix()
    glTranslatef(0, 0.8, 17.0)
    glScalef(1.5, 1.5, 12.0)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(0, 2.0, 11.5)
    glScalef(1.2, 1.2, 6.5)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Front sight post
    glPushMatrix()
    glTranslatef(0, 2.3, 21.5)
    glScalef(1.0, 2.4, 1.2)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()


def draw_player():
    px, py = player_world
    glPushMatrix()
    glTranslatef(px, py, player_z)
    glRotatef(player_facing, 0, 0, 1)

    # Max Payne / Army Commando color palette
    pants_r, pants_g, pants_b = 0.26, 0.30, 0.22    # olive cargo pants
    jacket_r, jacket_g, jacket_b = 0.16, 0.15, 0.14  # dark tactical leather/army jacket
    vest_r, vest_g, vest_b = 0.28, 0.33, 0.23        # olive army chest rig
    skin_r, skin_g, skin_b = 0.88, 0.71, 0.58        # natural human skin

    if has_effect("slow"):   vest_r, vest_g, vest_b = 0.78, 0.65, 0.12
    if has_effect("speed"):  vest_r, vest_g, vest_b = 0.15, 0.68, 0.65

    # Articulated human legs (olive cargo pants + knee pads + combat boots)
    leg_swing = math.sin(anim_time * 11.0) * 26.0 if player_moving else (16.0 if not player_grounded else 0.0)
    for i, side in enumerate((-6.2, 6.2)):
        swing = leg_swing if i == 0 else -leg_swing
        glPushMatrix()
        glTranslatef(side, 0, 26)
        glRotatef(swing, 1, 0, 0)
        # Thigh
        glColor3f(pants_r, pants_g, pants_b)
        glPushMatrix()
        glTranslatef(0, 0, -6)
        glScalef(6.4, 6.4, 13.0)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()
        # Knee pad
        glColor3f(0.14, 0.15, 0.14)
        glPushMatrix()
        glTranslatef(0, 2.5, -13)
        glScalef(6.8, 3.2, 4.0)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()
        # Calf
        glColor3f(pants_r * 0.92, pants_g * 0.92, pants_b * 0.92)
        glPushMatrix()
        glTranslatef(0, 0, -19)
        glScalef(5.6, 5.6, 11.0)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()
        # Leather combat boot
        glColor3f(0.09, 0.08, 0.07)
        glPushMatrix()
        glTranslatef(0, 2.0, -24.5)
        glScalef(6.2, 10.2, 4.5)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()
        glPopMatrix()

    # Tactical belt + holster
    glColor3f(0.12, 0.10, 0.08)
    glPushMatrix()
    glTranslatef(0, 0, 28)
    glScalef(19, 11.5, 4.0)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()
    glColor3f(0.55, 0.45, 0.25)
    glPushMatrix()
    glTranslatef(0, 6.0, 28)
    glScalef(4.0, 1.2, 3.0)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Jacket torso + Olive Army Tactical Vest
    glColor3f(jacket_r, jacket_g, jacket_b)
    glPushMatrix()
    glTranslatef(0, 0, 40)
    glScalef(20, 12, 21)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()
    # Army vest overlay + ammo pouches
    glColor3f(vest_r, vest_g, vest_b)
    glPushMatrix()
    glTranslatef(0, 1.0, 40.5)
    glScalef(17, 11.5, 16)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()
    glColor3f(0.20, 0.24, 0.17)
    for px_p in (-5.0, 0.0, 5.0):
        glPushMatrix()
        glTranslatef(px_p, 7.0, 35.5)
        glScalef(3.8, 2.0, 5.0)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()

    # Articulated human arms + hands holding AK-47
    arm_swing = math.sin(anim_time * 11.0) * 24.0 if player_moving else 0.0
    aim_pitch = max(-35.0, min(35.0, player_pitch)) if gun_acquired else 0.0
    for side in (-1, 1):
        aim_pose = (side == 1 and gun_acquired)
        glPushMatrix()
        glTranslatef(side * 13.5, 0, 48)
        if aim_pose:
            glRotatef(88.0 + aim_pitch, 1, 0, 0)
        elif gun_acquired and side == -1:
            # Left support arm reaching forward to AK-47 handguard
            glRotatef(78.0 + aim_pitch, 1, 0, 0)
            glRotatef(-26.0, 0, 0, 1)
        else:
            glRotatef(-arm_swing * side, 1, 0, 0)
        # Jacket sleeve
        glColor3f(jacket_r, jacket_g, jacket_b)
        glPushMatrix()
        glTranslatef(0, 0, -7)
        glScalef(5.6, 5.6, 15.0)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()
        # Human hand
        glColor3f(skin_r, skin_g, skin_b)
        glPushMatrix()
        glTranslatef(0, 0, -17)
        glScalef(4.8, 4.8, 4.8)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()
        glPopMatrix()

    # Horizontal AK-47 Rifle aimed forward (+Y) and tilted by aim_pitch
    if gun_acquired:
        glPushMatrix()
        glTranslatef(9.5, 16.0, 43.0)
        glRotatef(-90.0 + aim_pitch, 1, 0, 0)
        glRotatef(180.0, 0, 0, 1)
        glScalef(0.90, 0.90, 0.90)
        draw_ak47()
        glPopMatrix()

    # Human Neck
    glColor3f(skin_r * 0.92, skin_g * 0.92, skin_b * 0.92)
    glPushMatrix()
    glTranslatef(0, 0, 51)
    gluCylinder(quadric, 4.0, 3.8, 5.5, 10, 2)
    glPopMatrix()

    # Sculpted Human Head
    glPushMatrix()
    glTranslatef(0, 0, 61.5)
    glColor3f(skin_r, skin_g, skin_b)
    glScalef(11.5, 12.5, 13.5)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Dark Max Payne-style hair (top + back + sideburns)
    glColor3f(0.14, 0.10, 0.08)
    glPushMatrix()
    glTranslatef(0, -0.8, 68.5)
    glScalef(12.4, 13.4, 4.2)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(0, -5.8, 62.5)
    glScalef(12.0, 3.0, 10.5)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    # Eyes & Nose
    glColor3f(0.08, 0.08, 0.10)
    for ex in (-2.8, 2.8):
        glPushMatrix()
        glTranslatef(ex, 6.4, 62.5)
        glScalef(2.0, 1.0, 1.5)
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()
    glColor3f(skin_r * 0.88, skin_g * 0.88, skin_b * 0.88)
    glPushMatrix()
    glTranslatef(0, 6.7, 60.5)
    glScalef(1.8, 1.5, 3.0)
    glCallList(LIST_UNIT_BOX)
    glPopMatrix()

    glPopMatrix()

    # 3D Translucent Shield Bubble around player when shield is active
    if has_effect("shield"):
        now_s = time.time()
        shield_rem = max(0.0, max(e["until"] - now_s for e in status_effects if e["type"] == "shield"))
        pulse = 0.22 + 0.08 * math.sin(anim_time * 6.0)
        if shield_rem < 1.5 and int(shield_rem * 8) % 2 == 0:
            pulse = 0.08
        glPushMatrix()
        glTranslatef(px, py, player_z + 36.0)
        glDisable(GL_LIGHTING)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glColor4f(0.15, 0.72, 1.0, pulse)
        gluSphere(quadric, 44.0, 20, 20)
        glColor4f(0.40, 0.92, 1.0, min(0.85, pulse * 2.5))
        glRotatef(anim_time * 90.0, 0, 0, 1)
        glScalef(1.85, 1.85, 0.25)
        glCallList(LIST_TORUS)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)
        glEnable(GL_LIGHTING)
        glPopMatrix()


def draw_first_person_gun():
    """Draw a CS:GO-style 3D AK-47 viewmodel in the bottom-right in first-person mode."""
    if not gun_acquired:
        return
    recoil = max(0.0, 1.0 - (time.time() - last_player_shot) / 0.14)
    bob_x = math.cos(bob_phase * 0.5) * 0.014 if (player_moving and player_grounded) else 0.0
    bob_y = abs(math.sin(bob_phase)) * 0.014 if (player_moving and player_grounded) else 0.0

    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluPerspective(55.0, WINDOW_W / WINDOW_H, 0.05, 20.0)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glClear(GL_DEPTH_BUFFER_BIT)

    glTranslatef(0.32 + bob_x, -0.27 - bob_y, -0.62 + recoil * 0.07)
    glRotatef(180.0, 0, 1, 0)
    glRotatef(-recoil * 6.0, 1, 0, 0)
    glScalef(0.024, 0.024, 0.024)
    draw_ak47()

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


# ─────────────────────────────────────────────────────────────
#  ENEMIES
# ─────────────────────────────────────────────────────────────
def draw_enemies():
    now = time.time()
    px, py = player_world
    for e in enemies:
        ec = int(round(e["x"] / TILE_SIZE))
        er = int(round(e["y"] / TILE_SIZE))
        ez = get_tile(ec, er)["height"]
        kind = e.get("kind", "drone")

        glPushMatrix()
        glTranslatef(e["x"], e["y"], ez)

        if kind == "sniper":
            glColor3f(0.75, 0.15, 0.85)
        elif kind == "rusher":
            glColor3f(1.00, 0.35, 0.05)
        else:
            glColor3f(0.85, 0.10, 0.10)

        glTranslatef(0, 0, 8)
        gluCylinder(quadric, 13, 10, 30, 10, 2)
        glTranslatef(0, 0, 30)
        gluSphere(quadric, 12, 12, 12)

        # Enemy eyes (yellow)
        for ex in (-4, 4):
            glPushMatrix()
            glTranslatef(ex, 10, 2)
            glColor3f(1.0, 0.9, 0.0)
            gluSphere(quadric, 3, 8, 8)
            glPopMatrix()

        # Ring that glows bright when about to shoot (or shield ring for rushers)
        since = now - e["last_shot"]
        if since > ENEMY_SHOOT_CD * 0.72:
            glColor3f(1.0, 0.25, 0.0)
        elif kind == "rusher" and e["health"] >= 3:
            glColor3f(0.2, 0.9, 1.0)
        else:
            glColor3f(0.3, 0.1, 0.1)
        glScalef(0.65, 0.65, 0.4)
        glCallList(LIST_TORUS)
        glPopMatrix()

        # Sniper laser sight telegraph before shooting
        if kind == "sniper" and since > ENEMY_SHOOT_CD * 0.65:
            dist_p = math.sqrt((px - e["x"]) ** 2 + (py - e["y"]) ** 2)
            if dist_p < ENEMY_SHOOT_RANGE * 1.3:
                glDisable(GL_LIGHTING)
                glColor3f(1.0, 0.15, 0.20)
                glLineWidth(2)
                glBegin(GL_LINES)
                glVertex3f(e["x"], e["y"], ez + 36.0)
                glVertex3f(px, py, player_z + 36.0)
                glEnd()
                glLineWidth(1)
                glEnable(GL_LIGHTING)


# ─────────────────────────────────────────────────────────────
#  BULLETS
# ─────────────────────────────────────────────────────────────
def _draw_tracer_bolt(b, r, g, bl, length=24.0, width=4.0):
    vx = b["vx"]
    vy = b["vy"]
    vz = b.get("vz", 0.0)
    spd = max(1.0, math.sqrt(vx * vx + vy * vy + vz * vz))
    dx, dy, dz = vx / spd, vy / spd, vz / spd
    bz = b.get("z", 30.0)
    glDisable(GL_LIGHTING)
    glLineWidth(width)
    glColor3f(r, g, bl)
    glBegin(GL_LINES)
    glVertex3f(b["x"] - dx * length, b["y"] - dy * length, bz - dz * length)
    glVertex3f(b["x"] + dx * 4.0,    b["y"] + dy * 4.0,    bz + dz * 4.0)
    glEnd()
    glLineWidth(1)
    glPushMatrix()
    glTranslatef(b["x"], b["y"], bz)
    glColor3f(1.0, 1.0, 1.0)
    gluSphere(quadric, width * 0.9, 6, 6)
    glPopMatrix()
    glEnable(GL_LIGHTING)


def draw_bullets():
    # Enemy bullets: fiery red-orange tracer bolts
    for b in bullets:
        _draw_tracer_bolt(b, 1.0, 0.20, 0.12, length=20.0, width=4.5)

    # Player bullets: crisp small CS:GO-style brass/gold rifle tracers
    for b in p_bullets:
        _draw_tracer_bolt(b, 1.0, 0.84, 0.28, length=16.0, width=2.0)


def draw_particles():
    for p in particles:
        glPushMatrix()
        glTranslatef(p["x"], p["y"], p["z"])
        glScalef(p["size"], p["size"], p["size"])
        glColor3f(p["r"], p["g"], p["b"])
        glCallList(LIST_UNIT_BOX)
        glPopMatrix()


def draw_drops():
    spin = math.fmod(anim_time * 120.0, 360.0)
    bob  = math.sin(anim_time * 4.0) * 5.0
    for d in drops:
        glPushMatrix()
        glTranslatef(d["x"], d["y"], d["z"] + 26.0 + bob)
        glRotatef(spin, 0, 0, 1)
        if d["kind"] == "heal":
            glColor3f(1.0, 0.20, 0.30)
            glScalef(16, 16, 16)
            glCallList(LIST_UNIT_BOX)
        elif d["kind"] == "time":
            glColor3f(0.20, 1.0, 0.55)
            glCallList(LIST_DIAMOND)
        else:
            r, g, b = SHAPE_COLOR[d["shape"]]
            glColor3f(r, g, b)
            glCallList(LIST_STAR)
        glPopMatrix()


# ─────────────────────────────────────────────────────────────
#  HUD (heads-up display – 2D info drawn on top of 3D)
# ─────────────────────────────────────────────────────────────
def draw_hud_circle(cx, cy, radius, r, g, b, a=1.0, filled=True):
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_W, 0, WINDOW_H)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glColor4f(r, g, b, a)
    if filled:
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(cx, cy)
        for i in range(17):
            ang = 2.0 * math.pi * i / 16
            glVertex2f(cx + math.cos(ang) * radius, cy + math.sin(ang) * radius)
        glEnd()
    else:
        glLineWidth(2)
        glBegin(GL_LINE_LOOP)
        for i in range(16):
            ang = 2.0 * math.pi * i / 16
            glVertex2f(cx + math.cos(ang) * radius, cy + math.sin(ang) * radius)
        glEnd()
        glLineWidth(1)
    glDisable(GL_BLEND)
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


def draw_hud_3d_shape(shape, sx, sy):
    """Render a live spinning 3D collectible icon inside the HUD scorecard."""
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    glOrtho(0, WINDOW_W, 0, WINDOW_H, -60.0, 60.0)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    glEnable(GL_DEPTH_TEST)
    glEnable(GL_LIGHTING)
    glClear(GL_DEPTH_BUFFER_BIT)

    r, g, b = SHAPE_COLOR[shape]
    glColor3f(r, g, b)
    glTranslatef(sx, sy, 0.0)
    spin = math.fmod(anim_time * 75.0, 360.0)

    if shape == "sphere":
        glRotatef(spin, 0.3, 0.6, 1.0)
        gluSphere(quadric, 7.5, 14, 14)
    elif shape == "cube":
        glRotatef(25.0, 1.0, 0.0, 0.0)
        glRotatef(spin, 0.0, 1.0, 0.4)
        glutSolidCube(11.5)
    elif shape == "cone":
        glRotatef(-75.0, 1.0, 0.0, 0.0)
        glRotatef(spin, 0.0, 0.0, 1.0)
        glTranslatef(0.0, 0.0, -7.0)
        gluCylinder(quadric, 7.5, 0.0, 15.0, 12, 2)
    elif shape == "torus":
        glRotatef(35.0, 1.0, 0.0, 0.0)
        glRotatef(spin, 0.2, 1.0, 0.3)
        glScalef(0.28, 0.28, 0.28)
        glCallList(LIST_TORUS)
    elif shape == "diamond":
        glRotatef(20.0, 1.0, 0.0, 0.0)
        glRotatef(spin, 0.0, 0.0, 1.0)
        glScalef(0.32, 0.32, 0.32)
        glCallList(LIST_DIAMOND)
    elif shape == "star":
        glRotatef(25.0, 1.0, 0.0, 0.0)
        glRotatef(spin, 0.0, 0.0, 1.0)
        glScalef(0.36, 0.36, 0.36)
        glCallList(LIST_STAR)

    glDisable(GL_LIGHTING)
    glDisable(GL_DEPTH_TEST)

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


def draw_hud():
    now   = time.time()
    BAR_W = 220

    # ── Left status card (dark glass + level accent bar) ────
    lvl_col = {1: (0.35, 1.0, 0.45), 2: (1.0, 0.72, 0.15), 3: (1.0, 0.28, 0.28)}
    lc = lvl_col[current_level]
    card_x, card_y, card_w, card_h = 10, WINDOW_H - 134, 266, 124
    draw_screen_quad(card_x - 2, card_y - 2, card_w + 4, card_h + 4, 0.22, 0.28, 0.38, 0.85)
    draw_screen_quad(card_x, card_y, card_w, card_h, 0.05, 0.07, 0.12, 0.88)
    draw_screen_quad(card_x, card_y + card_h - 4, card_w, 4, lc[0], lc[1], lc[2], 0.95)

    draw_text(card_x + 10, WINDOW_H - 34, "COLLECTQUEST",
              GLUT_BITMAP_TIMES_ROMAN_24, (1.0, 0.86, 0.14))
    draw_screen_quad(card_x + 204, WINDOW_H - 36, 52, 20, lc[0] * 0.25, lc[1] * 0.25, lc[2] * 0.25, 0.95)
    draw_text(card_x + 211, WINDOW_H - 31, f"LVL {current_level}",
              GLUT_BITMAP_HELVETICA_12, lc)

    # HP hearts
    for i in range(MAX_HEALTH):
        if i < player_health:
            r, g, b = 0.95, 0.18, 0.20
        else:
            r, g, b = 0.26, 0.10, 0.12
        draw_screen_quad(card_x + 10 + i * 24, WINDOW_H - 60, 18, 15, r, g, b, 0.95)
    draw_text(card_x + 10 + MAX_HEALTH * 24 + 6, WINDOW_H - 57,
              f"HP {player_health}/{MAX_HEALTH}",
              GLUT_BITMAP_HELVETICA_12, (1.0, 0.72, 0.72))

    # Timer bar (pulses when <= 20s)
    if time_left <= 20:
        pulse_t = 0.65 + 0.35 * math.sin(anim_time * 12.0)
        tc = (1.0, 0.20 * pulse_t, 0.20 * pulse_t)
    elif time_left <= 45:
        tc = (1.0, 0.72, 0.12)
    else:
        tc = (0.45, 1.00, 0.55)
    draw_screen_quad(card_x + 10, WINDOW_H - 80, BAR_W, 12, 0.10, 0.12, 0.16)
    draw_screen_quad(card_x + 10, WINDOW_H - 80, int(BAR_W * min(1.0, time_left / GAME_DURATION)), 12, tc[0], tc[1], tc[2])
    draw_text(card_x + 10, WINDOW_H - 95,
              f"TIME LEFT: {int(time_left):03d}s",
              GLUT_BITMAP_HELVETICA_12, tc)

    # Progress bar
    prog = progress_fraction()
    draw_screen_quad(card_x + 10, WINDOW_H - 111, BAR_W, 10, 0.10, 0.12, 0.16)
    draw_screen_quad(card_x + 10, WINDOW_H - 111, int(BAR_W * prog), 10, 0.28, 0.88, 0.45)
    draw_text(card_x + 10, WINDOW_H - 126,
              f"PROGRESS: {int(prog * 100)}%  ({total_collected()}/{total_target()} required)",
              GLUT_BITMAP_HELVETICA_12, (0.60, 1.00, 0.65))

    # Level threshold markers on progress bar
    for thresh in (0.40, 0.70):
        mx = card_x + 10 + int(BAR_W * thresh)
        draw_screen_quad(mx - 1, WINDOW_H - 113, 2, 14, 1.0, 0.45, 0.05)

    # Active status effects with visual timer bars
    eff_y = WINDOW_H - 144
    for e in status_effects:
        rem = e["until"] - now
        if rem > 0:
            et = e["type"]
            dur = max(0.1, e.get("duration", 5.0))
            frac = min(1.0, rem / dur)
            ec = TRAP_COLORS.get(et, POWERUP_COLORS.get(et, (1, 1, 1)))
            draw_screen_quad(10, eff_y - 4, 150, 14, 0.08, 0.10, 0.15, 0.85)
            draw_screen_quad(10, eff_y - 4, int(150 * frac), 14, ec[0] * 0.75, ec[1] * 0.75, ec[2] * 0.75, 0.90)
            draw_text(14, eff_y - 1, f"{et.upper()} {rem:.1f}s", GLUT_BITMAP_HELVETICA_12, (1.0, 1.0, 1.0))
            eff_y -= 20

    # Gun info
    if gun_acquired:
        if CAMERA_MODES[camera_mode_idx] == "first_person":
            draw_text(10, 68,
                      "Gun ACTIVE  LEFT CLICK or F: shoot",
                      GLUT_BITMAP_HELVETICA_12, (0.85, 0.85, 0.25))
        else:
            draw_text(10, 68,
                      "Gun: " + str(int(actual_gun_angle())).zfill(3) + "  Q/E rotate  CLICK/F shoot",
                      GLUT_BITMAP_HELVETICA_12, (0.85, 0.85, 0.25))

    # Controls line
    ws_note = ""
    if has_effect("slow"):
        ws_note = "  [SLOWED]"
    lock_txt = "LOCKED" if mouse_locked else "FREE"
    snd_txt  = "ON" if sound_enabled else "OFF"
    draw_text(10, 48,
              "Camera: " + CAMERA_MODES[camera_mode_idx].replace("_", " ").upper() + " [C]  Mouse: " + lock_txt + " [M]  Sound: " + snd_txt + " [V]  [R] restart",
              GLUT_BITMAP_HELVETICA_12, (0.65, 0.70, 0.90))
    col = (0.95, 0.80, 0.05) if has_effect("slow") else (0.55, 0.58, 0.75)
    draw_text(10, 30,
              "WASD: move   SPACE: jump   SHIFT: dash   Mouse/Arrows: look" + ws_note,
              GLUT_BITMAP_HELVETICA_12, col)

    # Dash cooldown & Combo streak badge (left side)
    dash_cd_rem = max(0.0, DASH_COOLDOWN - (now - last_dash))
    dash_frac = 1.0 - dash_cd_rem / DASH_COOLDOWN
    draw_screen_quad(10, 88, 120, 8, 0.12, 0.12, 0.16)
    dcol = (0.15, 0.95, 0.90) if dash_frac >= 1.0 else (0.35, 0.50, 0.65)
    draw_screen_quad(10, 88, int(120 * dash_frac), 8, dcol[0], dcol[1], dcol[2])
    draw_text(136, 88, "DASH READY" if dash_frac >= 1.0 else "DASH", GLUT_BITMAP_HELVETICA_12, dcol)

    if combo_count >= 2 and now <= combo_until:
        rem_c = combo_until - now
        draw_screen_quad(10, 108, 165, 22, 0.18, 0.08, 0.28, 0.85)
        draw_text(16, 114, f"COMBO x{combo_count}!  ({rem_c:.1f}s)",
                  GLUT_BITMAP_HELVETICA_12, (1.0, 0.85, 0.15))

    # CS:GO-style dynamic crosshair (active in both 3rd-person and 1st-person)
    if CAMERA_MODES[camera_mode_idx] in ("first_person", "angled") and game_state == "playing":
        cx_m = WINDOW_W // 2
        cy_m = WINDOW_H // 2
        recoil_gap = int(max(0.0, 1.0 - (now - last_player_shot) / 0.18) * 7.0)
        move_gap   = 4 if player_moving else 0
        gap        = 3 + recoil_gap + move_gap
        if gun_acquired:
            cr, cg, cb = 0.20, 1.0, 0.35  # classic CS:GO green
            ex, ey, ez = last_cam_eye
            dx, dy, dz = last_cam_dir
            for e in enemies:
                ec = int(round(e["x"] / TILE_SIZE))
                er = int(round(e["y"] / TILE_SIZE))
                ez_e = get_tile(ec, er)["height"] + 30.0
                vx, vy, vz = e["x"] - ex, e["y"] - ey, ez_e - ez
                proj = vx * dx + vy * dy + vz * dz
                if proj > 40.0:
                    perp = math.sqrt((ex + dx * proj - e["x"]) ** 2 + (ey + dy * proj - e["y"]) ** 2 + (ez + dz * proj - ez_e) ** 2)
                    if perp < 52.0:
                        cr, cg, cb = 1.0, 0.22, 0.22
                        break
        else:
            cr, cg, cb = 1.0, 1.0, 1.0
        draw_screen_quad(cx_m - gap - 6, cy_m - 1, 6, 2, cr, cg, cb, 0.95)
        draw_screen_quad(cx_m + gap,     cy_m - 1, 6, 2, cr, cg, cb, 0.95)
        draw_screen_quad(cx_m - 1, cy_m - gap - 6, 2, 6, cr, cg, cb, 0.95)
        draw_screen_quad(cx_m - 1, cy_m + gap,     2, 6, cr, cg, cb, 0.95)
        draw_screen_quad(cx_m - 1, cy_m - 1, 2, 2, 1.0, 1.0, 1.0, 0.95)

        # Crisp X hitmarker when a bullet hits an enemy
        if now < hitmarker_until:
            for d_x, d_y in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                for step in range(4, 10, 2):
                    draw_screen_quad(cx_m + d_x * step - 1, cy_m + d_y * step - 1, 2, 2, 1.0, 0.95, 0.25, 0.95)

    # ── Centre scorecard: OBJECTS TO COLLECT (with live 3D icons) ──
    panel_w = 360
    panel_x = WINDOW_W // 2 - panel_w // 2
    panel_y = WINDOW_H - 10
    panel_h = 200
    draw_screen_quad(panel_x - 2, panel_y - panel_h - 2, panel_w + 4, panel_h + 4, 0.25, 0.30, 0.42, 0.85)
    draw_screen_quad(panel_x, panel_y - panel_h, panel_w, panel_h, 0.05, 0.06, 0.11, 0.88)
    draw_screen_quad(panel_x, panel_y - 4, panel_w, 4, 1.0, 0.85, 0.15, 0.95)
    draw_text(panel_x + 86, panel_y - 24,
              "OBJECTS TO COLLECT",
              GLUT_BITMAP_HELVETICA_18, (1.0, 0.92, 0.35))

    BAR_OBJ_W = 105
    row_h     = 25
    for idx, shape in enumerate(SHAPES):
        have = shape_collected[shape]
        need = SHAPE_QUOTA[shape]
        done = have >= need
        ir, ig, ib = SHAPE_COLOR[shape]
        rx = panel_x + 14
        ry = panel_y - 54 - idx * row_h

        # Live spinning 3D model icon beside the shape name
        draw_hud_3d_shape(shape, rx + 10, ry + 4)

        name_col = (0.35, 1.00, 0.40) if done else (ir, ig, ib)
        draw_text(rx + 26, ry,
                  shape.upper().ljust(8),
                  GLUT_BITMAP_HELVETICA_12, name_col)

        # Progress bar for this shape
        fill = int(BAR_OBJ_W * min(have, need) / need)
        bx = rx + 105
        draw_screen_quad(bx, ry - 2, BAR_OBJ_W, 13, 0.11, 0.13, 0.18)
        if done:
            draw_screen_quad(bx, ry - 2, BAR_OBJ_W, 13, 0.15, 0.88, 0.35)
            draw_text(bx + BAR_OBJ_W + 10, ry + 1, "DONE", GLUT_BITMAP_HELVETICA_12, (0.35, 1.0, 0.45))
        else:
            draw_screen_quad(bx, ry - 2, fill, 13, ir * 0.85, ig * 0.85, ib * 0.85)
            draw_text(bx + BAR_OBJ_W + 10, ry + 1, f"{have}/{need}", GLUT_BITMAP_HELVETICA_12, (0.95, 0.95, 1.0))

    total_done = sum(1 for s in SHAPES if shape_collected[s] >= SHAPE_QUOTA[s])
    draw_text(panel_x + 14, panel_y - panel_h + 10,
              f"SHAPES COMPLETED: {total_done}/{len(SHAPES)}",
              GLUT_BITMAP_HELVETICA_12, (0.95, 0.90, 0.45))

    # ── Bottom-Right: GTA-Style Minimap ─────────────────────
    map_size = 166
    mx0 = WINDOW_W - map_size - 16
    my0 = 20
    mcx = mx0 + map_size * 0.5
    mcy = my0 + map_size * 0.5
    half_m = map_size * 0.5 - 6.0

    # Dark GTA-style frame & double border
    draw_screen_quad(mx0 - 4, my0 - 4, map_size + 8, map_size + 8, 0.25, 0.30, 0.40, 0.95)
    draw_screen_quad(mx0, my0, map_size, map_size, 0.06, 0.08, 0.12, 0.92)
    theme_name = LEVEL_THEMES[current_level][0]
    draw_text(mx0, my0 + map_size + 8, f"MINIMAP  [{theme_name}]", GLUT_BITMAP_HELVETICA_12, (0.80, 0.90, 1.0))

    # Smooth world-space projection rotated by camera yaw (UP = camera forward)
    yr = math.radians(-player_yaw)
    cos_y, sin_y = math.cos(yr), math.sin(yr)
    px, py = player_world
    pc, pr = player_grid
    px_per_unit = 0.10  # 90-unit tile = 9 pixels on map

    for dc in range(-9, 10):
        for dr in range(-9, 10):
            t = get_tile(pc + dc, pr + dr)
            wx_off = dc * TILE_SIZE - (px - pc * TILE_SIZE)
            wy_off = dr * TILE_SIZE - (py - pr * TILE_SIZE)
            lx = (wx_off * cos_y - wy_off * sin_y) * px_per_unit
            ly = (wx_off * sin_y + wy_off * cos_y) * px_per_unit
            if abs(lx) > half_m - 4 or abs(ly) > half_m - 4:
                continue
            sx = mcx + lx
            sy = mcy + ly
            if t["pillar"]:
                draw_screen_quad(sx - 3, sy - 3, 7, 7, 0.48, 0.52, 0.60, 0.90)
            elif t["type"] == "item" and t["shape"]:
                ir, ig, ib = SHAPE_COLOR[t["shape"]]
                draw_hud_circle(sx, sy, 4.0, ir, ig, ib, 1.0, filled=True)
            elif t["revealed"] and t["type"] == "trap":
                tr, tg, tb = TRAP_COLORS[t["trap_type"]]
                draw_screen_quad(sx - 2, sy - 2, 5, 5, tr, tg, tb, 0.85)
            elif t.get("visible", t["revealed"]):
                draw_screen_quad(sx - 3, sy - 3, 6, 6, 0.18, 0.34, 0.22, 0.45)

    # Enemy blips: pulsing red circles (clamped to border when approaching from afar!)
    pulse_r = 5.5 + 2.5 * math.sin(anim_time * 8.0)
    for e in enemies:
        dx = e["x"] - px
        dy = e["y"] - py
        lx = (dx * cos_y - dy * sin_y) * px_per_unit
        ly = (dx * sin_y + dy * cos_y) * px_per_unit
        clamped = False
        if abs(lx) > half_m - 4 or abs(ly) > half_m - 4:
            scale = (half_m - 4) / max(abs(lx), abs(ly))
            lx *= scale
            ly *= scale
            clamped = True
        sx = mcx + lx
        sy = mcy + ly
        draw_hud_circle(sx, sy, 4.0 if not clamped else 3.2, 1.0, 0.15, 0.15, 1.0, filled=True)
        draw_hud_circle(sx, sy, pulse_r + (2.0 if clamped else 0.0), 1.0, 0.25, 0.25, 0.85, filled=False)

    # Player center marker (white circle + forward pip)
    draw_hud_circle(mcx, mcy, 4.5, 1.0, 1.0, 1.0, 1.0, filled=True)
    draw_screen_quad(mcx - 1, mcy + 4, 3, 5, 0.3, 1.0, 0.9, 1.0)

    if enemies:
        draw_text(mx0, my0 + map_size + 24, f"HUNTERS: {len(enemies)}  (RED = APPROACHING)",
                  GLUT_BITMAP_HELVETICA_12, (1.0, 0.32, 0.32))

    # Dynamic objective hint at bottom-center
    if game_state == "playing":
        still_need = [f"{s.upper()}({SHAPE_QUOTA[s]-shape_collected[s]})"
                      for s in SHAPES if shape_collected[s] < SHAPE_QUOTA[s]]
        if still_need:
            hint = "NEXT TARGETS: " + "  ".join(still_need[:3])
            draw_text(WINDOW_W // 2 - 175, 12, hint, GLUT_BITMAP_HELVETICA_12, (0.95, 0.92, 0.55))

    # ── Event message (centre of screen) ───────────────────
    if now < event_msg_until:
        draw_text(WINDOW_W // 2 - 160, WINDOW_H // 2 + 130,
                  event_msg, GLUT_BITMAP_HELVETICA_18, (1.0, 0.90, 0.10))

    # ── Screen flash on trap hit ────────────────────────────
    if now < flash_until:
        fr, fg, fb, fa = flash_color
        fade = max(0.0, (flash_until - now) / 0.5)
        draw_screen_quad(0, 0, WINDOW_W, WINDOW_H, fr, fg, fb, fa * fade)

    # ── Start menu & End game overlays ─────────────────────
    cx = WINDOW_W // 2
    cy = WINDOW_H // 2

    if game_state == "menu":
        draw_screen_quad(0, 0, WINDOW_W, WINDOW_H, 0.02, 0.03, 0.08, 0.68)
        draw_screen_quad(cx - 310, cy - 175, 620, 350, 0.05, 0.07, 0.14, 0.94)
        draw_text(cx - 125, cy + 132, "COLLECTQUEST 3D",
                  GLUT_BITMAP_TIMES_ROMAN_24, (1.0, 0.86, 0.15))
        draw_text(cx - 265, cy + 92,
                  "Explore the infinite 3D voxel world and collect all 15 required shapes!",
                  GLUT_BITMAP_HELVETICA_18, (0.92, 0.95, 1.0))
        draw_text(cx - 265, cy + 48,
                  "- Watch your GTA MINIMAP (bottom-right) for shapes & red hunters",
                  GLUT_BITMAP_HELVETICA_12, (0.65, 0.90, 1.0))
        draw_text(cx - 265, cy + 24,
                  "- Stepped on a trap? You have 1.1s to JUMP (Space) or DASH (Shift)!",
                  GLUT_BITMAP_HELVETICA_12, (1.0, 0.72, 0.25))
        draw_text(cx - 265, cy + 0,
                  "- Chain pickups within 12s for COMBO BONUS TIME (+3s/+6s/+9s)",
                  GLUT_BITMAP_HELVETICA_12, (0.45, 1.0, 0.55))
        draw_text(cx - 265, cy - 24,
                  "- At 40% progress, Hunters spawn and your blaster unlocks (Click / F)",
                  GLUT_BITMAP_HELVETICA_12, (1.0, 0.45, 0.45))
        draw_text(cx - 265, cy - 68,
                  "WASD: Move   Mouse: Look   Space: Jump   Shift: Dash   C: Camera   V: Sound",
                  GLUT_BITMAP_HELVETICA_12, (0.75, 0.78, 0.90))
        draw_screen_quad(cx - 175, cy - 142, 350, 44, 0.12, 0.62, 0.28, 0.95)
        draw_text(cx - 145, cy - 126, "CLICK OR PRESS ENTER TO PLAY",
                  GLUT_BITMAP_HELVETICA_18, (1.0, 1.0, 1.0))

    if game_state == "win":
        draw_screen_quad(cx - 215, cy - 72, 430, 155, 0.0, 0.14, 0.0, 0.93)
        draw_text(cx - 82,  cy + 58, "YOU  WIN!",
                  GLUT_BITMAP_TIMES_ROMAN_24, (0.15, 1.0, 0.30))
        draw_text(cx - 158, cy + 20,
                  "Collected all " + str(total_target()) + " items in " + str(int(GAME_DURATION - time_left)) + "s",
                  GLUT_BITMAP_HELVETICA_18, (1, 1, 1))
        draw_text(cx - 118, cy - 18, "Press  R  to play again",
                  GLUT_BITMAP_HELVETICA_18, (0.80, 0.80, 0.80))

    elif game_state == "lose_hp":
        draw_screen_quad(cx - 215, cy - 72, 430, 155, 0.22, 0.0, 0.0, 0.93)
        draw_text(cx - 112, cy + 58, "YOU  DIED!",
                  GLUT_BITMAP_TIMES_ROMAN_24, (1.0, 0.18, 0.18))
        draw_text(cx - 132, cy + 20,
                  "Got " + str(total_collected()) + " / " + str(total_target()) + " items",
                  GLUT_BITMAP_HELVETICA_18, (1, 1, 1))
        draw_text(cx - 118, cy - 18, "Press  R  to play again",
                  GLUT_BITMAP_HELVETICA_18, (0.80, 0.80, 0.80))

    elif game_state == "lose_time":
        draw_screen_quad(cx - 215, cy - 72, 430, 155, 0.18, 0.09, 0.0, 0.93)
        draw_text(cx - 98,  cy + 58, "TIME'S  UP!",
                  GLUT_BITMAP_TIMES_ROMAN_24, (1.0, 0.55, 0.05))
        draw_text(cx - 138, cy + 20,
                  "Only got " + str(total_collected()) + " / " + str(total_target()) + " items",
                  GLUT_BITMAP_HELVETICA_18, (1, 1, 1))
        draw_text(cx - 118, cy - 18, "Press  R  to play again",
                  GLUT_BITMAP_HELVETICA_18, (0.80, 0.80, 0.80))


# ─────────────────────────────────────────────────────────────
#  CAMERA
# ─────────────────────────────────────────────────────────────
def setup_camera():
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(fovY, WINDOW_W / WINDOW_H, 1.0, 12000.0)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()

    px, py = player_world
    mode   = CAMERA_MODES[camera_mode_idx]

    if game_state == "menu":
        ang = anim_time * 0.28
        gluLookAt(math.cos(ang) * 420.0, math.sin(ang) * 420.0, 260.0,
                  0.0, 0.0, 20.0,
                  0, 0, 1)
    elif mode == "top_down":
        gluLookAt(px, py, 820.0,
                  px, py, player_z,
                  0, 1, 0)

    elif mode == "angled":
        # PUBG / Battle-Royale style 3rd-person over-the-shoulder camera
        # Offset to the right shoulder so the crosshair sits cleanly in front of your face
        yaw_rad = math.radians(90.0 + player_yaw)
        fwd_x, fwd_y = math.cos(yaw_rad), math.sin(yaw_rad)
        right_x, right_y = math.sin(yaw_rad), -math.cos(yaw_rad)
        pitch_rad = math.radians(max(-45.0, min(45.0, player_pitch)))

        cx = px + right_x * SHOULDER_OFFSET - fwd_x * CAMERA_DIST * math.cos(pitch_rad * 0.4)
        cy = py + right_y * SHOULDER_OFFSET - fwd_y * CAMERA_DIST * math.cos(pitch_rad * 0.4)
        cz = max(player_z + 30.0, player_z + CAMERA_HEIGHT - CAMERA_DIST * math.sin(pitch_rad) * 0.45)

        lx = px + right_x * SHOULDER_OFFSET + fwd_x * 220.0 * math.cos(pitch_rad)
        ly = py + right_y * SHOULDER_OFFSET + fwd_y * 220.0 * math.cos(pitch_rad)
        lz = player_z + 70.0 + 220.0 * math.sin(pitch_rad)

        last_cam_eye[:] = [cx, cy, cz]
        dx_c, dy_c, dz_c = lx - cx, ly - cy, lz - cz
        cmag = max(1.0, math.sqrt(dx_c * dx_c + dy_c * dy_c + dz_c * dz_c))
        last_cam_dir[:] = [dx_c / cmag, dy_c / cmag, dz_c / cmag]
        gluLookAt(cx, cy, cz,
                  lx, ly, lz,
                  0, 0, 1)

    else:  # first_person (Minecraft-style yaw + pitch + subtle head bob)
        bob_z = math.sin(bob_phase) * 2.5 if (player_moving and player_grounded) else 0.0
        eye_z = player_z + EYE_HEIGHT + bob_z
        dx, dy, dz = look_direction_3d(player_yaw, player_pitch)
        last_cam_eye[:] = [px, py, eye_z]
        last_cam_dir[:] = [dx, dy, dz]
        gluLookAt(px, py, eye_z,
                  px + dx * 100.0, py + dy * 100.0, eye_z + dz * 100.0,
                  0, 0, 1)


# ─────────────────────────────────────────────────────────────
#  SMOOTH 3D MOVEMENT & PHYSICS
# ─────────────────────────────────────────────────────────────
def can_occupy(wx, wy, z_foot):
    """Check if player circle at (wx, wy, z_foot) is free of pillars/tall ledges."""
    for ox in (-PLAYER_RADIUS, PLAYER_RADIUS):
        for oy in (-PLAYER_RADIUS, PLAYER_RADIUS):
            c = int(round((wx + ox) / TILE_SIZE))
            r = int(round((wy + oy) / TILE_SIZE))
            t = get_tile(c, r)
            if t["pillar"]:
                return False
            # Allow stepping up small ledges (<= 8 units) or landing on blocks from above
            if t["height"] - z_foot > 10.0:
                return False
    return True


def update_movement(dt):
    global player_z, player_vz, player_grounded, player_moving, player_facing, bob_phase
    global player_yaw, camera_angle

    if game_state != "playing":
        player_moving = False
        return

    # Arrow Left/Right turns look in both 3rd-person and 1st-person
    turn_spd = 135.0 * dt
    if GLUT_KEY_LEFT in special_keys_down:
        player_yaw = (player_yaw + turn_spd) % 360.0
        if CAMERA_MODES[camera_mode_idx] == "first_person":
            player_facing = player_yaw
    if GLUT_KEY_RIGHT in special_keys_down:
        player_yaw = (player_yaw - turn_spd) % 360.0
        if CAMERA_MODES[camera_mode_idx] == "first_person":
            player_facing = player_yaw

    # Forward / strafe axes
    if CAMERA_MODES[camera_mode_idx] in ("first_person", "angled"):
        yaw_rad = math.radians(90.0 + player_yaw)
    else:
        yaw_rad = math.radians(90.0)

    fwd_x, fwd_y     = math.cos(yaw_rad), math.sin(yaw_rad)
    right_x, right_y = math.sin(yaw_rad), -math.cos(yaw_rad)

    move_f = 0.0
    move_r = 0.0
    if 'w' in keys_down or GLUT_KEY_UP in special_keys_down:
        move_f += 1.0
    if 's' in keys_down or GLUT_KEY_DOWN in special_keys_down:
        move_f -= 1.0
    if 'd' in keys_down:
        move_r += 1.0
    if 'a' in keys_down:
        move_r -= 1.0

    vx = fwd_x * move_f + right_x * move_r
    vy = fwd_y * move_f + right_y * move_r
    mag = math.sqrt(vx * vx + vy * vy)

    if mag > 0.001:
        vx /= mag
        vy /= mag
        now_t = time.time()
        spd = PLAYER_WALK_SPEED * (0.35 if has_effect("slow") else (1.75 if has_effect("speed") else 1.0))
        on_armed = any(at["col"] == player_grid[0] and at["row"] == player_grid[1] for at in armed_traps)
        if on_armed and now_t >= dash_until:
            spd *= 0.45  # trap grips your boots unless you Jump or Dash!
        if now_t < dash_until:
            spd *= DASH_SPEED_MULT
            if random.random() < 0.6:
                spawn_particles(player_world[0], player_world[1], player_z + 18.0, (0.2, 0.95, 1.0), count=1, speed=60.0)
        nx = player_world[0] + vx * spd * dt
        ny = player_world[1] + vy * spd * dt

        # Axis-separated sliding collision
        if can_occupy(nx, player_world[1], player_z):
            player_world[0] = nx
        if can_occupy(player_world[0], ny, player_z):
            player_world[1] = ny

        player_moving = True
        bob_phase += dt * 11.0
        if CAMERA_MODES[camera_mode_idx] != "first_person":
            player_facing = math.degrees(math.atan2(vy, vx)) - 90.0
    else:
        player_moving = False

    # Gravity & landing on current tile height
    cur_c = int(round(player_world[0] / TILE_SIZE))
    cur_r = int(round(player_world[1] / TILE_SIZE))
    ground_z = get_tile(cur_c, cur_r)["height"]

    player_vz -= GRAVITY * dt
    player_z  += player_vz * dt
    if player_z <= ground_z:
        player_z = ground_z
        player_vz = 0.0
        player_grounded = True
    else:
        player_grounded = False

    # Update grid coordinates & reveal newly entered tile
    if cur_c != player_grid[0] or cur_r != player_grid[1]:
        player_grid[0] = cur_c
        player_grid[1] = cur_r
        reveal_tile(cur_c, cur_r)


# ─────────────────────────────────────────────────────────────
#  INPUT
# ─────────────────────────────────────────────────────────────
def reshape_listener(w, h):
    global WINDOW_W, WINDOW_H, warping_pointer
    WINDOW_W = max(1, w)
    WINDOW_H = max(1, h)
    glViewport(0, 0, WINDOW_W, WINDOW_H)
    if mouse_locked and CAMERA_MODES[camera_mode_idx] in ("angled", "first_person"):
        warping_pointer = True
        glutWarpPointer(WINDOW_W // 2, WINDOW_H // 2)


def toggle_fullscreen():
    global is_fullscreen
    is_fullscreen = not is_fullscreen
    if is_fullscreen:
        glutFullScreen()
    else:
        glutReshapeWindow(1000, 800)
        glutPositionWindow(80, 40)


def set_mouse_lock(locked):
    global mouse_locked, warping_pointer
    mouse_locked = locked
    if locked and CAMERA_MODES[camera_mode_idx] in ("angled", "first_person"):
        glutSetCursor(GLUT_CURSOR_NONE)
        warping_pointer = True
        glutWarpPointer(WINDOW_W // 2, WINDOW_H // 2)
    else:
        glutSetCursor(GLUT_CURSOR_INHERIT)


def trigger_dash():
    global dash_until, last_dash
    now = time.time()
    if game_state != "playing":
        return
    if now - last_dash < DASH_COOLDOWN:
        return
    last_dash = now
    dash_until = now + DASH_DURATION
    play_sound("dash")
    spawn_particles(player_world[0], player_world[1], player_z + 20.0, (0.2, 0.95, 1.0), count=10, speed=150.0)


def keyboard_listener(key, x, y):
    global camera_mode_idx, gun_relative_angle, player_vz, player_grounded, sound_enabled

    try:
        ch = key.decode('utf-8').lower()
    except Exception:
        return

    keys_down.add(ch)

    if game_state == "menu" and ch in ('\r', '\n', ' '):
        reset_game()
        return

    if (glutGetModifiers() & GLUT_ACTIVE_SHIFT) != 0:
        trigger_dash()

    if ch == 'q':
        if gun_acquired and game_state == "playing":
            gun_relative_angle += 6
    elif ch == 'e':
        if gun_acquired and game_state == "playing":
            gun_relative_angle -= 6
    elif ch == 'c':
        camera_mode_idx = (camera_mode_idx + 1) % len(CAMERA_MODES)
        set_mouse_lock(CAMERA_MODES[camera_mode_idx] in ("angled", "first_person"))
    elif ch == 'm' or ch == '\t':
        set_mouse_lock(not mouse_locked)
    elif ch == '\x1b':  # Esc unlocks cursor
        set_mouse_lock(False)
    elif ch == 'r':
        reset_game()
    elif ch == 'v':
        sound_enabled = not sound_enabled
        set_event("Sound " + ("ON" if sound_enabled else "MUTED"), 1.5)
    elif ch == 'f':
        player_shoot()
    elif ch == ' ':
        if player_grounded and game_state == "playing":
            player_vz = JUMP_SPEED
            player_grounded = False
            play_sound("jump")


def keyboard_up_listener(key, x, y):
    try:
        ch = key.decode('utf-8').lower()
        keys_down.discard(ch)
    except Exception:
        pass


def special_key_listener(key, x, y):
    special_keys_down.add(key)
    if key in (112, 113):  # Left/Right Shift in FreeGLUT
        trigger_dash()
    elif key == GLUT_KEY_F11:
        toggle_fullscreen()


def special_up_listener(key, x, y):
    special_keys_down.discard(key)


def mouse_listener(button, state, x, y):
    global mouse_down
    if button == GLUT_LEFT_BUTTON:
        if state == GLUT_DOWN:
            mouse_down = True
            if game_state == "menu":
                reset_game()
                return
            if CAMERA_MODES[camera_mode_idx] in ("angled", "first_person") and not mouse_locked:
                set_mouse_lock(True)
            player_shoot()
        elif state == GLUT_UP:
            mouse_down = False


def motion_listener(x, y):
    global player_yaw, player_pitch, player_facing, warping_pointer
    if game_state == "menu" or CAMERA_MODES[camera_mode_idx] not in ("angled", "first_person") or not mouse_locked:
        return
    if warping_pointer:
        warping_pointer = False
        return

    cx = WINDOW_W // 2
    cy = WINDOW_H // 2
    dx = x - cx
    dy = y - cy
    if dx == 0 and dy == 0:
        return

    player_yaw = (player_yaw - dx * MOUSE_SENSITIVITY) % 360.0
    player_pitch = max(-82.0, min(82.0, player_pitch - dy * MOUSE_SENSITIVITY))
    player_facing = player_yaw

    warping_pointer = True
    glutWarpPointer(cx, cy)


# ─────────────────────────────────────────────────────────────
#  DISPLAY & IDLE
# ─────────────────────────────────────────────────────────────
def apply_fog():
    glEnable(GL_FOG)
    glFogi(GL_FOG_MODE, GL_LINEAR)
    sky_rgb = LEVEL_THEMES[current_level][1]
    if has_effect("blind"):
        glFogfv(GL_FOG_COLOR, (0.14, 0.04, 0.24, 1.0))
        glFogf(GL_FOG_START, TILE_SIZE * 0.5)
        glFogf(GL_FOG_END, TILE_SIZE * 2.2)
    else:
        glFogfv(GL_FOG_COLOR, (sky_rgb[0], sky_rgb[1], sky_rgb[2], 1.0))
        glFogf(GL_FOG_START, TILE_SIZE * (BASE_RENDER_RAD - 2.5))
        glFogf(GL_FOG_END, TILE_SIZE * (BASE_RENDER_RAD + 0.5))


def show_screen():
    global anim_time, time_left, game_state, last_frame_time, last_tick_second

    now = time.perf_counter()
    if last_frame_time is None:
        dt = 0.016
    else:
        dt = min(now - last_frame_time, 0.05)
    last_frame_time = now

    anim_time += dt
    tick_effects()
    update_level()
    update_duff_music()

    if game_state == "playing":
        time_left = max(0.0, (GAME_DURATION + bonus_time) - (time.time() - start_time))
        if time_left <= 0:
            game_state = "lose_time"
            play_sound("lose")
        else:
            sec = int(math.ceil(time_left))
            if sec <= 15 and sec != last_tick_second:
                last_tick_second = sec
                play_sound("tick")
        maybe_spawn_enemies()
        if mouse_down or 'f' in keys_down:
            player_shoot()
        update_enemies(dt)
        update_bullets(dt)
        update_armed_traps()
        update_magnet()
        update_drops(dt)

    update_particles(dt)
    update_movement(dt)

    sky_rgb = LEVEL_THEMES[current_level][1]
    sun_dir = LEVEL_THEMES[current_level][5]
    if has_effect("blind"):
        glClearColor(0.14, 0.04, 0.24, 1.0)
    else:
        glClearColor(sky_rgb[0], sky_rgb[1], sky_rgb[2], 1.0)
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glViewport(0, 0, WINDOW_W, WINDOW_H)

    setup_camera()
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_LIGHTING)
    glLightfv(GL_LIGHT0, GL_POSITION, (sun_dir[0], sun_dir[1], sun_dir[2], 0.0))
    apply_fog()

    draw_grid()

    if game_state != "menu" and CAMERA_MODES[camera_mode_idx] != "first_person":
        draw_player()

    draw_enemies()
    draw_bullets()
    draw_drops()
    draw_particles()

    if game_state == "playing" and CAMERA_MODES[camera_mode_idx] == "first_person":
        glDisable(GL_FOG)
        draw_first_person_gun()

    glDisable(GL_FOG)
    glDisable(GL_LIGHTING)
    glDisable(GL_DEPTH_TEST)
    draw_hud()

    glutSwapBuffers()


def idle():
    glutPostRedisplay()


# ─────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────
def main():
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_W, WINDOW_H)
    glutInitWindowPosition(80, 40)
    glutCreateWindow(b"CollectQuest 3D")

    init_gl()
    init_sounds()
    glutIgnoreKeyRepeat(1)
    set_mouse_lock(False)

    glutDisplayFunc(show_screen)
    glutReshapeFunc(reshape_listener)
    glutKeyboardFunc(keyboard_listener)
    glutKeyboardUpFunc(keyboard_up_listener)
    glutSpecialFunc(special_key_listener)
    glutSpecialUpFunc(special_up_listener)
    glutMouseFunc(mouse_listener)
    glutPassiveMotionFunc(motion_listener)
    glutMotionFunc(motion_listener)
    glutIdleFunc(idle)

    glutMainLoop()


if __name__ == "__main__":
    main()