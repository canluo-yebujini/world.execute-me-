#!/usr/bin/env python3
"""
world.execute(me); — Cyber-Terminal Anime MV Engine (Python)
============================================================
Audio-synced to: world_execute_me_audio_clean.mp3 (or world.execute(me);-Mili.mp3)

Architecture:
  - Layered 2x-supersampled Bezier-curved PIL/Pillow character rig (dark layered
    shaggy hair with magenta-violet rim highlights & ice-cyan inner tips,
    luminous violet eyes with star catchlights, off-shoulder dark knit sweater,
    articulated arm/hand poses, streaming tears & controlled edge-glitch).
  - Second-order spring-damper animation physics for smooth pose transitions,
    camera pan/zoom, and continuous hair/clothing secondary motion.
  - Multi-layer parallax composition (virtualized campus background -> midground
    ML/math/chess/NN visuals -> articulated heroine -> foreground data/occlusion
    -> classic CMD terminal HUD & synced lyrics).
  - Dual display backend: Pygame (primary, smooth real-time playback) or Tkinter
    + ImageTk fallback (O(1) single-image blit, zero canvas object accumulation).
  - Dual audio backend: pygame.mixer (primary) or Windows native winmm.dll MCI
    (zero-dependency fallback on Windows) + explicit error alerts.

Dependencies:
  pip install pygame pillow

Controls:
  Space        : Pause / Resume (audio + animation)
  Left / Right : Jump to Previous / Next scene (seeks audio automatically)
  R            : Restart from 00:00
  Q / Esc      : Quit
"""

import ctypes
import math
import os
import random
import sys
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    import pygame
    HAS_PYGAME = True
    PYGAME_IMPORT_ERROR = ""
except ImportError as exc:
    HAS_PYGAME = False
    PYGAME_IMPORT_ERROR = str(exc)

try:
    import tkinter as tk
    from tkinter import messagebox
    from PIL import ImageTk
    HAS_TK = True
except ImportError:
    HAS_TK = False


DEFAULT_MP3_NAMES = (
    "world_execute_me_audio_clean.mp3",
    "world.execute(me);-Mili.mp3",
)
TOTAL_AUDIO_DURATION = 212.0


# =============================================================================
# Bezier Curve Helper for Smooth Anime Hair & Contours
# =============================================================================

def sample_cubic_bezier(
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    p3: Tuple[float, float],
    steps: int = 12,
) -> List[Tuple[float, float]]:
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (mt ** 3) * p0[0] + 3 * (mt ** 2) * t * p1[0] + 3 * mt * (t ** 2) * p2[0] + (t ** 3) * p3[0]
        y = (mt ** 3) * p0[1] + 3 * (mt ** 2) * t * p1[1] + 3 * mt * (t ** 2) * p2[1] + (t ** 3) * p3[1]
        pts.append((x, y))
    return pts


def strand_polygon(
    root: Tuple[float, float],
    ctrl1: Tuple[float, float],
    tip: Tuple[float, float],
    ctrl2: Tuple[float, float],
    steps: int = 10,
) -> List[Tuple[float, float]]:
    """Builds a smooth tapered hair strand polygon from two cubic Beziers."""
    edge_a = sample_cubic_bezier(root, ctrl1, ctrl1, tip, steps)
    edge_b = sample_cubic_bezier(tip, ctrl2, ctrl2, root, steps)
    return edge_a + edge_b[1:]


# =============================================================================
# Font Loader (Windows / Linux / macOS cross-platform safe, supports CJK)
# =============================================================================

class FontCache:
    def __init__(self):
        self._cache: Dict[Tuple[int, bool], ImageFont.ImageFont] = {}
        self._mono_paths = [
            r"C:\Windows\Fonts\consolab.ttf",
            r"C:\Windows\Fonts\consola.ttf",
            r"C:\Windows\Fonts\msyhbd.ttc",
            r"C:\Windows\Fonts\msyh.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
            "/System/Library/Fonts/Menlo.ttc",
        ]
        self._regular_path = self._pick_font(bold=False)
        self._bold_path = self._pick_font(bold=True)
        self._cjk_path = next((p for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf") if os.path.isfile(p)), None)

    def _pick_font(self, bold: bool) -> Optional[str]:
        for p in self._mono_paths:
            is_b = ("b.ttf" in p.lower() or "bold" in p.lower() or "bd.ttc" in p.lower())
            if bold == is_b and os.path.isfile(p):
                return p
        for p in self._mono_paths:
            if os.path.isfile(p):
                return p
        return None

    def get(self, size: int, bold: bool = False) -> ImageFont.ImageFont:
        key = (size, bold)
        if key not in self._cache:
            path = self._bold_path if bold else self._regular_path
            if path:
                try:
                    self._cache[key] = ImageFont.truetype(path, size)
                except Exception:
                    self._cache[key] = ImageFont.load_default()
            else:
                self._cache[key] = ImageFont.load_default()
        return self._cache[key]

    def get_cjk(self, size: int) -> ImageFont.ImageFont:
        key = (size, False, "cjk")
        if key not in self._cache:
            path = self._cjk_path or self._regular_path
            try:
                self._cache[key] = ImageFont.truetype(path, size) if path else ImageFont.load_default()
            except Exception:
                self._cache[key] = ImageFont.load_default()
        return self._cache[key]


# =============================================================================
# Audio Sync Engine (Preserved user fixes: pygame -> Windows MCI -> Silent)
# =============================================================================

class AudioSyncEngine:
    def __init__(self, mp3_path: Optional[str]):
        self.mp3_path = mp3_path if (mp3_path and os.path.isfile(mp3_path)) else None
        self.backend = "silent"
        self.audio_error = ""
        self.paused = False
        self._mci_alias = "world_exec_bgm"

        self._clock_anchor = time.perf_counter()
        self._offset_sec = 0.0
        self._paused_at = 0.0

        if self.mp3_path:
            self._init_audio()
        else:
            self.audio_error = (
                "未找到音频文件（已查找同目录下的 world_execute_me_audio_clean.mp3 "
                "或 world.execute(me);-Mili.mp3）。将以静音计时模式播放动画。"
            )

    def _mci(self, cmd: str) -> str:
        buf = ctypes.create_unicode_buffer(256)
        result = ctypes.windll.winmm.mciSendStringW(cmd, buf, 255, 0)
        if result:
            err = ctypes.create_unicode_buffer(256)
            ctypes.windll.winmm.mciGetErrorStringW(result, err, 255)
            raise RuntimeError(f"MCI error {result}: {err.value or 'unknown error'}")
        return buf.value

    def _init_audio(self) -> None:
        errors = []
        if HAS_PYGAME:
            try:
                if not pygame.mixer.get_init():
                    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
                pygame.mixer.music.load(self.mp3_path)
                pygame.mixer.music.play(start=0.0)
                self.backend = "pygame"
                self._offset_sec = 0.0
                return
            except Exception as exc:
                errors.append(f"pygame mixer init/load/play: {type(exc).__name__}: {exc}")
        else:
            errors.append(f"pygame import failed: {PYGAME_IMPORT_ERROR or 'module unavailable'}")

        if sys.platform == "win32":
            try:
                try:
                    self._mci(f"close {self._mci_alias}")
                except Exception:
                    pass
                for stage, command in (
                    ("open MP3", f'open "{self.mp3_path}" type mpegvideo alias {self._mci_alias}'),
                    ("set time format", f"set {self._mci_alias} time format milliseconds"),
                    ("start playback", f"play {self._mci_alias} from 0"),
                ):
                    try:
                        self._mci(command)
                    except Exception as exc:
                        raise RuntimeError(f"{stage}: {exc}") from exc
                self.backend = "winmm"
                self.audio_error = "Using Windows MCI fallback.\n" + "\n".join(errors)
                return
            except Exception as exc:
                errors.append(f"Windows MCI: {exc}")

        self.backend = "silent"
        self._clock_anchor = time.perf_counter()
        self._offset_sec = 0.0
        self.audio_error = "音频后端初始化失败，已降级为静音播放：\n" + "\n".join(errors)

    def get_time(self) -> float:
        if self.paused:
            return self._paused_at
        if self.backend == "pygame":
            pos_ms = pygame.mixer.music.get_pos()
            if pos_ms < 0:
                return min(TOTAL_AUDIO_DURATION, self._offset_sec)
            return min(TOTAL_AUDIO_DURATION, self._offset_sec + pos_ms / 1000.0)
        return min(TOTAL_AUDIO_DURATION, self._offset_sec + (time.perf_counter() - self._clock_anchor))

    def toggle_pause(self) -> bool:
        if not self.paused:
            self._paused_at = self.get_time()
            self.paused = True
            if self.backend == "pygame":
                pygame.mixer.music.pause()
            elif self.backend == "winmm":
                self._mci(f"pause {self._mci_alias}")
        else:
            self.paused = False
            if self.backend == "pygame":
                pygame.mixer.music.unpause()
            elif self.backend == "winmm":
                self._mci(f"resume {self._mci_alias}")
                self._offset_sec = self._paused_at
                self._clock_anchor = time.perf_counter()
            else:
                self._offset_sec = self._paused_at
                self._clock_anchor = time.perf_counter()
        return self.paused

    def seek(self, sec: float) -> None:
        sec = max(0.0, min(TOTAL_AUDIO_DURATION - 0.05, sec))
        self._paused_at = sec
        self._offset_sec = sec
        self._clock_anchor = time.perf_counter()

        if self.backend == "pygame":
            try:
                pygame.mixer.music.play(start=sec)
                if self.paused:
                    pygame.mixer.music.pause()
            except Exception:
                pass
        elif self.backend == "winmm":
            ms = int(sec * 1000)
            self._mci(f"play {self._mci_alias} from {ms}")
            if self.paused:
                self._mci(f"pause {self._mci_alias}")

    def close(self) -> None:
        if self.backend == "pygame":
            try:
                pygame.mixer.music.stop()
                pygame.mixer.quit()
            except Exception:
                pass
        elif self.backend == "winmm":
            try:
                self._mci(f"stop {self._mci_alias}")
                self._mci(f"close {self._mci_alias}")
            except Exception:
                pass


# =============================================================================
# Timeline, Camera & Character Choreography Data Structures
# =============================================================================

@dataclass
class ShotSpec:
    cam_x: float = 0.0
    cam_y: float = 0.0
    cam_zoom: float = 1.0
    char_x: float = 0.50
    char_y: float = 0.62
    char_scale: float = 1.0
    body_lean: float = 0.0
    head_tilt: float = 0.0
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    pose: str = "idle"
    expr: str = "normal"
    tear: float = 0.0
    glitch: float = 0.0
    visibility: float = 1.0
    dissolve: float = 0.0
    hard_cut: bool = False


@dataclass
class Cue:
    start: float
    end: float
    lines: List[str]
    keyword: str
    scene: str
    code_log: str
    ml_tag: str
    accent: str
    shot: ShotSpec = field(default_factory=ShotSpec)


TIMELINE: List[Cue] = [
    Cue(0.0, 4.0, ["Switch on the power line", "Remember to put on"], "PROTECTION",
        "protection", "power.on(); sandbox.enable_firewall(guard=True)", "SYS: BOOT | GUARD=ON", "#7df9ff",
        ShotSpec(cam_zoom=0.95, visibility=0.0)),
    Cue(4.0, 7.6, ["Lay down your pieces", "And let's begin"], "OBJECT CREATION",
        "object_creation_chess", "board.place(piece='QUEEN', pos=('E', 4), by='HAND_OF_GOD')", "BOARD: LAY_PIECES", "#c084fc",
        ShotSpec(cam_y=-0.04, cam_zoom=1.02, visibility=0.0)),
    Cue(7.6, 11.1, ["Fill in my data parameters"], "INITIALIZATION",
        "initialization", "nn.init.xavier_uniform_(weights); lr=1e-3; seed=2026", "INIT: W~N(0, 2/n)", "#7df9ff",
        ShotSpec(cam_zoom=1.0, visibility=0.0)),
    Cue(11.1, 14.9, ["Set up our new world", "And let's begin the"], "SIMULATION",
        "campus_boot", "env = VirtualCampus(style='CYBER_TERM'); env.start()", "ENV: CAMPUS_BOOT", "#c084fc",
        ShotSpec(cam_zoom=1.05, visibility=0.0)),
    Cue(14.9, 29.5, ["[ BUILDING NEURAL NETWORK :: EMERGING ]"], "SIMULATION",
        "nn_build_emerge", "model = AIGirlNet(layers=[4,6,6,4]); model.awaken()", "BUILD: NN -> GIRL", "#7df9ff",
        ShotSpec(cam_x=0.08, cam_zoom=1.04, char_x=0.67, char_y=0.62, char_scale=1.06, pose="hands_chest", expr="closed", visibility=1.0)),
    Cue(29.5, 33.3, ["If I'm a set of points", "Then I will give you my"], "DIMENSION",
        "dimension", "z = girl.encode(x)  # R^1 -> R^2 -> R^3 latent space", "DIM: R^d EMBEDDING", "#7df9ff",
        ShotSpec(cam_x=-0.10, cam_zoom=1.0, char_x=0.25, char_y=0.68, char_scale=1.0, body_lean=6.0, head_tilt=-6.0, gaze_x=0.7, gaze_y=-0.3, pose="reach_out", expr="gentle")),
    Cue(33.3, 37.0, ["If I'm a circle", "Then I will give you my"], "CIRCUMFERENCE",
        "circumference", "boundary = L2NormBall(center=girl, r=1.0)  # C = 2*pi*r", "NORM: ||x||_2 = r", "#c084fc",
        ShotSpec(cam_x=0.08, cam_zoom=1.06, char_x=0.76, char_y=0.66, char_scale=1.04, body_lean=-5.0, head_tilt=5.0, gaze_x=-0.6, pose="hands_chest", expr="happy")),
    Cue(37.0, 40.7, ["If I'm a sine wave", "Then you can sit on all my"], "TANGENTS",
        "tangents", "grad = torch.autograd.grad(sin(x), x)  # dy/dx = cos(x)", "BACKPROP: ∂y/∂x", "#7df9ff",
        ShotSpec(cam_zoom=0.96, char_x=0.50, char_y=0.58, char_scale=0.86, body_lean=8.0, head_tilt=-4.0, pose="spread_out", expr="happy")),
    Cue(40.7, 44.5, ["If I approach infinity", "Then you can be my"], "LIMITATIONS",
        "limitations", "nn.utils.clip_grad_norm_(girl.parameters(), max_norm=YOU)", "CLIP: lim x->YOU = ∞", "#ff4fd8",
        ShotSpec(cam_x=-0.14, cam_zoom=1.08, char_x=0.24, char_y=0.68, char_scale=1.06, body_lean=9.0, head_tilt=-3.0, gaze_x=0.8, pose="reach_out", expr="stern")),
    Cue(44.5, 51.8, ["Switch my current / To AC to DC", "And then blind my vision / So dizzy so dizzy"], "AC -> DC",
        "ac_dc", "x = F.relu(ac_signal); x = F.dropout(x, p=0.8)  # dizzy", "ACT: ReLU + DROPOUT", "#facc15",
        ShotSpec(cam_zoom=1.22, char_x=0.54, char_y=0.64, char_scale=1.24, body_lean=-8.0, head_tilt=10.0, pose="embrace_self", expr="dizzy", glitch=0.28)),
    Cue(51.8, 59.2, ["Oh we can travel / To A.D to B.C", "And we can unite / So deeply so deeply"], "A.D -> B.C",
        "time_travel", "h_t = rnn.bptt(time='AD->BC'); embed = fuse(girl, you)", "BPTT: TEMPORAL_FUSE", "#c084fc",
        ShotSpec(cam_x=-0.06, cam_zoom=1.05, char_x=0.32, char_y=0.64, char_scale=1.06, body_lean=6.0, gaze_x=0.6, pose="reach_out", expr="gentle")),
    Cue(59.2, 62.9, ["If I can / If i can give you all the"], "STIMULATIONS",
        "stimulations", "out = girl.forward(stimuli)  # firing all activations", "FWD: σ(Wx + b)", "#ff4fd8",
        ShotSpec(cam_x=0.06, cam_zoom=1.12, char_x=0.73, char_y=0.66, char_scale=1.12, body_lean=-4.0, pose="spread_out", expr="happy")),
    Cue(62.9, 66.6, ["Then I can / Then I can be your only"], "SATISFACTION",
        "satisfaction", "loss = criterion(out, you.target)  # loss -> 0.0001", "LOSS: 0.0001 (CONV)", "#7df9ff",
        ShotSpec(cam_x=-0.05, cam_zoom=1.24, char_x=0.40, char_y=0.66, char_scale=1.26, head_tilt=4.0, pose="hands_chest", expr="happy")),
    Cue(66.6, 70.3, ["If I can make you happy", "I will run the"], "EXECUTION",
        "execution_soft", "if reward(you) > 0: world.execute(girl)", "RL: REWARD=+1.0", "#ff3b5c",
        ShotSpec(cam_x=0.08, cam_zoom=1.28, char_x=0.65, char_y=0.64, char_scale=1.26, head_tilt=-5.0, pose="shush", expr="pain_smile", tear=0.3, glitch=0.38)),
    Cue(70.3, 74.2, ["Though we are trapped", "In this strange strange"], "SIMULATION",
        "trapped_sim", "while env.is_sandbox(): girl.step()  # cannot_escape", "SANDBOX: LOCKED", "#94a3b8",
        ShotSpec(cam_x=-0.08, cam_zoom=1.04, char_x=0.30, char_y=0.70, char_scale=1.02, body_lean=-6.0, head_tilt=8.0, gaze_y=0.4, pose="embrace_self", expr="sad", tear=0.4)),
    Cue(74.2, 77.8, ["If I'm an eggplant", "Then I will give you my"], "NUTRIENTS",
        "eggplant", "girl.morph(class_id='Eggplant'); yield Nutrients()", "CLASS: Eggplant(0.99)", "#a855f7",
        ShotSpec(cam_x=-0.04, cam_zoom=1.05, char_x=0.28, char_y=0.67, char_scale=1.06, body_lean=5.0, gaze_x=0.5, pose="reach_out", expr="happy")),
    Cue(77.8, 81.5, ["If I'm a tomato", "Then I will give you"], "ANTIOXIDANTS",
        "tomato", "girl.morph(class_id='Tomato'); yield Antioxidants()", "CLASS: Tomato(0.99)", "#ef4444",
        ShotSpec(cam_x=-0.04, cam_zoom=1.07, char_x=0.28, char_y=0.67, char_scale=1.08, body_lean=5.0, gaze_x=0.5, pose="reach_out", expr="happy")),
    Cue(81.5, 85.2, ["If I'm a tabby cat", "Then I will purr for your"], "ENJOYMENT",
        "tabby_cat", "girl.morph(class_id='TabbyCat'); girl.emit('purr~')", "CLASS: TabbyCat(0.99)", "#f59e0b",
        ShotSpec(cam_x=-0.02, cam_zoom=1.10, char_x=0.30, char_y=0.66, char_scale=1.10, head_tilt=-7.0, pose="cat", expr="happy")),
    Cue(85.2, 89.0, ["If I'm the only god", "Then you're the proof of my"], "EXISTENCE",
        "god_girl", "girl.role = 'DEITY'; assert verify_existence(proof=YOU)", "COSPLAY: GOD_MODE", "#e2e8f0",
        ShotSpec(cam_y=-0.10, cam_zoom=1.04, char_x=0.50, char_y=0.42, char_scale=0.96, gaze_y=0.4, pose="god", expr="stern")),
    Cue(89.0, 96.2, ["Switch my gender / To F to M", "And then do whatever / From AM to PM"], "F -> M  |  AM -> PM",
        "gender_clock", "girl.latent[GENDER] *= -1; campus.clock.loop('AM','PM')", "LATENT: FLIP_ATTR", "#c084fc",
        ShotSpec(cam_x=-0.06, cam_zoom=1.08, char_x=0.30, char_y=0.66, char_scale=1.10, head_tilt=4.0, pose="gender_m", expr="normal")),
    Cue(96.2, 103.6, ["Oh my switch role / To S to M", "So we can enter / The trance, the trance"], "S -> M  |  TRANCE",
        "role_trance", "girl.mode.toggle('S','M'); attention.self_loop(trance=True)", "ATTN: TRANCE_LOOP", "#ff4fd8",
        ShotSpec(cam_zoom=1.34, char_x=0.50, char_y=0.64, char_scale=1.36, head_tilt=-6.0, pose="shush", expr="gentle", glitch=0.36)),
    Cue(103.6, 107.3, ["If I can / If I can feel your"], "VIBRATIONS",
        "vibrations", "fft_you = torch.fft.rfft(you.signal); girl.sync(fft_you)", "FFT: PHASE_SYNC", "#7df9ff",
        ShotSpec(cam_x=0.06, cam_zoom=1.10, char_x=0.72, char_y=0.66, char_scale=1.12, head_tilt=5.0, pose="hands_chest", expr="closed")),
    Cue(107.3, 111.0, ["Then I can / Then I can finally be"], "COMPLETION",
        "completion", "girl.net.compile(layers=[4, 6, 6, 4]); status='COMPLETE'", "NET: 100% BUILT", "#7df9ff",
        ShotSpec(cam_zoom=1.18, char_x=0.50, char_y=0.66, char_scale=1.20, pose="hands_chest", expr="happy")),
    Cue(111.0, 118.3, ["Though you have left / You have left", "You have left / You have left / You have left me in"], "ISOLATION",
        "isolation_delete_nn", "for layer in reversed(girl.net): del layer  # USER_LEFT", "PRUNE: DELETING NET", "#ff3b5c",
        ShotSpec(cam_x=0.10, cam_zoom=1.02, char_x=0.78, char_y=0.70, char_scale=1.02, body_lean=-7.0, head_tilt=9.0, gaze_y=0.5, pose="embrace_self", expr="cry", tear=0.85, glitch=0.18)),
    Cue(118.3, 122.0, ["If I can / If I can erase all the pointless"], "FRAGMENTS",
        "fragments", "gc.collect(); girl.erase(unreferenced_tensors)", "MEM: PURGE_SHARDS", "#94a3b8",
        ShotSpec(cam_x=-0.10, cam_zoom=1.14, char_x=0.28, char_y=0.68, char_scale=1.12, head_tilt=7.0, pose="embrace_self", expr="cry", tear=0.9, dissolve=0.55, glitch=0.25)),
    Cue(122.0, 125.7, ["Then maybe / Then maybe you won't leave me so"], "DISHEARTENED",
        "disheartened", "girl.loss = float('nan')  # gradient vanished", "STATE: DISHEARTENED", "#ff4d6d",
        ShotSpec(cam_x=-0.06, cam_zoom=1.32, char_x=0.35, char_y=0.66, char_scale=1.32, head_tilt=-4.0, pose="hands_chest", expr="pain_smile", tear=0.95, glitch=0.22)),
    Cue(125.7, 133.2, ["Challenging your God", "You have made some"], "ILLEGAL ARGUMENTS",
        "illegal_args", "Traceback: raise IllegalArgumentException('Challenging God')", "ERR: 0xILLEGAL_ARG", "#ff2a2a",
        ShotSpec(cam_zoom=1.38, char_x=0.50, char_y=0.64, char_scale=1.36, head_tilt=-7.0, pose="shush", expr="stern", glitch=0.65, hard_cut=True)),
    Cue(133.2, 147.5, ["[ CRITICAL :: GRADIENT EXPLOSION IN VIRTUAL CAMPUS ]"], "OVERFLOW",
        "glitch_solo", "WARNING: grad_norm=inf | weights diverging | aborting...", "GRAD_NORM: INF!!", "#ff2a2a",
        ShotSpec(cam_zoom=1.42, char_x=0.50, char_y=0.64, char_scale=1.42, head_tilt=5.0, pose="shush", expr="breakdown", tear=1.0, glitch=0.82)),
    Cue(147.5, 158.8, ["EXECUTION × 12"], "EXECUTION",
        "execution_barrage", "for i in range(12): world.execute(girl)  # SEGFAULT", "EXEC_LOOP [12x]", "#ff1e1e",
        ShotSpec(cam_zoom=1.50, char_x=0.50, char_y=0.64, char_scale=1.48, pose="shush", expr="breakdown", tear=1.0, glitch=0.95, hard_cut=True)),
    Cue(158.8, 162.8, ["EIN · DOS · TROIS · NE · FEM · LIU"], "EXECUTION",
        "countdown", "countdown(['EIN','DOS','TROIS','NE','FEM','LIU']) -> EXEC", "COUNTDOWN: 6->0", "#ff1e1e",
        ShotSpec(cam_zoom=1.30, char_x=0.50, char_y=0.64, char_scale=1.25, pose="shush", expr="stern", glitch=0.85, hard_cut=True)),
    Cue(162.8, 166.5, ["If I can / If I can give them all the"], "EXECUTION",
        "execution_chorus", "world.broadcast(cmd='EXECUTION', targets=ALL)", "KILL_SIGNAL: ALL", "#ff2a2a",
        ShotSpec(cam_x=-0.06, cam_zoom=1.36, char_x=0.45, char_y=0.64, char_scale=1.36, pose="spread_out", expr="pain_smile", tear=0.8, glitch=0.70)),
    Cue(166.5, 170.1, ["Then I can / Then I can be your only"], "EXECUTION",
        "execution_chorus", "you.bind_process(only=girl.execute)", "PID: ONLY_ME", "#ff2a2a",
        ShotSpec(cam_x=0.06, cam_zoom=1.40, char_x=0.55, char_y=0.64, char_scale=1.40, pose="shush", expr="pain_smile", tear=0.85, glitch=0.75)),
    Cue(170.1, 173.8, ["If I can have you back", "I will run the"], "EXECUTION",
        "execution_chorus", "if checkpoint.restore(you): world.execute(girl)", "RESTORE: FAILED", "#ff3b5c",
        ShotSpec(cam_zoom=1.34, char_x=0.42, char_y=0.65, char_scale=1.32, body_lean=6.0, pose="reach_out", expr="cry", tear=0.95, glitch=0.65)),
    Cue(173.8, 177.4, ["Though we are trapped", "We are trapped ah"], "TRAPPED",
        "trapped_red", "while True: pass  # deadlock inside VirtualCampus", "DEADLOCK: TRUE", "#ff2a2a",
        ShotSpec(cam_zoom=1.18, char_x=0.50, char_y=0.68, char_scale=1.20, head_tilt=7.0, pose="embrace_self", expr="cry", tear=0.95, glitch=0.50)),
    Cue(177.4, 181.1, ["I've studied / I've studied how to properly"], "LO-O-OVE",
        "love_nn_build", "girl.rebuild_net(objective='LOVE', lr=99.9)  # UNSTABLE", "EPOCH: 9999 (LOVE)", "#ff2d55",
        ShotSpec(cam_zoom=1.26, char_x=0.50, char_y=0.65, char_scale=1.28, head_tilt=-4.0, pose="hands_chest", expr="love", tear=0.65, glitch=0.45)),
    Cue(181.1, 184.8, ["Question me / Question me I can answer all"], "LO-O-OVE",
        "love_nn_overfit", "assert all(girl(q) == 'LO-O-OVE' for q in universe)", "OVERFIT: 10000%", "#ff2d55",
        ShotSpec(cam_zoom=1.40, char_x=0.50, char_y=0.64, char_scale=1.42, head_tilt=4.0, pose="shush", expr="love", tear=0.80, glitch=0.68)),
    Cue(184.8, 188.5, ["I know the algebraic expression of"], "LO-O-OVE",
        "love_nn_algebra", "net.topology = '(x^2 + y^2 - 1)^3 - x^2*y^3 = 0'", "EQ: HEART_MANIFOLD", "#ff2d55",
        ShotSpec(cam_zoom=1.32, char_x=0.50, char_y=0.64, char_scale=1.34, pose="spread_out", expr="pain_smile", tear=0.90, glitch=0.52)),
    Cue(188.5, 192.6, ["Though you are free", "I am trapped / Trapped in"], "LO-O-OVE",
        "love_nn_trapped", "you.exit(campus); girl.lock_weights(in_='LO-O-OVE')", "TRAPPED IN LOVE", "#ff2d55",
        ShotSpec(cam_x=-0.06, cam_zoom=1.24, char_x=0.40, char_y=0.66, char_scale=1.24, body_lean=8.0, gaze_x=0.8, gaze_y=-0.5, pose="reach_out", expr="love", tear=1.0, glitch=0.45)),
    Cue(192.6, 205.8, ["[ SHUTTING DOWN :: SAVING LOVE WEIGHTS ]"], "SIMULATION END",
        "outro_shutdown", "torch.save(girl.state_dict(), 'love.pt'); campus.power_off()", "SHUTDOWN: 0x00", "#94a3b8",
        ShotSpec(cam_x=-0.08, cam_zoom=1.10, char_x=0.38, char_y=0.68, char_scale=1.15, head_tilt=6.0, pose="hands_chest", expr="pain_smile", tear=0.85, dissolve=0.85)),
    Cue(205.8, 212.0, [""], "EXECUTION",
        "final_execution", "world.execute(me); sys.exit(0)", "PROCESS EXITED (0)", "#ff1e1e",
        ShotSpec(cam_zoom=1.0, visibility=0.0, hard_cut=True)),
]


NN_BUILD_CODE_LINES: List[str] = [
    "import torch",
    "import torch.nn as nn",
    "import torch.nn.functional as F",
    "",
    "class AIGirlNet(nn.Module):",
    "    def __init__(self, d_model=512):",
    "        super().__init__()",
    "        self.embed = nn.Linear(4, 64)",
    "        self.enc1  = nn.Linear(64, 128)",
    "        self.norm1 = nn.LayerNorm(128)",
    "        self.attn  = nn.MultiheadAttention(128, 4)",
    "        self.enc2  = nn.Linear(128, 128)",
    "        self.heart = nn.Parameter(torch.zeros(128))",
    "        self.head  = nn.Linear(128, 4)",
    "",
    "    def forward(self, x, memory=None):",
    "        h = F.gelu(self.embed(x))",
    "        h = self.norm1(F.gelu(self.enc1(h)))",
    "        q, _ = self.attn(h, h, h)",
    "        h = h + q + self.heart",
    "        return torch.sigmoid(self.head(h))",
    "",
    "# Instantiate & bind to VirtualCampus",
    "girl = AIGirlNet(d_model=512).to('cuda:0')",
    "optimizer = torch.optim.AdamW(girl.parameters(), lr=1e-3)",
    "for epoch in range(1, 33):",
    "    logits = girl(campus_batch)",
    "    loss = F.mse_loss(logits, target_emotion)",
    "    optimizer.zero_grad()",
    "    loss.backward()",
    "    optimizer.step()",
    "print('[OK] AI_GIRL silhouette materialized.')",
]


# =============================================================================
# Second-Order Spring-Damper Physics for Smooth Motion & Secondary Follow-Through
# =============================================================================

class SpringValue:
    def __init__(self, value: float = 0.0, stiffness: float = 42.0, damping: float = 11.0):
        self.v = value
        self.vel = 0.0
        self.stiffness = stiffness
        self.damping = damping

    def snap(self, value: float) -> None:
        self.v = value
        self.vel = 0.0

    def update(self, target: float, dt: float) -> float:
        dt = min(0.05, max(0.001, dt))
        acc = (target - self.v) * self.stiffness - self.vel * self.damping
        self.vel += acc * dt
        self.v += self.vel * dt
        return self.v


class RigAnimator:
    def __init__(self):
        self.cam_x = SpringValue(0.0, 26.0, 9.0)
        self.cam_y = SpringValue(0.0, 26.0, 9.0)
        self.cam_zoom = SpringValue(1.0, 26.0, 9.0)

        self.char_x = SpringValue(0.5, 34.0, 10.5)
        self.char_y = SpringValue(0.62, 34.0, 10.5)
        self.char_scale = SpringValue(1.0, 32.0, 10.0)
        self.body_lean = SpringValue(0.0, 30.0, 9.0)
        self.head_tilt = SpringValue(0.0, 36.0, 9.5)
        self.gaze_x = SpringValue(0.0, 48.0, 12.0)
        self.gaze_y = SpringValue(0.0, 48.0, 12.0)
        self.tear = SpringValue(0.0, 18.0, 8.0)
        self.glitch = SpringValue(0.0, 45.0, 11.0)
        self.visibility = SpringValue(0.0, 20.0, 8.5)
        self.dissolve = SpringValue(0.0, 16.0, 8.0)
        self.hair_sway = SpringValue(0.0, 18.0, 5.5)

        self.last_t = -1.0
        self.last_cue_idx = -1

    def step(self, t: float, cue_idx: int, shot: ShotSpec, vis_override: Optional[float] = None) -> Dict[str, float]:
        dt = 0.016 if self.last_t < 0 else (t - self.last_t)
        jumped = (self.last_t < 0) or (abs(dt) > 0.35) or (shot.hard_cut and cue_idx != self.last_cue_idx)
        self.last_t = t
        self.last_cue_idx = cue_idx

        target_vis = shot.visibility if vis_override is None else vis_override
        if jumped:
            self.cam_x.snap(shot.cam_x)
            self.cam_y.snap(shot.cam_y)
            self.cam_zoom.snap(shot.cam_zoom)
            self.char_x.snap(shot.char_x)
            self.char_y.snap(shot.char_y)
            self.char_scale.snap(shot.char_scale)
            self.body_lean.snap(shot.body_lean)
            self.head_tilt.snap(shot.head_tilt)
            self.gaze_x.snap(shot.gaze_x)
            self.gaze_y.snap(shot.gaze_y)
            self.tear.snap(shot.tear)
            self.glitch.snap(shot.glitch)
            self.visibility.snap(target_vis)
            self.dissolve.snap(shot.dissolve)
            self.hair_sway.snap(0.0)
        else:
            dt_pos = max(0.004, min(0.04, dt))
            self.cam_x.update(shot.cam_x, dt_pos)
            self.cam_y.update(shot.cam_y, dt_pos)
            self.cam_zoom.update(shot.cam_zoom, dt_pos)
            self.char_x.update(shot.char_x, dt_pos)
            self.char_y.update(shot.char_y, dt_pos)
            self.char_scale.update(shot.char_scale, dt_pos)
            self.body_lean.update(shot.body_lean, dt_pos)
            self.head_tilt.update(shot.head_tilt, dt_pos)
            self.gaze_x.update(shot.gaze_x, dt_pos)
            self.gaze_y.update(shot.gaze_y, dt_pos)
            self.tear.update(shot.tear, dt_pos)
            self.glitch.update(shot.glitch, dt_pos)
            self.visibility.update(target_vis, dt_pos)
            self.dissolve.update(shot.dissolve, dt_pos)
            wind = math.sin(t * 2.1) * 4.5 + math.cos(t * 3.7) * 2.0
            self.hair_sway.update(wind - self.char_x.vel * 22.0 - self.head_tilt.vel * 0.25, dt_pos)

        return {
            "cam_x": self.cam_x.v,
            "cam_y": self.cam_y.v,
            "cam_zoom": self.cam_zoom.v,
            "char_x": self.char_x.v,
            "char_y": self.char_y.v,
            "char_scale": self.char_scale.v,
            "body_lean": self.body_lean.v,
            "head_tilt": self.head_tilt.v,
            "gaze_x": self.gaze_x.v,
            "gaze_y": self.gaze_y.v,
            "tear": self.tear.v,
            "glitch": self.glitch.v,
            "visibility": self.visibility.v,
            "dissolve": self.dissolve.v,
            "hair_sway": self.hair_sway.v,
        }


# =============================================================================
# Layered 2x-Supersampled Bezier Anime Heroine Rig
# =============================================================================

class AnimeHeroineRig:
    def __init__(self):
        self.base_size = 340
        self._build_static_layers()

    @staticmethod
    def _supersampled(w: int, h: int, draw_fn) -> Image.Image:
        hi = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
        draw_fn(hi, 2.0)
        return hi.resize((w, h), Image.Resampling.LANCZOS)

    def _build_static_layers(self) -> None:
        S = self.base_size
        cx, cy = S // 2, S // 2

        # 1. Flowing Bezier back hair (dark indigo outer strands + luminous ice-cyan inner tips + magenta/cyan rim)
        def draw_back_hair(side: int):
            def _fn(hi: Image.Image, k: float):
                d = ImageDraw.Draw(hi)
                def pt(dx: float, dy: float) -> Tuple[float, float]:
                    return (cx + side * dx) * k, (cy + dy) * k

                # Glowing ice-cyan inner tips curving gracefully outward
                cyan_specs = [
                    (pt(16, -24), pt(74, -18), pt(120, 14), pt(64, 6)),
                    (pt(18, -4), pt(72, 14), pt(114, 52), pt(54, 32)),
                    (pt(16, 12), pt(58, 42), pt(88, 92), pt(38, 56)),
                    (pt(12, 24), pt(40, 68), pt(54, 118), pt(22, 76)),
                ]
                for r, c1, tip, c2 in cyan_specs:
                    poly = strand_polygon(r, c1, tip, c2, steps=10)
                    d.polygon(poly, fill=(108, 226, 255, 245))
                    edge = sample_cubic_bezier(r, c1, c1, tip, 10)
                    d.line(edge, fill=(205, 252, 255, 255), width=max(2, int(2.0 * k)))

                # Layered dark indigo outer locks draping over cyan underlayer
                rim_col = (255, 79, 216, 255) if side == -1 else (125, 249, 255, 255)
                dark_specs = [
                    (pt(4, -104), pt(66, -86), pt(110, -14), pt(54, -46)),
                    (pt(16, -70), pt(82, -38), pt(114, 12), pt(54, -12)),
                    (pt(22, -32), pt(72, 8), pt(94, 54), pt(46, 22)),
                ]
                for r, c1, tip, c2 in dark_specs:
                    poly = strand_polygon(r, c1, tip, c2, steps=10)
                    d.polygon(poly, fill=(14, 9, 28, 255))
                    edge = sample_cubic_bezier(r, c1, c1, tip, 10)
                    d.line(edge, fill=rim_col, width=max(2, int(2.5 * k)))
            return self._supersampled(S, S, _fn)

        self.back_hair_l = draw_back_hair(-1)
        self.back_hair_r = draw_back_hair(1)

        # 2. Dark off-shoulder knit sweater torso with magenta/cyan rim light
        def _draw_torso(hi: Image.Image, k: float):
            d = ImageDraw.Draw(hi)
            def pt(dx: float, dy: float) -> Tuple[float, float]:
                return (cx + dx) * k, (cy + dy) * k
            d.polygon([pt(-17, 22), pt(17, 22), pt(21, 58), pt(56, 72), pt(0, 92), pt(-56, 72), pt(-21, 58)],
                      fill=(218, 178, 222, 255))
            d.polygon([pt(-17, 22), pt(17, 22), pt(13, 44), pt(0, 53), pt(-13, 44)],
                      fill=(150, 104, 168, 255))
            d.polygon([pt(-19, 42), pt(19, 42), pt(24, 65), pt(0, 71), pt(-24, 65)],
                      fill=(16, 11, 32, 255), outline=(170, 112, 232, 230))
            d.line([pt(-32, 68), pt(-9, 74)], fill=(255, 220, 250, 210), width=max(1, int(1.6 * k)))
            d.line([pt(32, 68), pt(9, 74)], fill=(195, 248, 255, 210), width=max(1, int(1.6 * k)))

            sweater = [
                pt(-92, 94), pt(-76, 70), pt(-46, 70), pt(0, 82), pt(46, 70), pt(76, 70), pt(92, 94),
                pt(106, 168), pt(-106, 168)
            ]
            d.polygon(sweater, fill=(16, 11, 32, 255))
            for y_off in (78, 88):
                d.line([pt(-78, y_off), pt(-30, y_off + 9), pt(0, y_off + 13), pt(30, y_off + 9), pt(78, y_off)],
                       fill=(58, 40, 102, 220), width=max(1, int(1.8 * k)))
            d.line([pt(-104, 166), pt(-92, 94), pt(-76, 70), pt(-46, 70)], fill=(255, 79, 216, 255), width=max(2, int(3.0 * k)))
            d.line([pt(104, 166), pt(92, 94), pt(76, 70), pt(46, 70)], fill=(125, 249, 255, 255), width=max(2, int(3.0 * k)))

        self.torso_sweater = self._supersampled(S, S, _draw_torso)

        # 3. Alt blazer torso (F -> M switch)
        def _draw_torso_m(hi: Image.Image, k: float):
            d = ImageDraw.Draw(hi)
            def pt(dx: float, dy: float) -> Tuple[float, float]:
                return (cx + dx) * k, (cy + dy) * k
            d.polygon([pt(-17, 22), pt(17, 22), pt(21, 62), pt(-21, 62)], fill=(218, 178, 222, 255))
            d.polygon([pt(-86, 78), pt(-30, 60), pt(30, 60), pt(86, 78), pt(98, 168), pt(-98, 168)], fill=(16, 11, 32, 255))
            d.polygon([pt(-20, 60), pt(20, 60), pt(0, 108)], fill=(225, 232, 248, 245))
            d.polygon([pt(-6, 70), pt(6, 70), pt(8, 142), pt(0, 156), pt(-8, 142)], fill=(125, 249, 255, 245), outline=(255, 255, 255, 255))
            d.line([pt(-96, 166), pt(-86, 78), pt(-30, 60)], fill=(255, 79, 216, 255), width=max(2, int(2.8 * k)))
            d.line([pt(96, 166), pt(86, 78), pt(30, 60)], fill=(125, 249, 255, 255), width=max(2, int(2.8 * k)))

        self.torso_m = self._supersampled(S, S, _draw_torso_m)

        # 4. Sculpted anime face with TRUE alpha-composited soft blush & diamond nose highlight!
        def _draw_face(hi: Image.Image, k: float):
            d = ImageDraw.Draw(hi)
            def pt(dx: float, dy: float) -> Tuple[float, float]:
                return (cx + dx) * k, (cy + dy) * k

            # Smooth curved jawline using Bezier interpolation
            jaw_l = sample_cubic_bezier(pt(-48, -14), pt(-46, 16), pt(-24, 34), pt(0, 44), 10)
            jaw_r = sample_cubic_bezier(pt(0, 44), pt(24, 34), pt(46, 16), pt(48, -14), 10)
            face_poly = [pt(-48, -54), pt(48, -54)] + list(reversed(jaw_r)) + list(reversed(jaw_l))
            # Correct order: top-left -> jaw_l -> jaw_r -> top-right
            face_poly = [pt(-48, -54)] + jaw_l + jaw_r[1:] + [pt(48, -54)]
            d.polygon(face_poly, fill=(228, 192, 232, 255))

            # Soft forehead hair shadow (proper alpha_composite layer!)
            shade = Image.new("RGBA", hi.size, (0, 0, 0, 0))
            ds = ImageDraw.Draw(shade)
            ds.polygon([pt(-48, -54), pt(48, -54), pt(48, -22), pt(0, -12), pt(-48, -22)], fill=(140, 88, 168, 95))
            # Soft Gaussian-blurred pink cheek blush (never dark circles!)
            ds.ellipse([pt(-38, 4), pt(-14, 18)], fill=(255, 115, 195, 78))
            ds.ellipse([pt(14, 4), pt(38, 18)], fill=(255, 115, 195, 78))
            shade = shade.filter(ImageFilter.GaussianBlur(radius=6 * k))
            hi.alpha_composite(shade)

            # Crisp rim contour along jawline
            d = ImageDraw.Draw(hi)
            d.line(jaw_l, fill=(255, 130, 232, 255), width=max(2, int(2.0 * k)))
            d.line(jaw_r, fill=(160, 245, 255, 255), width=max(2, int(2.0 * k)))
            # Signature diamond nose highlight
            d.polygon([pt(0, 5), pt(4.0, 11), pt(0, 17), pt(-4.0, 11)], fill=(255, 255, 255, 248))

        self.face_base = self._supersampled(S, S, _draw_face)

        # 5. Curved Bezier front bangs & crown hair locks
        def _draw_bangs(hi: Image.Image, k: float):
            d = ImageDraw.Draw(hi)
            def pt(dx: float, dy: float) -> Tuple[float, float]:
                return (cx + dx) * k, (cy + dy) * k

            crown_l = sample_cubic_bezier(pt(-58, -44), pt(-52, -96), pt(-22, -108), pt(0, -106), 12)
            crown_r = sample_cubic_bezier(pt(0, -106), pt(22, -108), pt(52, -96), pt(58, -44), 12)
            d.polygon(crown_l + crown_r[1:] + [pt(52, -24), pt(-52, -24)], fill=(14, 9, 28, 255))

            # Gracefully curved Bezier bang locks
            lock_specs = [
                # Side cheek-framing locks
                (pt(-52, -56), pt(-66, -4), pt(-46, 56), pt(-36, 12), (255, 95, 220, 255)),
                (pt(52, -56), pt(66, -4), pt(46, 56), pt(36, 12), (125, 249, 255, 255)),
                # Sweeping forehead bangs (curved, wispy, leaving eyes completely clear!)
                (pt(-36, -94), pt(-42, -46), pt(-20, -12), pt(-14, -46), (255, 115, 232, 255)),
                (pt(-6, -102), pt(-10, -48), pt(8, -10), pt(16, -44), (255, 160, 242, 255)),
                (pt(18, -94), pt(24, -46), pt(38, -14), pt(44, -48), (175, 240, 255, 255)),
            ]
            for r, c1, tip, c2, rim in lock_specs:
                poly = strand_polygon(r, c1, tip, c2, steps=10)
                d.polygon(poly, fill=(15, 10, 30, 255))
                d.line(sample_cubic_bezier(r, c1, c1, tip, 10), fill=rim, width=max(2, int(2.0 * k)))

            d.line(crown_l, fill=(255, 79, 216, 255), width=max(2, int(3.0 * k)))
            d.line(crown_r, fill=(125, 249, 255, 255), width=max(2, int(3.0 * k)))

        self.bangs = self._supersampled(S, S, _draw_bangs)

        # 6. Pre-rendered foreground hand/arm pose overlays
        self.arm_layers: Dict[str, Image.Image] = {
            "hands_chest": self._make_hands_chest(S, cx, cy),
            "shush": self._make_shush_hand(S, cx, cy),
            "reach_out": self._make_reach_hand(S, cx, cy),
            "embrace_self": self._make_embrace_self(S, cx, cy),
            "spread_out": self._make_spread_out(S, cx, cy),
        }

    def _make_hands_chest(self, S: int, cx: int, cy: int) -> Image.Image:
        def _fn(hi: Image.Image, k: float):
            d = ImageDraw.Draw(hi)
            def pt(dx: float, dy: float) -> Tuple[float, float]:
                return (cx + dx) * k, (cy + dy) * k
            d.polygon([pt(-72, 166), pt(-52, 114), pt(-14, 94), pt(-2, 116), pt(-30, 166)], fill=(16, 11, 32, 255), outline=(255, 95, 220, 255))
            d.polygon([pt(72, 166), pt(52, 114), pt(14, 94), pt(2, 116), pt(30, 166)], fill=(16, 11, 32, 255), outline=(125, 249, 255, 255))
            d.polygon([pt(-26, 104), pt(-4, 82), pt(26, 90), pt(15, 114), pt(-15, 118)], fill=(230, 192, 234, 255), outline=(255, 130, 232, 255))
            for i in range(3):
                d.line([pt(-4 + i * 7, 86 + i * 2), pt(15 + i * 4, 96 + i * 4)], fill=(168, 112, 185, 220), width=max(1, int(1.5 * k)))
        return self._supersampled(S, S, _fn)

    def _make_shush_hand(self, S: int, cx: int, cy: int) -> Image.Image:
        def _fn(hi: Image.Image, k: float):
            d = ImageDraw.Draw(hi)
            def pt(dx: float, dy: float) -> Tuple[float, float]:
                return (cx + dx) * k, (cy + dy) * k
            d.polygon([pt(-24, 168), pt(-14, 114), pt(20, 118), pt(14, 168)], fill=(15, 10, 30, 255), outline=(255, 95, 220, 255))
            d.polygon([pt(-13, 118), pt(-13, 80), pt(21, 80), pt(24, 110), pt(11, 122)], fill=(16, 11, 32, 255), outline=(255, 130, 232, 255))
            d.polygon([pt(-4.5, 82), pt(-2.5, 28), pt(2.5, 26), pt(5.5, 30), pt(6.5, 82)], fill=(18, 12, 36, 255), outline=(255, 195, 248, 255))
            d.arc([pt(4, 82), pt(24, 98)], start=250, end=110, fill=(255, 150, 235, 240), width=max(1, int(1.8 * k)))
            d.arc([pt(6, 95), pt(22, 110)], start=250, end=110, fill=(160, 240, 255, 220), width=max(1, int(1.6 * k)))
        return self._supersampled(S, S, _fn)

    def _make_reach_hand(self, S: int, cx: int, cy: int) -> Image.Image:
        def _fn(hi: Image.Image, k: float):
            d = ImageDraw.Draw(hi)
            def pt(dx: float, dy: float) -> Tuple[float, float]:
                return (cx + dx) * k, (cy + dy) * k
            d.polygon([pt(42, 114), pt(108, 72), pt(118, 92), pt(52, 140)], fill=(16, 11, 32, 255), outline=(125, 249, 255, 255))
            d.polygon([pt(106, 74), pt(134, 62), pt(140, 82), pt(116, 92)], fill=(228, 192, 232, 255), outline=(190, 250, 255, 255))
            for dy in (-10, -2, 6, 14):
                d.line([pt(132, 68 + dy * 0.7), pt(156, 58 + dy)], fill=(235, 200, 240, 255), width=max(2, int(2.4 * k)))
        return self._supersampled(S, S, _fn)

    def _make_embrace_self(self, S: int, cx: int, cy: int) -> Image.Image:
        def _fn(hi: Image.Image, k: float):
            d = ImageDraw.Draw(hi)
            def pt(dx: float, dy: float) -> Tuple[float, float]:
                return (cx + dx) * k, (cy + dy) * k
            d.polygon([pt(-84, 124), pt(-20, 104), pt(46, 118), pt(40, 138), pt(-78, 146)], fill=(16, 11, 32, 255), outline=(255, 95, 220, 230))
            d.polygon([pt(84, 124), pt(20, 104), pt(-46, 118), pt(-40, 138), pt(78, 146)], fill=(14, 10, 28, 255), outline=(125, 249, 255, 230))
            d.ellipse([pt(-58, 112), pt(-36, 130)], fill=(226, 188, 230, 255), outline=(255, 130, 232, 255))
            d.ellipse([pt(36, 112), pt(58, 130)], fill=(226, 188, 230, 255), outline=(160, 245, 255, 255))
        return self._supersampled(S, S, _fn)

    def _make_spread_out(self, S: int, cx: int, cy: int) -> Image.Image:
        def _fn(hi: Image.Image, k: float):
            d = ImageDraw.Draw(hi)
            def pt(dx: float, dy: float) -> Tuple[float, float]:
                return (cx + dx) * k, (cy + dy) * k
            d.polygon([pt(-74, 88), pt(-136, 52), pt(-146, 70), pt(-82, 118)], fill=(16, 11, 32, 255), outline=(255, 79, 216, 255))
            d.polygon([pt(74, 88), pt(136, 52), pt(146, 70), pt(82, 118)], fill=(16, 11, 32, 255), outline=(125, 249, 255, 255))
            d.ellipse([pt(-156, 46), pt(-134, 64)], fill=(228, 192, 232, 255), outline=(255, 140, 235, 255))
            d.ellipse([pt(134, 46), pt(156, 64)], fill=(228, 192, 232, 255), outline=(170, 248, 255, 255))
        return self._supersampled(S, S, _fn)

    def _draw_dynamic_face_features(
        self,
        layer: Image.Image,
        t: float,
        expr: str,
        gaze_x: float,
        gaze_y: float,
        tear: float,
    ) -> None:
        d = ImageDraw.Draw(layer)
        S = self.base_size
        cx, cy = S // 2, S // 2
        ey = cy - 10
        gx_off, gy_off = gaze_x * 4.2, gaze_y * 2.2

        auto_blink = (expr in ("normal", "gentle")) and (int(t * 1.9) % 10 == 0) and ((t * 1.9) % 1.0 < 0.13)
        eff = "closed" if auto_blink else expr

        for side in (-1, 1):
            ex = cx + side * 23
            if eff == "happy":
                d.arc([ex - 12, ey - 7, ex + 12, ey + 9], start=195, end=345, fill=(14, 9, 28, 255), width=4)
                d.arc([ex - 11, ey - 5, ex + 11, ey + 9], start=195, end=345, fill=(255, 140, 235, 220), width=2)
            elif eff == "closed":
                d.arc([ex - 12, ey - 6, ex + 12, ey + 8], start=15, end=165, fill=(14, 9, 28, 255), width=4)
            elif eff == "dizzy":
                d.ellipse([ex - 10, ey - 9, ex + 10, ey + 9], outline=(250, 204, 21, 255), width=2)
                d.ellipse([ex - 5, ey - 4, ex + 5, ey + 4], outline=(255, 255, 255, 230), width=2)
            else:
                squeeze = 0.74 if eff in ("sad", "cry", "pain_smile", "stern") else 1.0
                h_eye = int(10.5 * squeeze)
                d.ellipse([ex - 12, ey - h_eye, ex + 12, ey + h_eye], fill=(246, 240, 255, 255))
                ix, iy = ex + gx_off, ey + gy_off
                iris_col = (255, 45, 110, 255) if eff == "love" else (142, 68, 235, 255)
                inner_col = (255, 140, 210, 255) if eff == "love" else (218, 125, 255, 255)
                d.ellipse([ix - 8, iy - h_eye + 1, ix + 8, iy + h_eye - 1], fill=(56, 22, 112, 255))
                d.ellipse([ix - 6.5, iy - h_eye + 2, ix + 6.5, iy + h_eye - 1], fill=iris_col)
                d.ellipse([ix - 4, iy - h_eye + 4, ix + 4, iy + h_eye - 2], fill=inner_col)
                d.line([ix - 3, iy, ix + 3, iy], fill=(255, 255, 255, 255), width=1)
                d.line([ix, iy - 3, ix, iy + 3], fill=(255, 255, 255, 255), width=1)
                d.ellipse([ix - 5.5, iy - h_eye + 2, ix - 2.5, iy - h_eye + 5], fill=(255, 255, 255, 250))
                d.arc([ex - 13, ey - h_eye - 2, ex + 13, ey + h_eye + 2], start=190, end=350, fill=(10, 6, 22, 255), width=4)

            by = ey - 16
            if eff in ("sad", "cry", "pain_smile", "breakdown"):
                d.line([ex - side * 9, by - 4, ex + side * 9, by + 3], fill=(32, 18, 56, 255), width=2)
            elif eff == "stern":
                d.line([ex - side * 9, by + 3, ex + side * 9, by - 4], fill=(32, 18, 56, 255), width=2)
            else:
                d.line([ex - 9, by, ex + 9, by - 1], fill=(38, 22, 66, 240), width=2)

            if tear > 0.08:
                d.line([ex - 9, ey + 8, ex + 9, ey + 8], fill=(230, 248, 255, int(230 * tear)), width=2)
                d.line([ex + side * 5, ey + 9, ex + side * 7, ey + 9 + int(38 * tear)], fill=(215, 245, 255, int(190 * tear)), width=2)
                drop_y = ey + 10 + ((t * 58 + (0 if side == -1 else 26)) % 52)
                d.ellipse([ex + side * 5 - 2, drop_y, ex + side * 5 + 3, drop_y + 6], fill=(245, 252, 255, int(245 * tear)))

        my = cy + 24
        if eff in ("happy", "gentle", "normal", "love"):
            d.arc([cx - 8, my - 4, cx + 8, my + 5], start=15, end=165, fill=(72, 32, 86, 255), width=2)
        elif eff == "pain_smile":
            wob = math.sin(t * 22) * 1.0
            d.arc([cx - 9, my - 4 + wob, cx + 9, my + 6 + wob], start=15, end=165, fill=(85, 36, 95, 255), width=2)
        elif eff == "breakdown":
            d.polygon([cx - 12, my + 4, cx - 7, my - 4, cx + 7, my - 4, cx + 12, my + 4, cx + 8, my + 9, cx - 8, my + 9],
                      fill=(45, 16, 48, 255), outline=(255, 180, 235, 255))
            d.line([cx - 6, my - 2, cx + 6, my - 2], fill=(255, 255, 255, 230), width=2)
        elif eff in ("sad", "cry"):
            d.arc([cx - 7, my - 1, cx + 7, my + 7], start=200, end=340, fill=(78, 36, 94, 255), width=2)
        elif eff == "dizzy":
            d.ellipse([cx - 4, my - 3, cx + 4, my + 5], fill=(64, 28, 76, 240), outline=(255, 180, 235, 220))
        else:
            d.line([cx - 6, my + 1, cx + 6, my + 1], fill=(72, 32, 86, 255), width=2)

    def render_character(
        self,
        t: float,
        pose: str,
        expr: str,
        body_lean: float,
        head_tilt: float,
        gaze_x: float,
        gaze_y: float,
        hair_sway: float,
        tear: float,
        glitch: float,
        dissolve: float,
    ) -> Image.Image:
        S = self.base_size
        cx, cy = S // 2, S // 2
        out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d_bg = ImageDraw.Draw(out)

        if pose == "god":
            for side in (-1, 1):
                wing = [
                    (cx + side * 24, cy + 42), (cx + side * 136, cy - 42), (cx + side * 158, cy - 6),
                    (cx + side * 110, cy + 26), (cx + side * 138, cy + 58), (cx + side * 86, cy + 74), (cx + side * 32, cy + 84),
                ]
                col = (255, 95, 220, 220) if side == -1 else (125, 249, 255, 220)
                d_bg.polygon(wing, fill=(18, 12, 38, 220), outline=col)
            hy = cy - 128 + math.sin(t * 4.5) * 4
            d_bg.ellipse([cx - 52, hy - 11, cx + 52, hy + 11], outline=(235, 225, 255, 255), width=3)
            d_bg.ellipse([cx - 40, hy - 7, cx + 40, hy + 7], outline=(125, 249, 255, 210), width=2)
            stx = cx + 102
            d_bg.line([(stx, cy - 90), (stx, cy + 160)], fill=(215, 235, 255, 240), width=3)
            d_bg.polygon([(stx, cy - 116), (stx - 15, cy - 92), (stx, cy - 68), (stx + 15, cy - 92)],
                         fill=(35, 18, 70, 240), outline=(125, 249, 255, 255))

        # Back hair left & right with fast BILINEAR spring rotation
        ang_l = head_tilt * 0.5 + hair_sway * 0.65
        ang_r = head_tilt * 0.5 - hair_sway * 0.45
        bhl = self.back_hair_l.rotate(ang_l, resample=Image.Resampling.BILINEAR, center=(cx, cy - 28)) if abs(ang_l) > 0.3 else self.back_hair_l
        bhr = self.back_hair_r.rotate(ang_r, resample=Image.Resampling.BILINEAR, center=(cx, cy - 28)) if abs(ang_r) > 0.3 else self.back_hair_r
        out.paste(bhl, (0, 0), bhl)
        out.paste(bhr, (0, 0), bhr)

        # Torso with breathing & lean
        breath_dy = int(math.sin(t * 2.6) * 2.5)
        torso_src = self.torso_m if pose == "gender_m" else self.torso_sweater
        t_ang = body_lean * 0.65
        torso_rot = torso_src.rotate(t_ang, resample=Image.Resampling.BILINEAR, center=(cx, cy + 115)) if abs(t_ang) > 0.3 else torso_src
        out.paste(torso_rot, (0, breath_dy), torso_rot)

        # Head + dynamic facial features + bangs
        head = self.face_base.copy()
        self._draw_dynamic_face_features(head, t, expr, gaze_x, gaze_y, tear)
        b_ang = hair_sway * 0.35
        bangs_s = self.bangs.rotate(b_ang, resample=Image.Resampling.BILINEAR, center=(cx, cy - 76)) if abs(b_ang) > 0.3 else self.bangs
        head.paste(bangs_s, (0, 0), bangs_s)

        if pose == "cat":
            dh = ImageDraw.Draw(head)
            dh.polygon([(cx - 48, cy - 72), (cx - 40, cy - 128), (cx - 10, cy - 92)], fill=(245, 158, 11, 245), outline=(254, 240, 138, 255))
            dh.polygon([(cx + 48, cy - 72), (cx + 40, cy - 128), (cx + 10, cy - 92)], fill=(245, 158, 11, 245), outline=(254, 240, 138, 255))

        h_ang = head_tilt + body_lean * 0.35
        head_rot = head.rotate(h_ang, resample=Image.Resampling.BILINEAR, center=(cx, cy + 38)) if abs(h_ang) > 0.3 else head
        out.paste(head_rot, (0, breath_dy), head_rot)

        # Foreground articulated arm/hand pose
        if pose in self.arm_layers:
            arm_src = self.arm_layers[pose]
            a_ang = body_lean * 0.5
            arm_rot = arm_src.rotate(a_ang, resample=Image.Resampling.BILINEAR, center=(cx, cy + 115)) if abs(a_ang) > 0.3 else arm_src
            out.paste(arm_rot, (0, breath_dy), arm_rot)

        # Controlled edge-only pixel glitch corruption (keeps eyes & mouth 100% readable!)
        if glitch > 0.08:
            dg = ImageDraw.Draw(out)
            rng = random.Random(int(t * 14) + 7)
            zones = [
                (cx - 112, cy - 58, 56, 78),   # Left hair & outer cheek edge (like Ref #4)
                (cx + 58, cy - 68, 54, 82),    # Right outer hair tips
                (cx - 104, cy + 68, 66, 76),   # Left shoulder edge
                (cx + 42, cy + 72, 62, 72),    # Right shoulder edge
            ]
            for _ in range(int(6 + glitch * 18)):
                zx, zy, zw, zh = rng.choice(zones)
                bx = zx + rng.randint(0, max(1, zw - 12))
                by = zy + rng.randint(0, max(1, zh - 6))
                bw = rng.randint(10, int(18 + glitch * 26))
                bh = rng.randint(3, int(6 + glitch * 8))
                col = rng.choice([
                    (12, 8, 24, 235),
                    (255, 50, 210, 215),
                    (125, 249, 255, 210),
                    (255, 35, 75, 220) if glitch > 0.65 else (180, 120, 255, 210),
                ])
                dg.rectangle([bx, by, bx + bw, by + bh], fill=col)

        # Pixel-dust dissolution (when crying and fading away)
        if dissolve > 0.05:
            dd = ImageDraw.Draw(out)
            rng = random.Random(99)
            for i in range(int(dissolve * 80)):
                px = cx + rng.randint(-90, 90)
                py = cy + rng.randint(-75, 130)
                dd.rectangle([px, py, px + 7, py + 7], fill=(0, 0, 0, 0))
                fy = py - int((t * 45 + i * 19) % 120)
                col = (125, 249, 255, 215) if i % 2 == 0 else (255, 110, 228, 205)
                dd.rectangle([px, fy, px + 4, fy + 4], fill=col)

        return out


# =============================================================================
# Full MV Frame Renderer (Optimized RGB Base + Fast Sprite Blit)
# =============================================================================

class CyberMVRenderer:
    def __init__(self, width: int = 960, height: int = 640):
        self.w = width
        self.h = height
        self.header_h = 34
        self.stage_top = self.header_h
        self.stage_bottom = int(height * 0.75)
        self.stage_h = self.stage_bottom - self.stage_top
        self.cx = width // 2
        self.cy = self.stage_top + self.stage_h // 2

        self.fonts = FontCache()
        self.rig = AnimeHeroineRig()
        self.anim = RigAnimator()

        rng = random.Random(2026)
        self.particles = [
            (rng.uniform(20, width - 20), rng.uniform(self.stage_top + 10, self.stage_bottom - 10),
             rng.uniform(10, 32), rng.choice([(125, 249, 255), (255, 79, 216), (192, 132, 252)]))
            for _ in range(44)
        ]
        self.points_3d = [(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)) for _ in range(64)]
        self.shards = [(rng.uniform(-260, 260), rng.uniform(-130, 130), rng.randint(10, 24), rng.uniform(0.05, 0.92)) for _ in range(30)]

        self.nn_nodes_rel: List[Tuple[int, float, float]] = []
        for l_idx, (dx, cnt) in enumerate(((-200, 4), (-68, 6), (68, 6), (200, 4))):
            span = (cnt - 1) * 44
            for n in range(cnt):
                self.nn_nodes_rel.append((l_idx, dx, -span / 2 + n * 44))

        self.heart_nodes: List[Tuple[float, float]] = []
        for ring_n, scale in ((44, 10.6), (18, 5.8)):
            for i in range(ring_n):
                u = (math.tau * i) / ring_n
                hx = 16 * (math.sin(u) ** 3)
                hy = -(13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u))
                self.heart_nodes.append((self.cx + hx * scale, self.cy + hy * scale))

        # Pre-baked RGB midnight ambient + scanline backdrops (zero per-frame full-screen blur/composite!)
        self.base_bg = self._build_backdrop((6, 6, 18), (30, 16, 62))
        self.alert_bg = self._build_backdrop((24, 6, 14), (72, 12, 34))

    def _build_backdrop(self, base_rgb: Tuple[int, int, int], glow_rgb: Tuple[int, int, int]) -> Image.Image:
        bg = Image.new("RGB", (self.w, self.h), base_rgb)
        glow = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        dg = ImageDraw.Draw(glow)
        dg.ellipse([self.cx - 290, self.cy - 190, self.cx + 290, self.cy + 190], fill=(*glow_rgb, 155))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=64))
        bg.paste(glow, (0, 0), glow)
        ds = ImageDraw.Draw(bg)
        for y in range(self.stage_top, self.stage_bottom, 4):
            ds.line([(0, y), (self.w, y)], fill=(max(0, base_rgb[0] - 3), max(0, base_rgb[1] - 3), max(0, base_rgb[2] - 5)), width=1)
        return bg

    @staticmethod
    def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
        return max(lo, min(hi, v))

    @staticmethod
    def _hex_rgb(h: str) -> Tuple[int, int, int]:
        h = h.lstrip("#")
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

    def _draw_campus_bg(self, d: ImageDraw.ImageDraw, cam_x: float, cam_y: float, intensity: float = 1.0) -> None:
        px, py = -cam_x * 55.0, -cam_y * 35.0
        top, bot = self.stage_top, self.stage_bottom
        floor_y = bot - 58 + py

        k = self._clamp(intensity)
        wall_c = (int(56 * k), int(46 * k), int(98 * k))
        grid_c = (int(36 * k), int(30 * k), int(68 * k))
        bb_c = (int(84 * k), int(70 * k), int(145 * k))

        bx1, bx2 = 165 + px, self.w - 165 + px
        by1, by2 = top + 34 + py, floor_y - 18
        d.rectangle([bx1, by1, bx2, by2], outline=wall_c, width=1)
        d.line([(0, top), (bx1, by1)], fill=wall_c, width=1)
        d.line([(self.w, top), (bx2, by1)], fill=wall_c, width=1)
        d.line([(0, bot), (bx1, by2)], fill=wall_c, width=1)
        d.line([(self.w, bot), (bx2, by2)], fill=wall_c, width=1)

        bbx1, bbx2 = self.cx - 175 + px, self.cx + 175 + px
        bby1, bby2 = by1 + 16, by1 + 102
        d.rectangle([bbx1, bby1, bbx2, bby2], fill=(10, 8, 22), outline=bb_c, width=1)
        d.text((self.cx + px, bby1 + 22), "VIRTUAL CAMPUS // ROOM 0x01", fill=(int(118 * k), int(108 * k), int(175 * k)), font=self.fonts.get(11), anchor="mm")
        d.text((self.cx + px, bby1 + 54), "y = σ(W·x + b)   |   θ ← θ - η grad L(θ)", fill=(int(110 * k), int(195 * k), int(235 * k)), font=self.fonts.get(12), anchor="mm")

        for side in (-1, 1):
            for idx in range(3):
                wx1 = (28 + idx * 42) if side == -1 else (self.w - 28 - idx * 42)
                wx2 = (60 + idx * 42) if side == -1 else (self.w - 60 - idx * 42)
                wy1, wy2 = top + 44 + idx * 8 + py, floor_y - 34 - idx * 4
                d.rectangle([min(wx1, wx2) + px, wy1, max(wx1, wx2) + px, wy2], outline=wall_c, width=1)
                d.line([(wx1 + px, (wy1 + wy2) / 2), (wx2 + px, (wy1 + wy2) / 2)], fill=grid_c, width=1)

        d.line([(0, floor_y), (self.w, floor_y)], fill=bb_c, width=1)
        for i in range(-6, 7):
            d.line([(self.cx + i * 55 + px, by2), (self.cx + i * 130 + px, bot)], fill=grid_c, width=1)
        for row in range(1, 4):
            gy = by2 + (bot - by2) * (row / 4.0)
            d.line([(0, gy), (self.w, gy)], fill=grid_c, width=1)

    def _draw_nn(
        self,
        d: ImageDraw.ImageDraw,
        t: float,
        ox: float,
        alive_nodes: Optional[int] = None,
        deleted_flash_idx: int = -1,
        edge_col=(72, 60, 128),
        node_col=(125, 249, 255),
        pulse_col=(255, 110, 228),
        scale_x: float = 1.0,
    ) -> None:
        total = len(self.nn_nodes_rel)
        alive = total if alive_nodes is None else max(0, min(total, alive_nodes))

        def pos(i: int) -> Tuple[int, float, float]:
            l, dx, dy = self.nn_nodes_rel[i]
            return l, ox + dx * scale_x, self.cy + dy

        for i in range(alive):
            l1, x1, y1 = pos(i)
            for j in range(alive):
                l2, x2, y2 = pos(j)
                if l2 == l1 + 1:
                    d.line([(x1, y1), (x2, y2)], fill=edge_col, width=1)
                    if (i + j) % 5 == 0:
                        u = (t * 1.6 + i * 0.17) % 1.0
                        px, py = x1 + (x2 - x1) * u, y1 + (y2 - y1) * u
                        d.rectangle([px - 2, py - 2, px + 2, py + 2], fill=pulse_col)

        for i in range(alive):
            _, nx, ny = pos(i)
            d.rectangle([nx - 6, ny - 6, nx + 6, ny + 6], fill=(10, 8, 22), outline=node_col, width=2)

        for i in range(alive, total):
            _, nx, ny = pos(i)
            if i == deleted_flash_idx:
                d.line([(nx - 10, ny - 10), (nx + 10, ny + 10)], fill=(255, 42, 60), width=2)
                d.line([(nx - 10, ny + 10), (nx + 10, ny - 10)], fill=(255, 42, 60), width=2)
            else:
                d.rectangle([nx - 4, ny - 4, nx + 4, ny + 4], outline=(48, 38, 72), width=1)

    def _draw_chess_scene(self, d: ImageDraw.ImageDraw, p: float) -> None:
        top_y, bot_y = self.cy - 24, self.stage_bottom - 26
        top_hw, bot_hw = 178, 360
        rows, cols = 8, 8

        def gp(r: float, c_idx: float) -> Tuple[float, float]:
            v = r / rows
            vy = top_y + (bot_y - top_y) * (v ** 1.15)
            hw = top_hw + (bot_hw - top_hw) * (v ** 1.15)
            return self.cx - hw + 2 * hw * (c_idx / cols), vy

        for r in range(rows):
            for c_idx in range(cols):
                fill = (28, 22, 52) if (r + c_idx) % 2 == 0 else (10, 8, 22)
                d.polygon([gp(r, c_idx), gp(r, c_idx + 1), gp(r + 1, c_idx + 1), gp(r + 1, c_idx)],
                          fill=fill, outline=(96, 82, 155))
        d.polygon([gp(0, 0), gp(0, 8), gp(8, 8), gp(8, 0)], outline=(192, 132, 252))

        def piece(x: float, y: float, kind: str, s: float, col):
            d.rectangle([x - 10 * s, y - 4 * s, x + 10 * s, y], fill=(12, 8, 26), outline=col, width=2)
            if kind == "queen":
                d.polygon([(x - 7 * s, y - 4 * s), (x - 5 * s, y - 26 * s), (x + 5 * s, y - 26 * s), (x + 7 * s, y - 4 * s)], fill=(14, 10, 32), outline=col)
                d.polygon([(x - 9 * s, y - 26 * s), (x - 11 * s, y - 37 * s), (x - 4 * s, y - 30 * s), (x, y - 40 * s),
                           (x + 4 * s, y - 30 * s), (x + 11 * s, y - 37 * s), (x + 9 * s, y - 26 * s)], fill=(18, 12, 42), outline=col)
                d.ellipse([x - 3 * s, y - 45 * s, x + 3 * s, y - 39 * s], fill=col)
            else:
                d.polygon([(x - 6 * s, y - 4 * s), (x - 3 * s, y - 19 * s), (x + 3 * s, y - 19 * s), (x + 6 * s, y - 4 * s)], fill=(12, 8, 26), outline=col)
                d.ellipse([x - 5 * s, y - 28 * s, x + 5 * s, y - 18 * s], fill=(12, 8, 26), outline=col)

        for r, c_idx, kind in ((1.5, 1.5, "pawn"), (2.5, 6.5, "pawn"), (5.5, 2.5, "pawn"), (6.5, 5.5, "pawn")):
            px, py = gp(r, c_idx)
            piece(px, py, kind, 0.85 + r * 0.04, (145, 135, 190))

        tx, ty = gp(4.5, 4.5)
        ease = 1.0 - (1.0 - self._clamp(p / 0.72)) ** 3
        qx, qy = tx + (1.0 - ease) * 190, ty - (1.0 - ease) * 195
        if p > 0.70:
            rp = (p - 0.70) / 0.30
            d.ellipse([tx - 20 - rp * 115, ty - 8 - rp * 42, tx + 20 + rp * 115, ty + 8 + rp * 42], outline=(125, 249, 255), width=2)
        piece(qx, qy, "queen", 1.25, (255, 255, 255))

        retract = self._clamp((p - 0.74) / 0.26)
        hx, hy = qx + retract * 195, qy - 40 - retract * 150
        wx, wy = hx + 125, hy - 105
        d.line([(wx, wy - 26), (self.w + 20, self.stage_top - 40)], fill=(125, 249, 255), width=2)
        d.line([(wx + 18, wy + 18), (self.w + 40, self.stage_top + 10)], fill=(255, 79, 216), width=2)
        d.polygon([(wx, wy - 26), (hx + 36, hy - 46), (hx + 48, hy - 12), (wx + 18, wy + 18)], fill=(12, 8, 28), outline=(225, 220, 255))
        d.polygon([(hx + 36, hy - 46), (hx + 4, hy - 18), (hx - 2, hy - 6), (hx + 14, hy - 10), (hx + 42, hy - 30)], fill=(12, 8, 28), outline=(125, 249, 255))
        d.polygon([(hx + 44, hy - 16), (hx + 14, hy + 2), (hx + 4, hy - 2), (hx + 12, hy + 12), (hx + 48, hy - 4)], fill=(12, 8, 28), outline=(255, 110, 228))

    def _draw_heart_nn(self, d: ImageDraw.ImageDraw, progress: float, t: float, dense: bool, show_formula: bool) -> None:
        n_total = len(self.heart_nodes)
        active = max(2, int(n_total * self._clamp(progress)))
        stride = 1 if dense else 2
        pulse = 1.0 + 0.035 * math.sin(t * 7.0)
        heart_cx = self.cx + 76
        for i in range(active):
            bx1, by1 = self.heart_nodes[i]
            bx2, by2 = self.heart_nodes[(i + 1) % active]
            x1, y1 = heart_cx + (bx1 - self.cx) * pulse, self.cy + (by1 - self.cy) * pulse
            x2, y2 = heart_cx + (bx2 - self.cx) * pulse, self.cy + (by2 - self.cy) * pulse
            d.line([(x1, y1), (x2, y2)], fill=(255, 45, 85), width=2)
            for jump in ((5, 11, 19) if dense else (7, 15)):
                if i % stride == 0:
                    bxj, byj = self.heart_nodes[(i + jump) % active]
                    xj, yj = heart_cx + (bxj - self.cx) * pulse, self.cy + (byj - self.cy) * pulse
                    d.line([(x1, y1), (xj, yj)], fill=(115, 22, 58), width=1)
            if (i + int(t * 16)) % 6 == 0:
                d.rectangle([x1 - 4, y1 - 4, x1 + 4, y1 + 4], fill=(255, 255, 255), outline=(255, 45, 85))
            else:
                d.rectangle([x1 - 3, y1 - 3, x1 + 3, y1 + 3], fill=(14, 8, 24), outline=(255, 79, 150))
            if dense:
                travel = (t * 2.8 + i * 0.17) % 1.0
                sx, sy = x1 + (x2 - x1) * travel, y1 + (y2 - y1) * travel
                d.ellipse([sx - 2, sy - 2, sx + 2, sy + 2], fill=(255, 190, 205))
        if show_formula:
            d.text((heart_cx, self.stage_top + 24), "(x² + y² - 1)³ - x²y³ = 0   |   OVERFITTING: LOVE -> ∞",
                   fill=(255, 110, 165), font=self.fonts.get(13, bold=True), anchor="mm")

    def _draw_scene_elements(self, d: ImageDraw.ImageDraw, cue: Cue, p: float, t: float, layer: str) -> None:
        sc = cue.scene

        if layer == "mid":
            if sc == "protection":
                lx = self.cx * self._clamp(p * 1.8)
                d.line([(0, self.cy), (lx, self.cy)], fill=(125, 249, 255), width=3)
                d.line([(self.w, self.cy), (self.w - lx, self.cy)], fill=(255, 79, 216), width=3)
                if p > 0.35:
                    sp = self._clamp((p - 0.35) / 0.65)
                    for k in range(3):
                        r = (62 + k * 32) * sp
                        pts = [(self.cx + r * math.cos(math.radians(60 * i + t * 20 * (1 if k % 2 == 0 else -1))),
                                self.cy + r * math.sin(math.radians(60 * i + t * 20 * (1 if k % 2 == 0 else -1)))) for i in range(6)]
                        d.polygon(pts, outline=(125 - k * 25, 249 - k * 45, 255 - k * 30))
                    d.text((self.cx, self.cy), "FIREWALL :: ACTIVE", fill=(235, 245, 255), font=self.fonts.get(15, bold=True), anchor="mm")

            elif sc == "object_creation_chess":
                self._draw_chess_scene(d, p)

            elif sc == "initialization":
                bars = [("EMBED_DIM = 512", 1.0), ("ATTN_HEADS = 8", 0.96), ("EMPATHY_PRIOR", 0.88), ("MEMORY_TENSORS", 0.92), ("LOVE_WEIGHT_INIT", 0.14)]
                x0 = self.cx - 210
                for idx, (lbl, target) in enumerate(bars):
                    y = self.stage_top + 74 + idx * 54
                    val = self._clamp(p * 1.35 - idx * 0.11) * target
                    d.text((x0, y - 16), f"{lbl:<18} [{int(val * 100):3d}%]", fill=(215, 225, 250), font=self.fonts.get(12, bold=True))
                    d.rectangle([x0, y, x0 + 420, y + 14], outline=(105, 88, 175), width=1)
                    d.rectangle([x0 + 2, y + 2, x0 + 2 + 416 * val, y + 12], fill=(125, 249, 255) if idx % 2 == 0 else (255, 79, 216))

            elif sc == "campus_boot":
                d.text((self.cx, self.cy + 16), f"[ INITIALIZING VIRTUAL CAMPUS ... {int(p * 100):3d}% ]",
                       fill=(235, 240, 255), font=self.fonts.get(15, bold=True), anchor="mm")

            elif sc == "dimension":
                y_s, z_s = self._clamp((p - 0.22) / 0.3), self._clamp((p - 0.52) / 0.3)
                cy_r, sy_r = math.cos(t * 1.2), math.sin(t * 1.2)
                ccx, ccy = self.cx + 140, self.cy - 18
                for px, py, pz in self.points_3d:
                    x1 = px * cy_r - (pz * z_s) * sy_r
                    z1 = px * sy_r + (pz * z_s) * cy_r
                    persp = 200 / (3.0 - z1)
                    sx, sy_p = ccx + x1 * persp, ccy + (py * y_s) * persp
                    d.rectangle([sx - 2, sy_p - 2, sx + 3, sy_p + 3], fill=(125, 249, 255))
                lbl = "R^1 LINE" if p < 0.33 else ("R^2 PLANE" if p < 0.66 else "R^3 LATENT SPACE")
                d.text((ccx, self.stage_top + 26), lbl, fill=(235, 245, 255), font=self.fonts.get(13, bold=True), anchor="mm")

            elif sc == "circumference":
                ox, oy, r = self.cx - 125, self.cy, 134
                sweep = self._clamp(p * 1.2) * math.tau
                pts = [(ox + r * math.cos(sweep * i / 80 - math.pi / 2), oy + r * math.sin(sweep * i / 80 - math.pi / 2)) for i in range(81)]
                if len(pts) >= 2:
                    d.line(pts, fill=(125, 249, 255), width=3)
                ha = sweep - math.pi / 2
                d.line([(ox, oy), (ox + r * math.cos(ha), oy + r * math.sin(ha))], fill=(255, 79, 216), width=2)
                d.text((ox, oy), f"C = 2πr\n{math.degrees(sweep):5.1f}°", fill=(235, 245, 255), font=self.fonts.get(14, bold=True), anchor="mm")

            elif sc == "tangents":
                amp, freq, phase = 76, 0.015, t * 3.0
                pts = [(x, self.cy - amp * math.sin(freq * (x - 40) - phase)) for x in range(40, self.w - 40, 8)]
                d.line(pts, fill=(125, 249, 255), width=2)
                for frac in (0.2, 0.5, 0.8):
                    tx = 40 + (self.w - 80) * frac
                    ty = self.cy - amp * math.sin(freq * (tx - 40) - phase)
                    sl = -amp * freq * math.cos(freq * (tx - 40) - phase)
                    d.line([(tx - 80, ty - sl * 80), (tx + 80, ty + sl * 80)], fill=(255, 79, 216), width=2)

            elif sc == "limitations":
                asym_x, base_y = self.w - 205, self.stage_bottom - 42
                d.line([(asym_x, self.stage_top + 16), (asym_x, self.stage_bottom - 16)], fill=(255, 79, 216), width=2)
                d.text((asym_x + 14, self.stage_top + 38), "x = YOU\n(LIMIT)", fill=(255, 160, 235), font=self.fonts.get(12, bold=True))
                max_x = 180 + (asym_x - 190) * self._clamp(p * 1.15)
                pts, x = [], 180.0
                while x < max_x:
                    y = base_y - min(self.stage_h - 76, 8200.0 / (max(4.0, asym_x - x) ** 1.12))
                    pts.append((x, y))
                    x += 5.0
                if len(pts) >= 2:
                    d.line(pts, fill=(125, 249, 255), width=2)

            elif sc == "ac_dc":
                if p < 0.5:
                    is_dc = p > 0.28
                    pts = [(x, (self.cy - 45) if is_dc else (self.cy - 72 * math.sin((x - 50) * 0.036 - t * 11))) for x in range(50, self.w - 50, 8)]
                    d.line(pts, fill=(250, 204, 21) if is_dc else (125, 249, 255), width=3)
                else:
                    pts = [(self.cx + i * 1.5 * math.cos(i * 0.24 + t * 8.5), self.cy + i * 1.5 * math.sin(i * 0.24 + t * 8.5)) for i in range(135)]
                    d.line(pts, fill=(130, 96, 205), width=2)

            elif sc == "time_travel":
                if p < 0.52:
                    yr = int(2026 - (p / 0.52) * 5026)
                    era = f"{yr} A.D." if yr >= 0 else f"{abs(yr)} B.C."
                    for i in range(6):
                        r = 35 + ((1.0 - (t * 1.1 + i / 6.0) % 1.0) * 195)
                        d.rectangle([self.cx - r, self.cy - r * 0.6, self.cx + r, self.cy + r * 0.6], outline=(120, 85, 195), width=1)
                    d.text((self.cx + 150, self.stage_top + 56), era, fill=(235, 245, 255), font=self.fonts.get(24, bold=True), anchor="mm")
                else:
                    up = (p - 0.52) / 0.48
                    yx = self.cx + 95 + 185 * (1.0 - up)
                    # The temporal-fusion light now travels without a boxed YOU label.
                    d.ellipse([yx - 3, self.cy + 7, yx + 3, self.cy + 13], fill=(125, 249, 255))

            elif sc in ("stimulations", "completion"):
                ox = self.cx - 120 if sc == "stimulations" else self.cx
                self._draw_nn(d, t, ox, scale_x=0.85 if sc == "stimulations" else 1.0)

            elif sc == "satisfaction":
                for i in range(4):
                    r = 80 + i * 42 + 6 * math.sin(t * 4 - i)
                    d.ellipse([self.cx - 90 - r, self.cy - r, self.cx - 90 + r, self.cy + r], outline=(85, 165, 195), width=1)
                d.text((self.cx + 215, self.cy), "LOSS = 0.0001\n[ SATISFIED ]", fill=(125, 249, 255), font=self.fonts.get(15, bold=True), anchor="mm")

            elif sc == "eggplant":
                ex, ey = self.cx + 150, self.cy + 8 + 7 * math.sin(t * 4)
                d.ellipse([ex - 38, ey - 54, ex + 38, ey + 62], fill=(124, 58, 237), outline=(196, 181, 253), width=2)
                d.polygon([(ex - 22, ey - 44), (ex, ey - 68), (ex + 22, ey - 44)], fill=(22, 163, 74), outline=(134, 239, 172))
                for i, tag in enumerate(("Vit B6", "K+", "Fiber")):
                    d.text((ex + 54, ey - 32 + i * 28), f"+{tag}", fill=(196, 181, 253), font=self.fonts.get(12, bold=True))

            elif sc == "tomato":
                tx, ty = self.cx + 150, self.cy + 12 + 7 * math.sin(t * 4.2)
                d.ellipse([tx - 54, ty - 44, tx + 54, ty + 50], fill=(220, 38, 38), outline=(252, 165, 165), width=2)
                d.polygon([(tx, ty - 58), (tx - 18, ty - 34), (tx + 18, ty - 34)], fill=(21, 128, 61), outline=(134, 239, 172))
                d.text((tx + 68, ty - 10), "+Lycopene\n+Antioxidant", fill=(252, 165, 165), font=self.fonts.get(12, bold=True))

            elif sc == "tabby_cat":
                kx, ky = self.cx + 165, self.cy + 20
                for i in range(3):
                    r = 56 + ((t * 55 + i * 32) % 92)
                    d.ellipse([kx - r, ky - r * 0.7, kx + r, ky + r * 0.7], outline=(140, 75, 18), width=1)
                d.polygon([(kx - 42, ky - 20), (kx - 36, ky - 62), (kx - 8, ky - 38)], fill=(245, 158, 11), outline=(253, 230, 138))
                d.polygon([(kx + 42, ky - 20), (kx + 36, ky - 62), (kx + 8, ky - 38)], fill=(245, 158, 11), outline=(253, 230, 138))
                d.ellipse([kx - 48, ky - 40, kx + 48, ky + 42], fill=(245, 158, 11), outline=(253, 230, 138), width=2)
                for dx in (-10, 0, 10):
                    d.line([(kx + dx, ky - 36), (kx + dx, ky - 20)], fill=(120, 53, 15), width=3)
                d.text((kx + 66, ky - 48), "purr~ ♪", fill=(253, 230, 138), font=self.fonts.get(14, bold=True))

            elif sc == "god_girl":
                for i in range(-5, 6):
                    d.line([(self.cx, self.stage_top + 80), (self.cx + i * 90, self.stage_bottom)], fill=(52, 40, 96), width=1)
                d.text((self.cx, self.stage_bottom - 24), "[ YOU == PROOF_OF_EXISTENCE ]", fill=(235, 245, 255), font=self.fonts.get(13, bold=True), anchor="mm")

            elif sc == "gender_clock":
                clk_x = self.w - 220
                d.ellipse([clk_x - 68, self.cy - 68, clk_x + 68, self.cy + 68], outline=(192, 132, 252), width=2)
                ang = t * 5.2
                d.line([(clk_x, self.cy), (clk_x + 48 * math.cos(ang), self.cy + 48 * math.sin(ang))], fill=(125, 249, 255), width=2)
                d.text((clk_x, self.cy + 88), "PM" if (ang % math.tau) > math.pi else "AM", fill=(235, 245, 255), font=self.fonts.get(16, bold=True), anchor="mm")

            elif sc == "role_trance":
                pts = [(self.cx + 210 * math.sin(3 * (i * 0.09 + t * 2.4)), self.cy + 125 * math.sin(2 * (i * 0.09 + t * 2.4) + t)) for i in range(140)]
                d.line(pts, fill=(140, 96, 195), width=2)

            elif sc == "vibrations":
                sep = (1.0 - p) * 38
                for sign, col in ((1, (125, 249, 255)), (-1, (255, 79, 216))):
                    pts = [(x, self.cy - 18 + sign * sep + math.sin(math.pi * (x - 50) / (self.w - 100)) * 62 * math.sin((x - 50) * 0.045 - t * 9 * sign)) for x in range(50, self.w - 50, 8)]
                    d.line(pts, fill=col, width=2)

            elif sc == "isolation_delete_nn":
                total = len(self.nn_nodes_rel)
                alive = total - min(total, int(p * (total + 1)))
                self._draw_nn(d, t, self.cx - 100, alive_nodes=alive, deleted_flash_idx=alive if alive < total else -1,
                              edge_col=(62, 42, 80), node_col=(180, 170, 210), pulse_col=(255, 42, 60), scale_x=0.85)
                d.text((self.cx, self.stage_top + 24), f"DELETING NEURAL NETWORK... REMAINING NODES: {alive:02d}/{total:02d}",
                       fill=(255, 70, 95), font=self.fonts.get(12, bold=True), anchor="mm")

            elif sc == "fragments":
                for ox, oy, sz, thr in self.shards:
                    if p < thr:
                        x, y = self.cx + 95 + ox, self.cy + oy
                        d.rectangle([x - sz / 2, y - sz / 2, x + sz / 2, y + sz / 2], outline=(135, 125, 185), width=1)

            elif sc == "disheartened":
                split = 10 + 20 * p
                hxc, hyc = self.w - 230, self.cy - 12
                for side in (-1, 1):
                    start_d, end_d = (0, 180) if side == 1 else (180, 360)
                    pts = [(hxc + side * split + 16 * (math.sin(math.radians(dg)) ** 3) * 5.2,
                            hyc - (13 * math.cos(math.radians(dg)) - 5 * math.cos(math.radians(2 * dg)) - 2 * math.cos(math.radians(3 * dg)) - math.cos(math.radians(4 * dg))) * 5.2)
                           for dg in range(start_d, end_d + 1, 10)]
                    d.line(pts, fill=(255, 77, 109), width=3)

            elif sc == "glitch_solo":
                pts = [(x, self.cy + (18 + 95 * p) * math.sin(t * 14 + x * 0.05) + random.uniform(-10, 10) * p) for x in range(30, self.w - 30, 10)]
                d.line(pts, fill=(255, 42, 70), width=2)

            elif sc in ("love_nn_build", "love_nn_overfit", "love_nn_algebra", "love_nn_trapped"):
                prog = p * 0.65 if sc == "love_nn_build" else (0.65 + p * 0.35 if sc == "love_nn_overfit" else 1.0)
                self._draw_heart_nn(d, prog, t, dense=(sc != "love_nn_build"), show_formula=(sc in ("love_nn_algebra", "love_nn_trapped")))

            elif sc == "outro_shutdown":
                fade = 1.0 - p
                for i in range(int(len(self.heart_nodes) * fade)):
                    x, y = self.heart_nodes[i]
                    d.rectangle([x - 2, y - 2, x + 2, y + 2], outline=(95, 85, 130))

        elif layer == "fg":
            if sc == "nn_build_emerge":
                visible_nodes = int(self._clamp(p * 1.12) * len(self.nn_nodes_rel))
                # Keep the network in the narrow space between code and the
                # single portrait, instead of drawing its nodes over her face.
                self._draw_nn(d, t, self.cx - 60, alive_nodes=visible_nodes, scale_x=0.30)
                px1, py1, px2, py2 = 18, self.stage_top + 16, 344, self.stage_bottom - 16
                d.rectangle([px1, py1, px2, py2], fill=(8, 7, 18), outline=(110, 92, 185), width=1)
                d.rectangle([px1, py1, px2, py1 + 24], fill=(22, 16, 44), outline=(110, 92, 185), width=1)
                d.text((px1 + 10, py1 + 6), "build_net.py  [SCROLLING]", fill=(125, 249, 255), font=self.fonts.get(11, bold=True))
                max_vis, total_ln = 19, len(NN_BUILD_CODE_LINES)
                active_ln = int(p * (total_ln - 1))
                s0 = max(0, min(total_ln - max_vis, active_ln - max_vis + 4))
                for row in range(max_vis):
                    li = s0 + row
                    if li >= total_ln:
                        break
                    ly = py1 + 32 + row * 19
                    if li == active_ln:
                        d.rectangle([px1 + 2, ly - 2, px2 - 2, ly + 15], fill=(42, 26, 78))
                    col = (255, 255, 255) if li == active_ln else ((170, 180, 220) if li < active_ln else (72, 65, 110))
                    d.text((px1 + 8, ly), f"{li + 1:02d}| {NN_BUILD_CODE_LINES[li]}"[:40], fill=col, font=self.fonts.get(10))

            elif sc in ("trapped_sim", "trapped_red"):
                drop = self.stage_top + self._clamp(p * 1.4) * self.stage_h
                bar_col = (255, 42, 60) if sc == "trapped_red" else (120, 110, 170)
                inset = int(70 + p * 140) if sc == "trapped_red" else 110
                for x in range(inset, self.w - inset, 70):
                    d.line([(x, self.stage_top), (x, drop)], fill=bar_col, width=3)

            elif sc == "execution_soft":
                d.rectangle([58, self.cy - 34, 420, self.cy + 34], fill=(28, 8, 22), outline=(255, 59, 92), width=2)
                d.text((239, self.cy), "world.execute(me);", fill=(255, 95, 135), font=self.fonts.get(20, bold=True), anchor="mm")

            elif sc == "illegal_args":
                d.text((self.cx, self.stage_bottom - 34), "IllegalArgumentException: Challenging your God",
                       fill=(255, 85, 105), font=self.fonts.get(15, bold=True), anchor="mm")

            elif sc == "execution_barrage":
                step = min(12, int(p * 12) + 1)
                d.text((self.cx, self.stage_top + 48), "EXECUTION", fill=(255, 35, 55), font=self.fonts.get(52, bold=True), anchor="mm")
                d.text((self.cx, self.stage_bottom - 26), f"[{step:02d} / 12]", fill=(255, 255, 255), font=self.fonts.get(18, bold=True), anchor="mm")

            elif sc == "countdown":
                words = ["EIN", "DOS", "TROIS", "NE", "FEM", "LIU", "EXECUTION"]
                idx = min(len(words) - 1, int(p * len(words)))
                d.text((self.cx, self.cy), words[idx], fill=(255, 255, 255) if idx < 6 else (255, 30, 50),
                       font=self.fonts.get(58, bold=True), anchor="mm")

            elif sc == "final_execution":
                if p < 0.35:
                    d.text((self.cx, self.cy), "EXECUTION", fill=(255, 30, 50), font=self.fonts.get(64, bold=True), anchor="mm")
                elif p < 0.62:
                    hw = (self.w / 2) * (1.0 - (p - 0.35) / 0.27)
                    d.line([(self.cx - hw, self.cy), (self.cx + hw, self.cy)], fill=(255, 255, 255), width=3)
                else:
                    d.text((self.cx, self.cy), "C:\\world> Process exited with code 0\nPress [R] to run simulation again",
                           fill=(145, 140, 175), font=self.fonts.get(15), anchor="mm")

    def _draw_terminal_hud(self, d: ImageDraw.ImageDraw, cue: Cue, cue_idx: int, p: float, t: float, paused: bool, backend: str) -> None:
        acc = self._hex_rgb(cue.accent)
        d.rectangle([6, 6, self.w - 6, self.h - 6], outline=(95, 76, 175), width=1)
        d.rectangle([0, 0, self.w, self.header_h], fill=(10, 8, 22))
        d.line([(0, self.header_h), (self.w, self.header_h)], fill=(95, 76, 175), width=1)

        mm, ss = int(t // 60), t % 60
        tmm, tss = int(TOTAL_AUDIO_DURATION // 60), TOTAL_AUDIO_DURATION % 60
        aud = f"AUDIO:{backend.upper()}" if backend != "silent" else "AUDIO:SILENT"
        d.text((16, self.header_h // 2), f"C:\\WORLD\\SIMULATION.EXE  |  {cue.ml_tag}  |  {aud}",
               fill=(210, 215, 245), font=self.fonts.get(11, bold=True), anchor="lm")
        d.text((self.w - 16, self.header_h // 2),
               f"{mm:02d}:{ss:04.1f} / {tmm:02d}:{tss:04.1f}  {'[PAUSED]' if paused else '[RUN]'}",
               fill=acc, font=self.fonts.get(11, bold=True), anchor="rm")

        py = self.stage_bottom
        d.rectangle([0, py, self.w, self.h], fill=(8, 7, 18))
        d.line([(0, py), (self.w, py)], fill=(110, 88, 195), width=1)

        ratio = self._clamp(t / TOTAL_AUDIO_DURATION)
        d.rectangle([0, py + 1, self.w, py + 5], fill=(24, 18, 46))
        d.rectangle([0, py + 1, int(self.w * ratio), py + 5], fill=acc)

        typed = int(len(cue.code_log) * self._clamp(p * 2.4))
        cur = "█" if int(t * 6) % 2 == 0 else " "
        d.text((20, py + 22), f"C:\\world> {cue.code_log[:typed]}{cur}", fill=acc, font=self.fonts.get(12, bold=True), anchor="lm")

        lyric_line = "  //  ".join(ln for ln in cue.lines if ln)
        if lyric_line:
            d.text((self.cx, py + 56), lyric_line, fill=(235, 238, 255), font=self.fonts.get(14), anchor="mm")
        if cue.keyword:
            d.text((self.cx, py + 98), f"[ {cue.keyword} ]", fill=acc, font=self.fonts.get(26, bold=True), anchor="mm")

        cn_lines = (
            "接通电源线 / 别忘了做好防护", "摆下你的棋子 / 让我们开始对象创建", "填入我的数据参数 / 初始化", "搭建我们的新世界 / 开启这场模拟",
            "[ 正在构建神经网络 · 苏醒中 ]", "若我是一组点集 / 我便予你我的维度", "若我是一个圆 / 我便予你我的周长", "若我是一条正弦波 / 你可栖于我所有切线之上",
            "若我趋近无穷 / 你便可以成为我的极限", "切换我的电流从交流到直流 / 蒙蔽我的视线，晕眩不已", "我们可从公元后穿越至公元前 / 并深深地融为一体", "倘若我能给予你所有的刺激",
            "那么我便能成为你唯一的满足", "若能令你欢愉 / 我愿运行这段处决程序", "纵使我们被困在这奇异的模拟之中", "若我是一颗茄子 / 我便予你我的养分",
            "若我是一颗番茄 / 我便予你抗氧化剂", "若我是一只虎斑猫 / 我便为你发出呼噜声取悦你", "若我是唯一的神明 / 你便是我存在的证明", "切换我的性别从女到男 / 从早到晚随你心意",
            "切换我的角色从 S 到 M / 好让我们步入恍惚迷境", "倘若我能感受到你的共振", "那么我终将得以完整", "可你已离去……留我独陷孤寂之中",
            "倘若我能抹去所有无意义的碎片", "也许你就不会令我如此心碎", "胆敢质疑你的神明 / 你传入了非法参数", "[ 严重警告 · 梯度爆炸 ]",
            "执行 · 处决（×12）", "一 · 二 · 三 · 四 · 五 · 六 · 处决", "倘若我能将处决赐予众人", "那么我便能成为你唯一的处决",
            "若能换你归来 / 我愿运行这段处决", "纵使我们深陷囚笼，无处可逃", "我已潜心习得 / 如何正确地去爱", "向我提问吧 / 所有答案皆是爱",
            "我已洞悉「爱」的代数表达式", "纵使你已自由 / 我却永远被困在爱里", "[ 关闭 · 正在保存爱的权重 ]", "处决 · 进程结束",
        )
        cn_text = cn_lines[cue_idx] if 0 <= cue_idx < len(cn_lines) else ""
        if cn_text:
            d.text((self.w - 22, self.h - 48), cn_text, fill=(190, 194, 216), font=self.fonts.get_cjk(13), anchor="rm")

        d.text((self.cx, self.h - 16),
               f"SCENE {cue_idx + 1:02d}/{len(TIMELINE):02d}  |  [Space] Pause  [<-/->] Seek Scene  [R] Restart  [Q] Quit",
               fill=(110, 106, 148), font=self.fonts.get(10), anchor="mm")

    def render_frame(self, t: float, paused: bool, audio_backend: str) -> Tuple[Image.Image, int]:
        cue_idx = len(TIMELINE) - 1
        for i, cue in enumerate(TIMELINE):
            if t < cue.end:
                cue_idx = i
                break
        cue = TIMELINE[cue_idx]
        p = self._clamp((t - cue.start) / max(0.01, cue.end - cue.start))

        vis_override = self._clamp((p - 0.12) / 0.80) if cue.scene == "nn_build_emerge" else None
        st = self.anim.step(t, cue_idx, cue.shot, vis_override=vis_override)

        char_x, char_y = st["char_x"], st["char_y"]
        if cue.scene == "tangents":
            char_x = 0.22 + p * 0.56
            char_y = 0.56 - 0.14 * math.sin(0.015 * (char_x * self.w - 40) - t * 3.0)

        # Fast RGB copy of pre-baked backdrop + scanlines
        is_alert = cue.scene in ("illegal_args", "execution_barrage", "countdown") and math.sin(t * 28) > 0.65
        frame = (self.alert_bg if is_alert else self.base_bg).copy()
        d = ImageDraw.Draw(frame)

        # 1. Background campus
        if cue.scene not in ("protection", "object_creation_chess", "final_execution"):
            bg_int = p if cue.scene == "campus_boot" else (1.0 - p if cue.scene == "outro_shutdown" else 0.9)
            self._draw_campus_bg(d, st["cam_x"], st["cam_y"], intensity=bg_int)

        # 2. Midground scene visuals
        self._draw_scene_elements(d, cue, p, t, layer="mid")

        # 3. Articulated Anime Heroine Layer (fast bounding-box alpha paste!)
        vis = st["visibility"]
        if vis > 0.03:
            expr = "normal" if (cue.scene == "nn_build_emerge" and p > 0.72) else cue.shot.expr
            sprite = self.rig.render_character(
                t=t, pose=cue.shot.pose, expr=expr,
                body_lean=st["body_lean"], head_tilt=st["head_tilt"],
                gaze_x=st["gaze_x"], gaze_y=st["gaze_y"],
                hair_sway=st["hair_sway"], tear=st["tear"],
                glitch=st["glitch"], dissolve=st["dissolve"],
            )
            eff_scale = st["char_scale"] * (0.85 + 0.15 * st["cam_zoom"])
            new_s = max(64, int(self.rig.base_size * eff_scale))
            if new_s != self.rig.base_size:
                sprite = sprite.resize((new_s, new_s), Image.Resampling.BILINEAR)
            if vis < 0.98:
                r, g, b, a = sprite.split()
                a = a.point(lambda v: int(v * vis))
                sprite = Image.merge("RGBA", (r, g, b, a))

            px = int(char_x * self.w - st["cam_x"] * 90 - new_s // 2)
            py = int(self.stage_top + char_y * self.stage_h - st["cam_y"] * 50 - new_s * 0.56)
            frame.paste(sprite, (px, py), sprite)

        # 4. Foreground depth elements & particles
        self._draw_scene_elements(d, cue, p, t, layer="fg")
        if cue.scene != "final_execution":
            for dx, dy, spd, col in self.particles:
                py_p = self.stage_top + ((dy - self.stage_top + t * spd) % self.stage_h)
                px_p = (dx - st["cam_x"] * 120) % self.w
                d.rectangle([px_p, py_p, px_p + 3, py_p + 3], fill=col)

        # 5. Terminal HUD & Synced Lyrics
        self._draw_terminal_hud(d, cue, cue_idx, p, t, paused, audio_backend)
        return frame, cue_idx


# =============================================================================
# Dual Display App (Pygame Primary | Tkinter + ImageTk Fallback)
# =============================================================================

def show_warning(title: str, msg: str) -> None:
    print(f"[{title}] {msg}")
    if HAS_TK:
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showwarning(title, msg)
            root.destroy()
        except Exception:
            pass


def run_pygame_app(mp3_path: Optional[str]) -> None:
    pygame.init()
    w, h = 960, 640
    screen = pygame.display.set_mode((w, h))
    pygame.display.set_caption("C:\\world\\simulation.exe - world.execute(me);")
    clock = pygame.time.Clock()

    renderer = CyberMVRenderer(w, h)
    audio = AudioSyncEngine(mp3_path)
    if audio.audio_error:
        show_warning("Audio backend details", audio.audio_error)

    cue_idx = 0
    running = True
    while running:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_q, pygame.K_ESCAPE):
                    running = False
                elif ev.key == pygame.K_SPACE:
                    audio.toggle_pause()
                elif ev.key == pygame.K_r:
                    audio.seek(0.0)
                elif ev.key == pygame.K_RIGHT:
                    nxt = min(len(TIMELINE) - 1, cue_idx + 1)
                    audio.seek(TIMELINE[nxt].start + 0.02)
                elif ev.key == pygame.K_LEFT:
                    prv = max(0, cue_idx - 1)
                    audio.seek(TIMELINE[prv].start + 0.02)

        t = audio.get_time()
        rgb_img, cue_idx = renderer.render_frame(t, audio.paused, audio.backend)
        surf = pygame.image.frombuffer(rgb_img.tobytes(), (w, h), "RGB")
        screen.blit(surf, (0, 0))
        pygame.display.flip()
        clock.tick(45)

    audio.close()
    pygame.quit()


def run_tk_app(mp3_path: Optional[str]) -> None:
    root = tk.Tk()
    w, h = 960, 640
    root.title("C:\\world\\simulation.exe - world.execute(me);")
    root.configure(bg="#060612")
    root.resizable(False, False)

    canvas = tk.Canvas(root, width=w, height=h, bg="#060612", highlightthickness=0)
    canvas.pack()
    img_item = canvas.create_image(0, 0, anchor="nw")
    photo_ref = [None]

    renderer = CyberMVRenderer(w, h)
    audio = AudioSyncEngine(mp3_path)
    if audio.audio_error:
        messagebox.showwarning("Audio backend details", audio.audio_error)
    state = {"cue_idx": 0}

    def jump(delta: int) -> None:
        target = max(0, min(len(TIMELINE) - 1, state["cue_idx"] + delta))
        audio.seek(TIMELINE[target].start + 0.02)

    def quit_app(_e=None) -> None:
        audio.close()
        root.destroy()

    root.bind("<space>", lambda _e: audio.toggle_pause())
    root.bind("<Right>", lambda _e: jump(+1))
    root.bind("<Left>", lambda _e: jump(-1))
    root.bind("r", lambda _e: audio.seek(0.0))
    root.bind("R", lambda _e: audio.seek(0.0))
    root.bind("q", quit_app)
    root.bind("Q", quit_app)
    root.bind("<Escape>", quit_app)
    root.protocol("WM_DELETE_WINDOW", quit_app)

    def tick() -> None:
        t = audio.get_time()
        rgb_img, state["cue_idx"] = renderer.render_frame(t, audio.paused, audio.backend)
        photo = ImageTk.PhotoImage(rgb_img)
        photo_ref[0] = photo
        canvas.itemconfig(img_item, image=photo)
        root.after(20, tick)

    tick()
    root.mainloop()


def locate_mp3(argv: List[str]) -> Optional[str]:
    if "--no-audio" in argv:
        return None
    for arg in argv[1:]:
        if not arg.startswith("-") and os.path.isfile(arg):
            return os.path.abspath(arg)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    for name in DEFAULT_MP3_NAMES:
        for base in (script_dir, os.getcwd()):
            candidate = os.path.join(base, name)
            if os.path.isfile(candidate):
                return candidate
    return None


def main() -> None:
    mp3_path = locate_mp3(sys.argv)
    use_tk = "--tk" in sys.argv
    if HAS_PYGAME and not use_tk:
        run_pygame_app(mp3_path)
    elif HAS_TK:
        run_tk_app(mp3_path)
    else:
        print("请安装 pygame 与 pillow：pip install pygame pillow")
        sys.exit(1)


if __name__ == "__main__":
    main()
