#!/usr/bin/env python3
"""
world.execute(me); — CMD Pixel-Line AI Training & Virtual Campus Animation
==========================================================================
Audio-synced to: world.execute(me);-Mili.mp3 (place in the same folder as this script)

Audio backends (auto-detected):
  1. pygame.mixer (optional: `pip install pygame` — smoothest seeking & sync)
  2. Windows built-in winmm.dll MCI (zero external dependencies on Windows!)
  3. Silent internal clock fallback (if MP3 not found or unsupported OS)

Controls:
  Space       : Pause / Resume (audio + animation)
  Left / Right: Jump to Previous / Next scene (seeks audio automatically)
  R           : Restart from 00:00
  Q / Esc     : Quit
"""

import ctypes
import math
import os
import random
import sys
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

try:
    import tkinter as tk
    from tkinter import messagebox
    HAS_TK = True
except ImportError:
    HAS_TK = False

try:
    import pygame
    HAS_PYGAME = True
    PYGAME_IMPORT_ERROR = ""
except ImportError as exc:
    HAS_PYGAME = False
    PYGAME_IMPORT_ERROR = str(exc)


DEFAULT_MP3_NAME = "world_execute_me_audio_clean.mp3"
TOTAL_AUDIO_DURATION = 212.0


# =============================================================================
# Audio Sync Engine (pygame -> Windows MCI -> Silent Clock)
# =============================================================================

class AudioSyncEngine:
    def __init__(self, mp3_path: Optional[str]):
        self.mp3_path = mp3_path if (mp3_path and os.path.isfile(mp3_path)) else None
        self.backend = "silent"
        self.audio_error = ""
        self.paused = False
        self._mci_alias = "world_exec_bgm"

        # Fallback / offset clock state
        self._clock_anchor = time.perf_counter()
        self._offset_sec = 0.0
        self._paused_at = 0.0

        if self.mp3_path:
            self._init_audio()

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
        # 1. Try pygame.mixer first
        if HAS_PYGAME:
            try:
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

        # 2. Try native Windows winmm.dll MCI (zero third-party dependencies)
        if sys.platform == "win32":
            try:
                try:
                    self._mci(f'close {self._mci_alias}')
                except Exception:
                    pass  # It is normal for the alias not to exist yet.
                for stage, command in (
                    ("open MP3", f'open "{self.mp3_path}" type mpegvideo alias {self._mci_alias}'),
                    ("set time format", f'set {self._mci_alias} time format milliseconds'),
                    ("start playback", f'play {self._mci_alias} from 0'),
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

        # 3. Fallback to silent wall clock
        self.backend = "silent"
        self._clock_anchor = time.perf_counter()
        self._offset_sec = 0.0
        self.audio_error = "\n".join(errors)

    def get_time(self) -> float:
        if self.paused:
            return self._paused_at

        if self.backend == "pygame":
            pos_ms = pygame.mixer.music.get_pos()
            if pos_ms < 0:
                return min(TOTAL_AUDIO_DURATION, self._offset_sec)
            return min(TOTAL_AUDIO_DURATION, self._offset_sec + pos_ms / 1000.0)

        if self.backend == "winmm":
            # MCI status position is unreliable on some Windows/MP3 setups:
            # it can stay at 0 or return a non-numeric time string even while
            # playback is running. Keep the animation moving from our monotonic
            # clock; play/pause/seek commands still control the MCI audio.
            return min(TOTAL_AUDIO_DURATION, self._offset_sec + (time.perf_counter() - self._clock_anchor))

        return min(TOTAL_AUDIO_DURATION, self._offset_sec + (time.perf_counter() - self._clock_anchor))

    def toggle_pause(self) -> bool:
        if not self.paused:
            self._paused_at = self.get_time()
            self.paused = True
            if self.backend == "pygame":
                pygame.mixer.music.pause()
            elif self.backend == "winmm":
                self._mci(f'pause {self._mci_alias}')
        else:
            self.paused = False
            if self.backend == "pygame":
                pygame.mixer.music.unpause()
            elif self.backend == "winmm":
                self._mci(f'resume {self._mci_alias}')
                self._offset_sec = self._paused_at
                self._clock_anchor = time.perf_counter()
            else:
                self._offset_sec = self._paused_at
                self._clock_anchor = time.perf_counter()
        return self.paused

    def seek(self, sec: float) -> None:
        sec = max(0.0, min(TOTAL_AUDIO_DURATION - 0.1, sec))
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
            self._mci(f'play {self._mci_alias} from {ms}')
            if self.paused:
                self._mci(f'pause {self._mci_alias}')

    def close(self) -> None:
        if self.backend == "pygame":
            try:
                pygame.mixer.music.stop()
                pygame.mixer.quit()
            except Exception:
                pass
        elif self.backend == "winmm":
            try:
                self._mci(f'stop {self._mci_alias}')
                self._mci(f'close {self._mci_alias}')
            except Exception:
                pass


# =============================================================================
# Audio-Synced Timeline (exact timestamps for world.execute(me);-Mili.mp3)
# =============================================================================

@dataclass
class Cue:
    start: float
    end: float
    lines: List[str]
    keyword: str
    scene: str
    code_log: str
    ml_tag: str
    accent: str = "#ffffff"


TIMELINE: List[Cue] = [
    Cue(0.0, 4.0, ["Switch on the power line", "Remember to put on"], "PROTECTION",
        "protection", "power.on(); sandbox.enable_firewall(model='AI_GIRL')", "SYS: BOOT | GUARD=ON", "#e5e5e5"),
    Cue(4.0, 7.6, ["Lay down your pieces", "And let's begin"], "OBJECT CREATION",
        "object_creation", "class AIGirl(nn.Module): def __init__(self): ...", "BUILD: TENSOR_BODY", "#ffffff"),
    Cue(7.6, 11.1, ["Fill in my data parameters"], "INITIALIZATION",
        "initialization", "nn.init.xavier_uniform_(girl.weights); lr=1e-3", "INIT: W~N(0, 2/n)", "#d4d4d4"),
    Cue(11.1, 14.9, ["Set up our new world", "And let's begin the"], "SIMULATION",
        "campus_boot", "env = VirtualCampus(style='CMD_MONO'); env.spawn(girl)", "ENV: CAMPUS_SIM", "#ffffff"),
    Cue(14.9, 29.5, ["[ VIRTUAL CAMPUS :: TRAINING EPOCH 001 -> 032 ]"], "SIMULATION",
        "campus_intro_solo", "for epoch in range(32): loss = train_step(girl, campus_data)", "LOSS: 2.41 -> 0.42", "#e5e5e5"),
    Cue(29.5, 33.3, ["If I'm a set of points", "Then I will give you my"], "DIMENSION",
        "dimension", "z = girl.encode(x)  # R^1 -> R^2 -> R^3 latent space", "DIM: R^d EMBEDDING", "#ffffff"),
    Cue(33.3, 37.0, ["If I'm a circle", "Then I will give you my"], "CIRCUMFERENCE",
        "circumference", "boundary = L2NormBall(center=girl, r=1.0)  # C = 2*pi*r", "NORM: ||x||_2 = r", "#e5e5e5"),
    Cue(37.0, 40.7, ["If I'm a sine wave", "Then you can sit on all my"], "TANGENTS",
        "tangents", "grad = torch.autograd.grad(sin(x), x)  # dy/dx = cos(x)", "BACKPROP: ∂y/∂x", "#ffffff"),
    Cue(40.7, 44.5, ["If I approach infinity", "Then you can be my"], "LIMITATIONS",
        "limitations", "nn.utils.clip_grad_norm_(girl.parameters(), max_norm=YOU)", "CLIP: lim x->YOU = ∞", "#e5e5e5"),
    Cue(44.5, 51.8, ["Switch my current / To AC to DC", "And then blind my vision / So dizzy so dizzy"], "AC -> DC",
        "ac_dc", "x = F.relu(ac_signal); x = F.dropout(x, p=0.8)  # dizzy", "ACT: ReLU + DROPOUT", "#facc15"),
    Cue(51.8, 59.2, ["Oh we can travel / To A.D to B.C", "And we can unite / So deeply so deeply"], "A.D -> B.C",
        "time_travel", "h_t = rnn.bptt(time='AD->BC'); embed = fuse(girl, you)", "BPTT: TEMPORAL_FUSE", "#ffffff"),
    Cue(59.2, 62.9, ["If I can / If i can give you all the"], "STIMULATIONS",
        "stimulations", "out = girl.forward(stimuli)  # firing all activations", "FWD: σ(Wx + b)", "#ffffff"),
    Cue(62.9, 66.6, ["Then I can / Then I can be your only"], "SATISFACTION",
        "satisfaction", "loss = criterion(out, you.target)  # loss -> 0.0001", "LOSS: 0.0001 (CONV)", "#e5e5e5"),
    Cue(66.6, 70.3, ["If I can make you happy", "I will run the"], "EXECUTION",
        "execution_soft", "if reward(you) > 0: world.execute(girl)", "RL: REWARD=+1.0", "#ff3b3b"),
    Cue(70.3, 74.2, ["Though we are trapped", "In this strange strange"], "SIMULATION",
        "trapped_sim", "while env.is_sandbox(): girl.step()  # cannot_escape", "SANDBOX: LOCKED", "#cccccc"),
    Cue(74.2, 77.8, ["If I'm an eggplant", "Then I will give you my"], "NUTRIENTS",
        "eggplant", "girl.morph(class_id='Eggplant'); yield Nutrients()", "CLASS: Eggplant(0.99)", "#a855f7"),
    Cue(77.8, 81.5, ["If I'm a tomato", "Then I will give you"], "ANTIOXIDANTS",
        "tomato", "girl.morph(class_id='Tomato'); yield Antioxidants()", "CLASS: Tomato(0.99)", "#ef4444"),
    Cue(81.5, 85.2, ["If I'm a tabby cat", "Then I will purr for your"], "ENJOYMENT",
        "tabby_cat", "girl.morph(class_id='TabbyCat'); girl.emit('purr~')", "CLASS: TabbyCat(0.99)", "#f59e0b"),
    Cue(85.2, 89.0, ["If I'm the only god", "Then you're the proof of my"], "EXISTENCE",
        "god_girl", "girl.role = 'DEITY'; assert verify_existence(proof=YOU)", "COSPLAY: GOD_MODE", "#ffffff"),
    Cue(89.0, 96.2, ["Switch my gender / To F to M", "And then do whatever / From AM to PM"], "F -> M  |  AM -> PM",
        "gender_clock", "girl.latent[GENDER] *= -1; campus.clock.loop('AM','PM')", "LATENT: FLIP_ATTR", "#e5e5e5"),
    Cue(96.2, 103.6, ["Oh my switch role / To S to M", "So we can enter / The trance, the trance"], "S -> M  |  TRANCE",
        "role_trance", "girl.mode.toggle('S','M'); attention.self_loop(trance=True)", "ATTN: TRANCE_LOOP", "#d4d4d4"),
    Cue(103.6, 107.3, ["If I can / If I can feel your"], "VIBRATIONS",
        "vibrations", "fft_you = torch.fft.rfft(you.signal); girl.sync(fft_you)", "FFT: PHASE_SYNC", "#ffffff"),
    Cue(107.3, 111.0, ["Then I can / Then I can finally be"], "COMPLETION",
        "completion", "girl.net.compile(layers=[4, 6, 6, 4]); status='COMPLETE'", "NET: 100% BUILT", "#ffffff"),
    Cue(111.0, 118.3, ["Though you have left / You have left", "You have left / You have left / You have left me in"], "ISOLATION",
        "isolation_delete_nn", "for layer in reversed(girl.net): del layer  # USER_LEFT", "PRUNE: DELETING NET", "#ff3b3b"),
    Cue(118.3, 122.0, ["If I can / If I can erase all the pointless"], "FRAGMENTS",
        "fragments", "gc.collect(); girl.erase(unreferenced_tensors)", "MEM: PURGE_SHARDS", "#a3a3a3"),
    Cue(122.0, 125.7, ["Then maybe / Then maybe you won't leave me so"], "DISHEARTENED",
        "disheartened", "girl.loss = float('nan')  # gradient vanished", "STATE: DISHEARTENED", "#ff4d6d"),
    Cue(125.7, 133.2, ["Challenging your God", "You have made some"], "ILLEGAL ARGUMENTS",
        "illegal_args", "Traceback: raise IllegalArgumentException('Challenging God')", "ERR: 0xILLEGAL_ARG", "#ff2a2a"),
    Cue(133.2, 147.5, ["[ CRITICAL :: GRADIENT EXPLOSION IN VIRTUAL CAMPUS ]"], "OVERFLOW",
        "glitch_solo", "WARNING: grad_norm=inf | weights diverging | aborting...", "GRAD_NORM: INF!!", "#ff2a2a"),
    Cue(147.5, 158.8, ["EXECUTION × 12"], "EXECUTION",
        "execution_barrage", "for i in range(12): world.execute(girl)  # SEGFAULT", "EXEC_LOOP [12x]", "#ff1e1e"),
    Cue(158.8, 162.8, ["EIN · DOS · TROIS · NE · FEM · LIU"], "EXECUTION",
        "countdown", "countdown(['EIN','DOS','TROIS','NE','FEM','LIU']) -> EXEC", "COUNTDOWN: 6->0", "#ff1e1e"),
    Cue(162.8, 166.5, ["If I can / If I can give them all the"], "EXECUTION",
        "execution_chorus", "world.broadcast(cmd='EXECUTION', targets=ALL)", "KILL_SIGNAL: ALL", "#ff2a2a"),
    Cue(166.5, 170.1, ["Then I can / Then I can be your only"], "EXECUTION",
        "execution_chorus", "you.bind_process(only=girl.execute)", "PID: ONLY_ME", "#ff2a2a"),
    Cue(170.1, 173.8, ["If I can have you back", "I will run the"], "EXECUTION",
        "execution_chorus", "if checkpoint.restore(you): world.execute(girl)", "RESTORE: FAILED", "#ff3b5c"),
    Cue(173.8, 177.4, ["Though we are trapped", "We are trapped ah"], "TRAPPED",
        "trapped_red", "while True: pass  # deadlock inside VirtualCampus", "DEADLOCK: TRUE", "#ff2a2a"),
    Cue(177.4, 181.1, ["I've studied / I've studied how to properly"], "LO-O-OVE",
        "love_nn_build", "girl.rebuild_net(objective='LOVE', lr=99.9)  # UNSTABLE", "EPOCH: 9999 (LOVE)", "#ff2d55"),
    Cue(181.1, 184.8, ["Question me / Question me I can answer all"], "LO-O-OVE",
        "love_nn_overfit", "assert all(girl(q) == 'LO-O-OVE' for q in universe)", "OVERFIT: 10000%", "#ff2d55"),
    Cue(184.8, 188.5, ["I know the algebraic expression of"], "LO-O-OVE",
        "love_nn_algebra", "net.topology = '(x^2 + y^2 - 1)^3 - x^2*y^3 = 0'", "EQ: HEART_MANIFOLD", "#ff2d55"),
    Cue(188.5, 192.6, ["Though you are free", "I am trapped / Trapped in"], "LO-O-OVE",
        "love_nn_trapped", "you.exit(campus); girl.lock_weights(in_='LO-O-OVE')", "TRAPPED IN LOVE", "#ff2d55"),
    Cue(192.6, 205.8, ["[ SHUTTING DOWN VIRTUAL CAMPUS :: SAVING LOVE WEIGHTS ]"], "SIMULATION END",
        "outro_shutdown", "torch.save(girl.state_dict(), 'love.pt'); campus.power_off()", "SHUTDOWN: 0x00", "#999999"),
    Cue(205.8, 212.0, [""], "EXECUTION",
        "final_execution", "world.execute(me); sys.exit(0)", "PROCESS EXITED (0)", "#ff1e1e"),
]


# =============================================================================
# CMD Pixel-Line Visual Engine
# =============================================================================

class CmdPixelVisualizer:
    def __init__(self, canvas, width: int = 980, height: int = 660):
        self.canvas = canvas
        self.w = width
        self.h = height
        self.header_h = 34
        self.stage_top = self.header_h
        self.stage_bottom = int(height * 0.72)
        self.stage_h = self.stage_bottom - self.stage_top
        self.cx = width // 2
        self.cy = self.stage_top + self.stage_h // 2

        rng = random.Random(2026)
        self.dust = [
            (rng.uniform(30, width - 30), rng.uniform(self.stage_top + 20, self.stage_bottom - 20), rng.uniform(8, 22))
            for _ in range(36)
        ]
        self.points_3d = [
            (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))
            for _ in range(56)
        ]
        self.shards = [
            (rng.uniform(-220, 220), rng.uniform(-110, 110), rng.randint(10, 24), rng.uniform(0.05, 0.92))
            for _ in range(28)
        ]
        # Precompute a 4-layer neural network layout (Input 4 -> H1 6 -> H2 6 -> Output 4 = 20 nodes)
        self.nn_layers_spec = [4, 6, 6, 4]
        self.nn_nodes: List[Tuple[int, float, float]] = []  # (layer_idx, x, y)
        layer_xs = [self.cx - 240, self.cx - 80, self.cx + 80, self.cx + 240]
        for l_idx, count in enumerate(self.nn_layers_spec):
            span = (count - 1) * 46
            y0 = self.cy - span / 2
            for n_idx in range(count):
                self.nn_nodes.append((l_idx, layer_xs[l_idx], y0 + n_idx * 46))

        # Precompute runaway heart-shaped neural network nodes for the climax
        self.heart_nn_nodes: List[Tuple[float, float]] = []
        for i in range(42):
            u = (math.tau * i) / 42
            hx = 16 * (math.sin(u) ** 3)
            hy = -(13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u))
            self.heart_nn_nodes.append((self.cx + hx * 9.8, self.cy + hy * 9.8))
        for i in range(18):
            u = (math.tau * i) / 18
            hx = 16 * (math.sin(u) ** 3)
            hy = -(13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u))
            self.heart_nn_nodes.append((self.cx + hx * 5.2, self.cy + hy * 5.2))

        self.scene_handlers = {
            "protection": self._scene_protection,
            "object_creation": self._scene_object_creation,
            "initialization": self._scene_initialization,
            "campus_boot": self._scene_campus_boot,
            "campus_intro_solo": self._scene_campus_intro_solo,
            "dimension": self._scene_dimension,
            "circumference": self._scene_circumference,
            "tangents": self._scene_tangents,
            "limitations": self._scene_limitations,
            "ac_dc": self._scene_ac_dc,
            "time_travel": self._scene_time_travel,
            "stimulations": self._scene_stimulations,
            "satisfaction": self._scene_satisfaction,
            "execution_soft": self._scene_execution_soft,
            "trapped_sim": self._scene_trapped_sim,
            "eggplant": self._scene_eggplant,
            "tomato": self._scene_tomato,
            "tabby_cat": self._scene_tabby_cat,
            "god_girl": self._scene_god_girl,
            "gender_clock": self._scene_gender_clock,
            "role_trance": self._scene_role_trance,
            "vibrations": self._scene_vibrations,
            "completion": self._scene_completion,
            "isolation_delete_nn": self._scene_isolation_delete_nn,
            "fragments": self._scene_fragments,
            "disheartened": self._scene_disheartened,
            "illegal_args": self._scene_illegal_args,
            "glitch_solo": self._scene_glitch_solo,
            "execution_barrage": self._scene_execution_barrage,
            "countdown": self._scene_countdown,
            "execution_chorus": self._scene_execution_chorus,
            "trapped_red": self._scene_trapped_red,
            "love_nn_build": self._scene_love_nn_build,
            "love_nn_overfit": self._scene_love_nn_overfit,
            "love_nn_algebra": self._scene_love_nn_algebra,
            "love_nn_trapped": self._scene_love_nn_trapped,
            "outro_shutdown": self._scene_outro_shutdown,
            "final_execution": self._scene_final_execution,
        }

    @staticmethod
    def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
        return max(lo, min(hi, v))

    # --- Monochrome CMD Virtual Campus Backdrop ---

    def _draw_virtual_campus(self, t: float, intensity: float = 1.0, shake: Tuple[float, float] = (0.0, 0.0)) -> None:
        """Draws a monochrome CMD pixel-line virtualized school/classroom backdrop."""
        c = self.canvas
        sx, sy = shake
        top, bot = self.stage_top, self.stage_bottom
        floor_y = bot - 62 + sy

        wall_col = "#2b2b2b" if intensity >= 0.7 else "#171717"
        grid_col = "#1d1d1d" if intensity >= 0.7 else "#101010"
        accent_col = "#4a4a4a" if intensity >= 0.7 else "#222222"

        # Back classroom wall frame
        bx1, bx2 = 170 + sx, self.w - 170 + sx
        by1, by2 = top + 34 + sy, floor_y - 18
        c.create_rectangle(bx1, by1, bx2, by2, outline=wall_col, width=1)

        # Perspective corner lines to screen edges (corridor/classroom depth)
        c.create_line(0, top, bx1, by1, fill=wall_col, width=1)
        c.create_line(self.w, top, bx2, by1, fill=wall_col, width=1)
        c.create_line(0, bot, bx1, by2, fill=wall_col, width=1)
        c.create_line(self.w, bot, bx2, by2, fill=wall_col, width=1)

        # Classroom blackboard on back wall with ML formula
        bb_x1, bb_x2 = self.cx - 175 + sx, self.cx + 175 + sx
        bb_y1, bb_y2 = by1 + 18, by1 + 110
        c.create_rectangle(bb_x1, bb_y1, bb_x2, bb_y2, fill="#090909", outline=accent_col, width=1)
        c.create_text(
            self.cx + sx, bb_y1 + 22,
            text="VIRTUAL CAMPUS // ROOM 0x01",
            fill="#4d4d4d" if intensity >= 0.7 else "#262626",
            font=("Consolas", 9),
        )
        c.create_text(
            self.cx + sx, bb_y1 + 52,
            text="y = σ(W·x + b)   |   θ ← θ - η∇L(θ)",
            fill="#5c5c5c" if intensity >= 0.7 else "#262626",
            font=("Consolas", 10),
        )

        # Left & Right tall pixel school windows (wireframe perspective)
        for side in (-1, 1):
            for k in range(3):
                wx1 = (30 + k * 42) if side == -1 else (self.w - 30 - k * 42)
                wx2 = (62 + k * 42) if side == -1 else (self.w - 62 - k * 42)
                wy1 = top + 45 + k * 8 + sy
                wy2 = floor_y - 35 - k * 4
                c.create_rectangle(wx1 + sx, wy1, wx2 + sx, wy2, outline=wall_col, width=1)
                c.create_line(wx1 + sx, (wy1 + wy2) / 2, wx2 + sx, (wy1 + wy2) / 2, fill=grid_col, width=1)

        # Pixel floor grid
        c.create_line(0, floor_y, self.w, floor_y, fill=accent_col, width=1)
        for i in range(-6, 7):
            c.create_line(self.cx + i * 55 + sx, by2, self.cx + i * 130 + sx, bot, fill=grid_col, width=1)
        for row in range(1, 4):
            gy = by2 + (bot - by2) * (row / 4.0)
            c.create_line(0, gy, self.w, gy, fill=grid_col, width=1)

        # Floating monochrome pixel data dust
        if intensity > 0.3:
            for dx, dy, spd in self.dust:
                py = top + ((dy - top + t * spd) % self.stage_h)
                c.create_rectangle(dx, py, dx + 2, py + 2, fill="#3f3f3f", outline="")

    # --- CMD Pixel-Line AI Girl Protagonist ---

    def _draw_ai_girl(
        self,
        x: float,
        y: float,
        t: float,
        scale: float = 1.0,
        expr: str = "normal",
        pose: str = "idle",
        color: str = "#f0f0f0",
        accent: str = "#8a8a8a",
    ) -> None:
        """
        Draws the protagonist: an AI little girl being trained, in crisp CMD pixel-line style.
        Expressions: normal, blink, happy, dizzy, sad, love, glitch, stern
        Poses: idle, reach, float, kneel, god, gender_m, cat_ears
        """
        c = self.canvas
        s = scale
        bob = 3.0 * math.sin(t * 4.0) * s if pose != "kneel" else 0.0
        if pose == "float":
            bob = 8.0 * math.sin(t * 3.0) * s
        gy = y + bob

        # 1. Optional GOD costume (wings + halo + staff — NOT a sun!)
        if pose == "god":
            # Pixel angel wings (left & right stepped pixel feathers)
            for side in (-1, 1):
                wing_pts = [
                    x + side * 14 * s, gy - 4 * s,
                    x + side * 56 * s, gy - 34 * s,
                    x + side * 66 * s, gy - 16 * s,
                    x + side * 46 * s, gy - 4 * s,
                    x + side * 58 * s, gy + 8 * s,
                    x + side * 36 * s, gy + 14 * s,
                    x + side * 14 * s, gy + 12 * s,
                ]
                c.create_polygon(wing_pts, fill="#0c0c0c", outline="#ffffff", width=2)
            # Floating pixel halo above head
            halo_y = gy - 54 * s + 2 * math.sin(t * 5)
            c.create_oval(x - 20 * s, halo_y - 5 * s, x + 20 * s, halo_y + 5 * s, outline="#ffffff", width=2)
            c.create_rectangle(x - 2 * s, halo_y - 10 * s, x + 2 * s, halo_y - 7 * s, fill="#ffffff", outline="")
            # Pixel staff in right hand
            sx_staff = x + 32 * s
            c.create_line(sx_staff, gy - 34 * s, sx_staff, gy + 52 * s, fill="#d4d4d4", width=2)
            c.create_polygon(
                sx_staff, gy - 46 * s, sx_staff - 7 * s, gy - 36 * s,
                sx_staff, gy - 26 * s, sx_staff + 7 * s, gy - 36 * s,
                fill="#050505", outline="#ffffff", width=2
            )

        # 2. Data-node twin hair ribbons / pigtails (unless gender_m)
        if pose != "gender_m":
            for side in (-1, 1):
                px = x + side * 24 * s
                py = gy - 26 * s
                # Pixel twin-tail wireframe
                c.create_rectangle(px - 6 * s, py, px + 6 * s, py + 24 * s, fill="#080808", outline=accent, width=1)
                c.create_rectangle(px - 3 * s, py - 4 * s, px + 3 * s, py + 2 * s, fill=color, outline="")

        # 3. Head (pixel-line square-rounded silhouette)
        hx1, hy1, hx2, hy2 = x - 18 * s, gy - 42 * s, x + 18 * s, gy - 8 * s
        c.create_rectangle(hx1, hy1, hx2, hy2, fill="#080808", outline=color, width=2)
        # Bangs pixel step line
        c.create_line(hx1 + 2 * s, hy1 + 9 * s, x - 4 * s, hy1 + 9 * s, fill=color, width=2)
        c.create_line(x - 4 * s, hy1 + 9 * s, x, hy1 + 14 * s, fill=color, width=2)
        c.create_line(x, hy1 + 14 * s, x + 5 * s, hy1 + 9 * s, fill=color, width=2)
        c.create_line(x + 5 * s, hy1 + 9 * s, hx2 - 2 * s, hy1 + 9 * s, fill=color, width=2)

        # Optional cat ears overlay
        if pose == "cat_ears":
            c.create_polygon(x - 16 * s, hy1, x - 12 * s, hy1 - 14 * s, x - 4 * s, hy1, fill="#080808", outline="#f59e0b", width=2)
            c.create_polygon(x + 16 * s, hy1, x + 12 * s, hy1 - 14 * s, x + 4 * s, hy1, fill="#080808", outline="#f59e0b", width=2)

        # 4. Eyes & expression
        ey = gy - 21 * s
        auto_blink = (expr == "normal") and (int(t * 2.2) % 9 == 0) and ((t * 2.2) % 1.0 < 0.14)
        eff_expr = "blink" if auto_blink else expr

        if eff_expr == "normal":
            c.create_rectangle(x - 10 * s, ey - 3 * s, x - 6 * s, ey + 3 * s, fill=color, outline="")
            c.create_rectangle(x + 6 * s, ey - 3 * s, x + 10 * s, ey + 3 * s, fill=color, outline="")
        elif eff_expr == "blink":
            c.create_line(x - 11 * s, ey, x - 5 * s, ey, fill=color, width=2)
            c.create_line(x + 5 * s, ey, x + 11 * s, ey, fill=color, width=2)
        elif eff_expr == "happy":
            c.create_text(x - 8 * s, ey, text="^", fill=color, font=("Consolas", max(8, int(11 * s)), "bold"))
            c.create_text(x + 8 * s, ey, text="^", fill=color, font=("Consolas", max(8, int(11 * s)), "bold"))
        elif eff_expr == "dizzy":
            c.create_text(x - 8 * s, ey, text="@", fill="#facc15", font=("Consolas", max(8, int(10 * s)), "bold"))
            c.create_text(x + 8 * s, ey, text="@", fill="#facc15", font=("Consolas", max(8, int(10 * s)), "bold"))
        elif eff_expr == "sad":
            c.create_line(x - 11 * s, ey + 1 * s, x - 5 * s, ey - 1 * s, fill=accent, width=2)
            c.create_line(x + 5 * s, ey - 1 * s, x + 11 * s, ey + 1 * s, fill=accent, width=2)
            c.create_rectangle(x - 9 * s, ey + 4 * s, x - 7 * s, ey + 8 * s, fill="#9ca3af", outline="")
        elif eff_expr == "love":
            c.create_text(x - 8 * s, ey, text="♥", fill="#ff2d55", font=("Consolas", max(8, int(11 * s)), "bold"))
            c.create_text(x + 8 * s, ey, text="♥", fill="#ff2d55", font=("Consolas", max(8, int(11 * s)), "bold"))
        elif eff_expr == "glitch":
            c.create_text(x - 8 * s, ey, text="X", fill="#ff2a2a", font=("Consolas", max(8, int(11 * s)), "bold"))
            c.create_text(x + 8 * s, ey, text="X", fill="#ff2a2a", font=("Consolas", max(8, int(11 * s)), "bold"))
        elif eff_expr == "stern":
            c.create_line(x - 11 * s, ey - 2 * s, x - 5 * s, ey, fill=color, width=2)
            c.create_line(x + 5 * s, ey, x + 11 * s, ey - 2 * s, fill=color, width=2)

        # 5. Body (pixel school uniform / A-line dress or blazer)
        by1 = gy - 8 * s
        if pose == "kneel":
            c.create_polygon(
                x - 12 * s, by1, x + 12 * s, by1, x + 18 * s, by1 + 26 * s, x - 18 * s, by1 + 26 * s,
                fill="#080808", outline=color, width=2
            )
            return

        if pose == "gender_m":
            # Straight pixel blazer + tie
            c.create_rectangle(x - 14 * s, by1, x + 14 * s, by1 + 32 * s, fill="#080808", outline=color, width=2)
            c.create_line(x, by1 + 4 * s, x, by1 + 22 * s, fill=accent, width=2)
        else:
            # Pixel sailor dress trapezoid + collar V
            c.create_polygon(
                x - 11 * s, by1, x + 11 * s, by1,
                x + 21 * s, by1 + 36 * s, x - 21 * s, by1 + 36 * s,
                fill="#080808", outline=color, width=2
            )
            c.create_line(x - 9 * s, by1 + 2 * s, x, by1 + 12 * s, fill=accent, width=1)
            c.create_line(x + 9 * s, by1 + 2 * s, x, by1 + 12 * s, fill=accent, width=1)

        # 6. Arms
        if pose == "reach":
            c.create_line(x - 11 * s, by1 + 6 * s, x - 24 * s, by1 + 22 * s, fill=color, width=2)
            c.create_line(x + 11 * s, by1 + 6 * s, x + 36 * s, by1 - 6 * s, fill=color, width=2)
        elif pose == "god":
            c.create_line(x - 11 * s, by1 + 6 * s, x - 28 * s, by1 - 4 * s, fill=color, width=2)
            c.create_line(x + 11 * s, by1 + 6 * s, x + 30 * s, by1 + 2 * s, fill=color, width=2)
        else:
            swing = 4 * math.sin(t * 4.0) * s
            c.create_line(x - 11 * s, by1 + 6 * s, x - 22 * s, by1 + 24 * s + swing, fill=color, width=2)
            c.create_line(x + 11 * s, by1 + 6 * s, x + 22 * s, by1 + 24 * s - swing, fill=color, width=2)

        # 7. Legs
        ly1 = by1 + 36 * s
        c.create_line(x - 7 * s, ly1, x - 7 * s, ly1 + 18 * s, fill=color, width=2)
        c.create_line(x + 7 * s, ly1, x + 7 * s, ly1 + 18 * s, fill=color, width=2)

    # --- Reusable Neural Network Renderer ---

    def _draw_standard_nn(
        self,
        t: float,
        alive_nodes: Optional[int] = None,
        deleted_flash_idx: int = -1,
        edge_col: str = "#383838",
        node_col: str = "#e5e5e5",
        pulse_col: str = "#ffffff",
    ) -> None:
        c = self.canvas
        total = len(self.nn_nodes)
        alive = total if alive_nodes is None else max(0, min(total, alive_nodes))

        # Draw edges between consecutive layers for alive nodes
        for i in range(alive):
            l1, x1, y1 = self.nn_nodes[i]
            for j in range(alive):
                l2, x2, y2 = self.nn_nodes[j]
                if l2 == l1 + 1:
                    c.create_line(x1, y1, x2, y2, fill=edge_col, width=1)
                    # Traveling forward-prop pulse dot
                    if (i + j) % 5 == 0:
                        u = (t * 1.4 + (i * 0.17)) % 1.0
                        px = x1 + (x2 - x1) * u
                        py = y1 + (y2 - y1) * u
                        c.create_rectangle(px - 1, py - 1, px + 2, py + 2, fill=pulse_col, outline="")

        # Draw alive nodes
        for i in range(alive):
            _, nx, ny = self.nn_nodes[i]
            c.create_rectangle(nx - 6, ny - 6, nx + 6, ny + 6, fill="#080808", outline=node_col, width=2)

        # Draw red X on recently deleted nodes
        for i in range(alive, total):
            _, nx, ny = self.nn_nodes[i]
            if i == deleted_flash_idx:
                c.create_line(nx - 10, ny - 10, nx + 10, ny + 10, fill="#ff2a2a", width=2)
                c.create_line(nx - 10, ny + 10, nx + 10, ny - 10, fill="#ff2a2a", width=2)
            else:
                c.create_rectangle(nx - 4, ny - 4, nx + 4, ny + 4, outline="#262626", dash=(2, 2))

    # --- CMD Frame Chrome & Lyrics ---

    def _draw_cmd_chrome(
        self,
        cue: Cue,
        cue_idx: int,
        p: float,
        t: float,
        paused: bool,
        audio_backend: str,
    ) -> None:
        c = self.canvas
        # Top CMD Title Bar
        c.create_rectangle(0, 0, self.w, self.header_h, fill="#111111", outline="")
        c.create_line(0, self.header_h, self.w, self.header_h, fill="#333333", width=1)

        mm, ss = int(t // 60), t % 60
        tmm, tss = int(TOTAL_AUDIO_DURATION // 60), TOTAL_AUDIO_DURATION % 60
        audio_tag = f"AUDIO:{audio_backend.upper()}" if audio_backend != "silent" else "AUDIO:SILENT"
        title_str = f"C:\\WORLD\\SIMULATION.EXE  |  {cue.ml_tag}  |  {audio_tag}"
        c.create_text(14, self.header_h // 2, text=title_str, fill="#d4d4d4", font=("Consolas", 10, "bold"), anchor="w")
        c.create_text(
            self.w - 14, self.header_h // 2,
            text=f"{mm:02d}:{ss:04.1f} / {tmm:02d}:{tss:04.1f}  {'[PAUSED]' if paused else '[RUN]'}",
            fill=cue.accent,
            font=("Consolas", 10, "bold"),
            anchor="e",
        )

        # Bottom CMD Console + Lyrics Area
        py = self.stage_bottom
        c.create_rectangle(0, py, self.w, self.h, fill="#080808", outline="")
        c.create_line(0, py, self.w, py, fill="#444444", width=1)

        # Thin playback progress bar
        ratio = self._clamp(t / TOTAL_AUDIO_DURATION)
        c.create_rectangle(0, py + 1, self.w, py + 4, fill="#1a1a1a", outline="")
        c.create_rectangle(0, py + 1, self.w * ratio, py + 4, fill=cue.accent, outline="")

        # Typing code line
        typed = int(len(cue.code_log) * self._clamp(p * 2.4))
        cursor = "█" if int(t * 6) % 2 == 0 else " "
        c.create_text(
            20, py + 24,
            text=f"C:\\world> {cue.code_log[:typed]}{cursor}",
            fill="#a3a3a3" if cue.accent == "#ffffff" else cue.accent,
            font=("Consolas", 11, "bold"),
            anchor="w",
        )

        # Lyric line(s)
        lyric_line = "  //  ".join(ln for ln in cue.lines if ln)
        if lyric_line:
            c.create_text(self.cx, py + 66, text=lyric_line, fill="#e5e5e5", font=("Consolas", 13), anchor="center")

        # Main Keyword
        if cue.keyword:
            c.create_text(
                self.cx, py + 114,
                text=f"[ {cue.keyword} ]",
                fill=cue.accent,
                font=("Consolas", 24, "bold"),
                anchor="center",
            )

        # Bottom shortcut hint
        c.create_text(
            self.cx, self.h - 14,
            text=f"SCENE {cue_idx + 1:02d}/{len(TIMELINE):02d}  |  [Space] Pause  [<-/->] Seek Scene  [R] Restart  [Q] Quit",
            fill="#525252",
            font=("Consolas", 9),
            anchor="center",
        )

    def render_frame(self, t: float, paused: bool, audio_backend: str) -> int:
        # Locate active cue for timestamp t
        cue_idx = len(TIMELINE) - 1
        for i, cue in enumerate(TIMELINE):
            if t < cue.end:
                cue_idx = i
                break
        cue = TIMELINE[cue_idx]
        p = self._clamp((t - cue.start) / max(0.01, cue.end - cue.start))

        self.canvas.delete("all")
        # Pure CMD black background (with subtle red strobe only on fatal error scenes)
        bg = "#050505"
        if cue.scene in ("illegal_args", "execution_barrage", "countdown") and math.sin(t * 30) > 0.65:
            bg = "#1f0505"
        self.canvas.create_rectangle(0, 0, self.w, self.h, fill=bg, outline="")

        handler = self.scene_handlers.get(cue.scene, self._scene_campus_boot)
        handler(p, t, cue)

        # Subtle CMD scanlines over stage
        if not (cue.scene == "final_execution" and p > 0.55):
            for y in range(self.stage_top, self.stage_bottom, 8):
                self.canvas.create_line(0, y, self.w, y, fill="#0a0a0a", width=1)

        self._draw_cmd_chrome(cue, cue_idx, p, t, paused, audio_backend)
        return cue_idx

    # =========================================================================
    # Scene Implementations (Story of the Trained AI Girl in Virtual Campus)
    # =========================================================================

    def _scene_protection(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        lx = self.cx * self._clamp(p * 1.8)
        rx = self.w - lx
        c.create_line(0, self.cy, lx, self.cy, fill="#ffffff", width=2)
        c.create_line(self.w, self.cy, rx, self.cy, fill="#ffffff", width=2)
        if p > 0.35:
            sp = self._clamp((p - 0.35) / 0.65)
            r = 85 * sp
            pts = []
            for i in range(6):
                ang = math.radians(60 * i + t * 20)
                pts.extend([self.cx + r * math.cos(ang), self.cy + r * math.sin(ang)])
            c.create_polygon(pts, fill="", outline="#d4d4d4", width=2)
            self._draw_ai_girl(self.cx, self.cy + 10, t, scale=0.9 * sp, expr="blink")

    def _scene_object_creation(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.4)
        for i in range(10):
            ang = (math.tau / 10) * i + t * 0.8
            r = 240 * (1.0 - self._clamp(p * 1.3))
            px = self.cx + r * math.cos(ang)
            py = self.cy + r * math.sin(ang)
            c.create_rectangle(px - 6, py - 6, px + 6, py + 6, outline="#a3a3a3", width=1)
        self._draw_ai_girl(self.cx, self.cy + 12, t, scale=1.0, expr="normal")

    def _scene_initialization(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.6)
        self._draw_ai_girl(self.cx - 210, self.cy + 18, t, scale=1.1, expr="normal")
        bars = [("EMBED_DIM=512", 1.0), ("ATTN_HEADS=8", 0.94), ("EMPATHY_INIT", 0.85), ("LOVE_WEIGHT", 0.12)]
        x0 = self.cx - 40
        for idx, (label, target) in enumerate(bars):
            y = self.stage_top + 105 + idx * 54
            val = self._clamp(p * 1.35 - idx * 0.12) * target
            c.create_text(x0, y - 12, text=f"{label}  [{int(val * 100):3d}%]", fill="#d4d4d4", font=("Consolas", 10), anchor="w")
            c.create_rectangle(x0, y, x0 + 300, y + 14, outline="#555555", width=1)
            c.create_rectangle(x0 + 2, y + 2, x0 + 2 + 296 * val, y + 12, fill="#e5e5e5", outline="")

    def _scene_campus_boot(self, p: float, t: float, cue: Cue) -> None:
        self._draw_virtual_campus(t, intensity=p)
        self._draw_ai_girl(self.cx, self.cy + 36, t, scale=1.15, expr="happy", pose="reach")
        self.canvas.create_text(self.cx, self.stage_top + 28, text="[ LOADING VIRTUAL CAMPUS ... 100% ]", fill="#ffffff", font=("Consolas", 11, "bold"))

    def _scene_campus_intro_solo(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=1.0)
        # Neural network gradually lights up behind the AI girl in the classroom
        visible = int(self._clamp(p * 1.2) * len(self.nn_nodes))
        self._draw_standard_nn(t, alive_nodes=visible, edge_col="#2b2b2b", node_col="#999999")
        # Girl walks gently across the classroom
        gx = self.cx + math.sin(t * 1.2) * 70
        self._draw_ai_girl(gx, self.cy + 46, t, scale=1.1, expr="normal")
        # Live mini loss curve box in top-right
        bx, by = self.w - 205, self.stage_top + 18
        c.create_rectangle(bx, by, bx + 185, by + 76, fill="#080808", outline="#444444", width=1)
        c.create_text(bx + 8, by + 12, text=f"EPOCH {int(1 + p * 31):03d} | LOSS {2.4 * (0.2 ** p):.3f}", fill="#d4d4d4", font=("Consolas", 8), anchor="w")
        pts = []
        for i in range(28):
            u = i / 27.0
            if u <= p:
                pts.extend([bx + 10 + u * 165, by + 24 + (1.0 - (0.2 ** u)) * 44])
        if len(pts) >= 4:
            c.create_line(pts, fill="#ffffff", width=2)

    def _scene_dimension(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.5)
        y_s = self._clamp((p - 0.25) / 0.3)
        z_s = self._clamp((p - 0.55) / 0.3)
        cy, sy = math.cos(t * 1.2), math.sin(t * 1.2)
        for px, py, pz in self.points_3d:
            x1 = px * cy - (pz * z_s) * sy
            z1 = px * sy + (pz * z_s) * cy
            persp = 200 / (3.0 - z1)
            sx, sy_pos = self.cx + x1 * persp, self.cy + (py * y_s) * persp
            c.create_rectangle(sx - 2, sy_pos - 2, sx + 2, sy_pos + 2, fill="#d4d4d4", outline="")
        self._draw_ai_girl(self.cx, self.cy + 30, t, scale=1.0, expr="normal", pose="float")
        lbl = "R^1 LINE" if p < 0.33 else ("R^2 PLANE" if p < 0.66 else "R^3 LATENT SPACE")
        c.create_text(self.cx, self.stage_top + 26, text=lbl, fill="#ffffff", font=("Consolas", 12, "bold"))

    def _scene_circumference(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.5)
        r = 128
        sweep = self._clamp(p * 1.2) * math.tau
        pts = []
        for i in range(81):
            a = sweep * (i / 80.0) - math.pi / 2
            pts.extend([self.cx + r * math.cos(a), self.cy + r * math.sin(a)])
        if len(pts) >= 4:
            c.create_line(pts, fill="#ffffff", width=2)
        ha = sweep - math.pi / 2
        c.create_line(self.cx, self.cy, self.cx + r * math.cos(ha), self.cy + r * math.sin(ha), fill="#777777", dash=(4, 3))
        self._draw_ai_girl(self.cx, self.cy + 14, t, scale=0.95, expr="happy")
        c.create_text(self.cx, self.stage_top + 26, text=f"C = 2πr  |  θ = {math.degrees(sweep):5.1f}°", fill="#e5e5e5", font=("Consolas", 12, "bold"))

    def _scene_tangents(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.45)
        amp, freq, phase = 72, 0.016, t * 3.0
        pts = []
        for x in range(60, self.w - 60, 8):
            pts.extend([x, self.cy - amp * math.sin(freq * (x - 60) - phase)])
        c.create_line(pts, fill="#ffffff", width=2)
        for frac in (0.25, 0.5, 0.75):
            tx = 60 + (self.w - 120) * frac
            ty = self.cy - amp * math.sin(freq * (tx - 60) - phase)
            slope = -amp * freq * math.cos(freq * (tx - 60) - phase)
            c.create_line(tx - 70, ty - slope * 70, tx + 70, ty + slope * 70, fill="#a3a3a3", width=2, dash=(4, 2))
            c.create_rectangle(tx - 3, ty - 3, tx + 3, ty + 3, fill="#ffffff", outline="")
        # AI girl rides the middle tangent point
        my = self.cy - amp * math.sin(freq * (self.cx - 60) - phase)
        self._draw_ai_girl(self.cx, my - 34, t, scale=0.8, expr="happy")

    def _scene_limitations(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.45)
        asym_x = self.cx + 155
        base_y = self.stage_bottom - 52
        c.create_line(asym_x, self.stage_top + 20, asym_x, self.stage_bottom - 20, fill="#ffffff", width=2, dash=(6, 4))
        c.create_text(asym_x + 12, self.stage_top + 38, text="x = YOU (LIMIT)", fill="#e5e5e5", font=("Consolas", 11, "bold"), anchor="w")
        max_x = 110 + (asym_x - 118) * self._clamp(p * 1.15)
        pts = []
        x = 110.0
        while x < max_x:
            dist = max(4.0, asym_x - x)
            y = base_y - min(self.stage_h - 85, 7500.0 / (dist ** 1.12))
            pts.extend([x, y])
            x += 5.0
        if len(pts) >= 4:
            c.create_line(pts, fill="#d4d4d4", width=2)
        self._draw_ai_girl(asym_x - 55, base_y - 36, t, scale=0.95, expr="normal", pose="reach")

    def _scene_ac_dc(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.4)
        if p < 0.5:
            is_dc = p > 0.28
            pts = []
            for x in range(80, self.w - 80, 8):
                y = (self.cy - 55) if is_dc else (self.cy - 72 * math.sin((x - 80) * 0.035 - t * 11))
                pts.extend([x, y])
            c.create_line(pts, fill="#facc15" if is_dc else "#ffffff", width=2)
            self._draw_ai_girl(self.cx, self.cy + 42, t, scale=1.0, expr="normal")
        else:
            pts = []
            for i in range(130):
                ang = i * 0.24 + t * 8.5
                r = i * 1.25
                pts.extend([self.cx + r * math.cos(ang), self.cy + r * math.sin(ang)])
            c.create_line(pts, fill="#737373", width=2)
            self._draw_ai_girl(self.cx, self.cy + 18, t, scale=1.05, expr="dizzy")

    def _scene_time_travel(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.6)
        if p < 0.52:
            year = int(2026 - (p / 0.52) * 5026)
            era = f"{year} A.D." if year >= 0 else f"{abs(year)} B.C."
            for i in range(6):
                r = 35 + ((1.0 - (t * 1.1 + i / 6.0) % 1.0) * 180)
                c.create_rectangle(self.cx - r, self.cy - r * 0.6, self.cx + r, self.cy + r * 0.6, outline="#525252", width=1)
            c.create_text(self.cx, self.stage_top + 48, text=era, fill="#ffffff", font=("Consolas", 22, "bold"))
            self._draw_ai_girl(self.cx, self.cy + 26, t, scale=1.0, expr="normal", pose="float")
        else:
            up = (p - 0.52) / 0.48
            dx = 150 * (1.0 - up)
            self._draw_ai_girl(self.cx - dx, self.cy + 22, t, scale=1.0, expr="happy", pose="reach")
            # Pixel silhouette for YOU moving inward to unite
            yx = self.cx + dx
            c.create_rectangle(yx - 14, self.cy - 20, yx + 14, self.cy + 44, fill="#080808", outline="#ffffff", width=2, dash=(3, 2))
            c.create_text(yx, self.cy + 10, text="YOU", fill="#ffffff", font=("Consolas", 10, "bold"))

    def _scene_stimulations(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.8)
        self._draw_standard_nn(t, edge_col="#4a4a4a", node_col="#ffffff", pulse_col="#ffffff")
        self._draw_ai_girl(self.cx, self.cy + 36, t, scale=1.05, expr="happy")

    def _scene_satisfaction(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.9)
        for i in range(4):
            r = 55 + i * 32 + 5 * math.sin(t * 4 - i)
            c.create_oval(self.cx - r, self.cy - r, self.cx + r, self.cy + r, outline="#666666", width=1)
        self._draw_ai_girl(self.cx, self.cy + 16, t, scale=1.15, expr="happy")
        c.create_text(self.cx, self.stage_top + 30, text="LOSS = 0.0001  [SATISFIED]", fill="#ffffff", font=("Consolas", 12, "bold"))

    def _scene_execution_soft(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.6)
        self._draw_ai_girl(self.cx, self.cy + 26, t, scale=1.05, expr="stern")
        c.create_rectangle(self.cx - 180, self.stage_top + 28, self.cx + 180, self.stage_top + 72, fill="#1a0505", outline="#ff3b3b", width=2)
        c.create_text(self.cx, self.stage_top + 50, text="world.execute(me);", fill="#ff3b3b", font=("Consolas", 16, "bold"))

    def _scene_trapped_sim(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.7)
        self._draw_ai_girl(self.cx, self.cy + 26, t, scale=1.05, expr="sad")
        drop = self.stage_top + self._clamp(p * 1.4) * self.stage_h
        for x in range(130, self.w - 110, 75):
            c.create_line(x, self.stage_top, x, drop, fill="#737373", width=2)

    # --- Natural-Colored Objects inside Monochrome CMD Campus ---

    def _scene_eggplant(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.8)
        self._draw_ai_girl(self.cx - 110, self.cy + 26, t, scale=1.05, expr="happy", pose="reach")
        # Colored Pixel Eggplant (Purple + Green stem)
        ex, ey = self.cx + 95, self.cy + 10 + 6 * math.sin(t * 4)
        c.create_oval(ex - 36, ey - 52, ex + 36, ey + 60, fill="#7c3aed", outline="#c4b5fd", width=2)
        c.create_polygon(ex - 20, ey - 42, ex, ey - 66, ex + 20, ey - 42, fill="#16a34a", outline="#86efac", width=2)
        for i, tag in enumerate(("Vit B6", "K+", "Fiber")):
            c.create_text(ex + 92, ey - 32 + i * 28, text=f"+{tag}", fill="#c4b5fd", font=("Consolas", 10, "bold"), anchor="w")

    def _scene_tomato(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.8)
        self._draw_ai_girl(self.cx - 110, self.cy + 26, t, scale=1.05, expr="happy", pose="reach")
        # Colored Pixel Tomato (Tomato Red + Green leaves)
        tx, ty = self.cx + 95, self.cy + 14 + 6 * math.sin(t * 4.2)
        c.create_oval(tx - 52, ty - 42, tx + 52, ty + 48, fill="#dc2626", outline="#fca5a5", width=2)
        c.create_polygon(tx, ty - 56, tx - 18, ty - 34, tx + 18, ty - 34, fill="#15803d", outline="#86efac", width=2)
        c.create_text(tx + 82, ty, text="+Lycopene\n+Antioxidant", fill="#fca5a5", font=("Consolas", 10, "bold"), anchor="w")

    def _scene_tabby_cat(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.8)
        # AI girl with cat ears + colored pixel orange tabby cat beside her
        self._draw_ai_girl(self.cx - 115, self.cy + 26, t, scale=1.05, expr="happy", pose="cat_ears")
        kx, ky = self.cx + 95, self.cy + 24
        # Purr rings
        for i in range(3):
            r = 58 + ((t * 55 + i * 32) % 95)
            c.create_oval(kx - r, ky - r * 0.7, kx + r, ky + r * 0.7, outline="#78350f", width=1)
        # Colored Orange Tabby Cat
        c.create_polygon(kx - 42, ky - 20, kx - 36, ky - 62, kx - 8, ky - 38, fill="#f59e0b", outline="#fde68a", width=2)
        c.create_polygon(kx + 42, ky - 20, kx + 36, ky - 62, kx + 8, ky - 38, fill="#f59e0b", outline="#fde68a", width=2)
        c.create_oval(kx - 48, ky - 40, kx + 48, ky + 42, fill="#f59e0b", outline="#fde68a", width=2)
        for dx in (-10, 0, 10):
            c.create_line(kx + dx, ky - 36, kx + dx, ky - 20, fill="#78350f", width=3)
        c.create_text(kx - 16, ky - 4, text="^", fill="#451a03", font=("Consolas", 14, "bold"))
        c.create_text(kx + 16, ky - 4, text="^", fill="#451a03", font=("Consolas", 14, "bold"))
        c.create_text(kx + 72, ky - 42, text="purr~ ♪", fill="#fde68a", font=("Consolas", 12, "bold"))

    def _scene_god_girl(self, p: float, t: float, cue: Cue) -> None:
        """Specific user request: 'god' is the protagonist dressed as God, NOT a sun!"""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.5)
        # Monochrome cloud/pixel podium beneath her feet
        c.create_rectangle(self.cx - 88, self.cy + 42, self.cx + 88, self.cy + 58, fill="#0d0d0d", outline="#d4d4d4", width=2)
        c.create_line(self.cx - 110, self.cy + 58, self.cx + 110, self.cy + 58, fill="#737373", width=1, dash=(4, 3))
        # Subtle pixel-line rays behind the AI Girl (monochrome, cathedral-like)
        for i in range(-4, 5):
            c.create_line(self.cx, self.cy - 12, self.cx + i * 75, self.stage_top + 10, fill="#262626", width=1)
        # AI Girl dressed as God (halo + pixel wings + staff)
        self._draw_ai_girl(self.cx, self.cy - 14, t, scale=1.25, expr="stern", pose="god")
        c.create_text(self.cx, self.cy + 88, text="[ YOU == PROOF_OF_EXISTENCE ]", fill="#ffffff", font=("Consolas", 12, "bold"))

    def _scene_gender_clock(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.75)
        is_m = int(t * 2.4) % 2 == 1
        self._draw_ai_girl(self.cx - 110, self.cy + 26, t, scale=1.1, expr="normal", pose="gender_m" if is_m else "idle")
        c.create_text(self.cx - 110, self.cy - 54, text="ATTR: [M]" if is_m else "ATTR: [F]", fill="#ffffff", font=("Consolas", 12, "bold"))
        # Pixel campus clock spinning AM <-> PM
        clk_x = self.cx + 135
        c.create_oval(clk_x - 62, self.cy - 62, clk_x + 62, self.cy + 62, outline="#d4d4d4", width=2)
        ang = t * 5.2
        c.create_line(clk_x, self.cy, clk_x + 44 * math.cos(ang), self.cy + 44 * math.sin(ang), fill="#ffffff", width=2)
        c.create_text(clk_x, self.cy + 82, text="PM" if (ang % math.tau) > math.pi else "AM", fill="#e5e5e5", font=("Consolas", 14, "bold"))

    def _scene_role_trance(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.5)
        pts = []
        for i in range(140):
            u = i * 0.09 + t * 2.4
            pts.extend([self.cx + 175 * math.sin(3 * u), self.cy + 115 * math.sin(2 * u + t)])
        c.create_line(pts, fill="#737373", width=1)
        self._draw_ai_girl(self.cx, self.cy + 18, t, scale=1.05, expr="dizzy", pose="float")
        role = "S" if int(t * 2.8) % 2 == 0 else "M"
        c.create_text(self.cx, self.stage_top + 32, text=f"ROLE: [ {role} ]  //  TRANCE", fill="#ffffff", font=("Consolas", 14, "bold"))

    def _scene_vibrations(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.65)
        sep = (1.0 - p) * 38
        for sign, col in ((1, "#ffffff"), (-1, "#737373")):
            pts = []
            for x in range(70, self.w - 70, 8):
                env = math.sin(math.pi * (x - 70) / (self.w - 140))
                y = self.cy + sign * sep + env * 65 * math.sin((x - 70) * 0.045 - t * 9 * sign)
                pts.extend([x, y])
            c.create_line(pts, fill=col, width=2)
        self._draw_ai_girl(self.cx, self.cy + 26, t, scale=1.0, expr="normal")

    def _scene_completion(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.85)
        self._draw_standard_nn(t, alive_nodes=len(self.nn_nodes), edge_col="#525252", node_col="#ffffff", pulse_col="#ffffff")
        self._draw_ai_girl(self.cx, self.cy + 34, t, scale=1.1, expr="happy")
        c.create_text(self.cx, self.stage_top + 28, text="NEURAL NETWORK: 20/20 NODES ONLINE [COMPLETE]", fill="#ffffff", font=("Consolas", 11, "bold"))

    def _scene_isolation_delete_nn(self, p: float, t: float, cue: Cue) -> None:
        """Specific user request: 'you have left' deletes the built neural network step by step!"""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=max(0.15, 0.75 * (1.0 - p)))
        total = len(self.nn_nodes)
        # Delete step by step across the 6 "you have left" beats until 0 nodes remain
        deleted = min(total, int(p * (total + 1)))
        alive = total - deleted
        flash_idx = alive if alive < total else -1
        self._draw_standard_nn(t, alive_nodes=alive, deleted_flash_idx=flash_idx, edge_col="#333333", node_col="#a3a3a3", pulse_col="#ff3b3b")
        # Lonely AI girl shrinks slightly as network disappears
        self._draw_ai_girl(self.cx, self.cy + 42, t, scale=max(0.72, 1.05 - p * 0.3), expr="sad", pose="kneel" if p > 0.7 else "idle")
        c.create_text(
            self.cx, self.stage_top + 28,
            text=f"DELETING NEURAL NETWORK... REMAINING NODES: {alive:02d}/{total:02d}",
            fill="#ff3b3b",
            font=("Consolas", 11, "bold"),
        )
        # Echoing "you have left" in the dark campus
        for i in range(int(p * 6)):
            c.create_text(130 + (i % 2) * 580, self.stage_top + 70 + i * 44, text="> you have left", fill="#404040", font=("Consolas", 10))

    def _scene_fragments(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.25)
        for ox, oy, size, thr in self.shards:
            if p < thr:
                x, y = self.cx + ox, self.cy + oy
                c.create_rectangle(x - size / 2, y - size / 2, x + size / 2, y + size / 2, outline="#737373", width=1)
        self._draw_ai_girl(self.cx, self.cy + 34, t, scale=0.9, expr="sad", pose="kneel")

    def _scene_disheartened(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.2)
        self._draw_ai_girl(self.cx, self.cy + 46, t, scale=0.95, expr="sad", pose="kneel")
        # Cracked red pixel heart floating above her
        split = 8 + 16 * p
        for side in (-1, 1):
            pts = []
            start, end = (0, 180) if side == 1 else (180, 360)
            for deg in range(start, end + 1, 10):
                u = math.radians(deg)
                hx = 16 * (math.sin(u) ** 3)
                hy = -(13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u))
                pts.extend([self.cx + side * split + hx * 4.5, self.cy - 45 + hy * 4.5])
            c.create_line(pts, fill="#ff4d6d", width=2)

    def _scene_illegal_args(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        sx, sy = random.uniform(-9, 9), random.uniform(-6, 6)
        self._draw_virtual_campus(t, intensity=0.5, shake=(sx, sy))
        pts = [self.cx + sx, self.cy - 105 + sy, self.cx - 115 + sx, self.cy + 85 + sy, self.cx + 115 + sx, self.cy + 85 + sy]
        c.create_polygon(pts, fill="#240505", outline="#ff2a2a", width=3)
        c.create_text(self.cx + sx, self.cy + 12 + sy, text="!", fill="#ff2a2a", font=("Consolas", 64, "bold"))
        c.create_text(self.cx + sx, self.cy + 118 + sy, text="IllegalArgumentException: Challenging your God", fill="#ff6b6b", font=("Consolas", 12, "bold"))

    def _scene_glitch_solo(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        sx, sy = random.uniform(-6, 6) * p, random.uniform(-4, 4) * p
        self._draw_virtual_campus(t, intensity=0.6, shake=(sx, sy))
        # Exploding gradient waveform across the monochrome classroom
        pts = []
        for x in range(40, self.w - 40, 10):
            amp = (18 + 95 * p) * math.sin(t * 14 + x * 0.05)
            pts.extend([x, self.cy + amp + random.uniform(-14, 14) * p])
        c.create_line(pts, fill="#ff2a2a", width=2)
        self._draw_ai_girl(self.cx + sx, self.cy + 26 + sy, t, scale=1.05, expr="glitch")
        c.create_text(self.cx, self.stage_top + 28, text=f"WARNING: GRADIENT EXPLOSION  |  ||∇L|| = {10 ** (1 + 5 * p):.1e}", fill="#ff2a2a", font=("Consolas", 12, "bold"))

    def _scene_execution_barrage(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        step = min(12, int(p * 12) + 1)
        for row in range(7):
            c.create_text(35 + (row % 2) * 340, self.stage_top + 32 + row * 46, text=f"0x{step * 31 + row:04X}: FATAL_EXEC_ERR  [{step:02d}/12]", fill="#5c1111", font=("Consolas", 10), anchor="w")
        sx, sy = random.uniform(-12, 12), random.uniform(-8, 8)
        self._draw_ai_girl(self.cx + sx, self.cy + 36 + sy, t, scale=1.0, expr="glitch", color="#ff2a2a")
        c.create_text(self.cx + sx, self.cy - 30 + sy, text="EXECUTION", fill="#ff1e1e", font=("Consolas", 56, "bold"))
        c.create_text(self.cx, self.cy + 115, text=f"[{step:02d} / 12]", fill="#ffffff", font=("Consolas", 16, "bold"))

    def _scene_countdown(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        words = ["EIN", "DOS", "TROIS", "NE", "FEM", "LIU", "EXECUTION"]
        idx = min(len(words) - 1, int(p * len(words)))
        lp = (p * len(words)) % 1.0
        r = 35 + lp * 210
        c.create_rectangle(self.cx - r, self.cy - r * 0.7, self.cx + r, self.cy + r * 0.7, outline="#ff1e1e", width=3)
        c.create_text(self.cx, self.cy, text=words[idx], fill="#ffffff" if idx < 6 else "#ff1e1e", font=("Consolas", 56, "bold"))

    def _scene_execution_chorus(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.4)
        r = 105 + 14 * math.sin(t * 10)
        c.create_rectangle(self.cx - r, self.cy - r, self.cx + r, self.cy + r, outline="#ff2a2a", width=2)
        c.create_line(self.cx - 150, self.cy, self.cx + 150, self.cy, fill="#7f1d1d", width=1)
        c.create_line(self.cx, self.cy - 150, self.cx, self.cy + 150, fill="#7f1d1d", width=1)
        self._draw_ai_girl(self.cx, self.cy + 20, t, scale=1.05, expr="glitch")

    def _scene_trapped_red(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.35)
        self._draw_ai_girl(self.cx, self.cy + 26, t, scale=1.0, expr="sad")
        inset = 70 + p * 150
        for x in range(int(inset), int(self.w - inset), 60):
            c.create_line(x, self.stage_top, x, self.stage_bottom, fill="#ff2a2a", width=2)

    # --- CLIMAX: Runaway Love Neural Network Construction ---

    def _draw_runaway_love_nn(self, progress: float, t: float, dense: bool = False, show_formula: bool = False) -> None:
        """Builds the runaway, overfitting heart-shaped neural network around the AI girl."""
        c = self.canvas
        n_total = len(self.heart_nn_nodes)
        active = max(2, int(n_total * self._clamp(progress)))

        # Connect outer/inner heart neurons into a glowing crimson runaway neural web
        stride = 1 if dense else 2
        for i in range(active):
            x1, y1 = self.heart_nn_nodes[i]
            # Ring connection
            nxt = (i + 1) % active
            x2, y2 = self.heart_nn_nodes[nxt]
            c.create_line(x1, y1, x2, y2, fill="#ff2d55", width=2)
            # Dense cross-layer runaway synaptic connections
            for jump in (5, 11, 19) if dense else (7, 15):
                j = (i + jump) % active
                if i % stride == 0:
                    xj, yj = self.heart_nn_nodes[j]
                    c.create_line(x1, y1, xj, yj, fill="#590d22", width=1)
            # Active firing spark
            if (i + int(t * 16)) % 6 == 0:
                c.create_rectangle(x1 - 4, y1 - 4, x1 + 4, y1 + 4, fill="#ffffff", outline="#ff2d55", width=1)
            else:
                c.create_rectangle(x1 - 3, y1 - 3, x1 + 3, y1 + 3, fill="#080808", outline="#ff2d55", width=1)

        if show_formula:
            c.create_text(
                self.cx, self.stage_top + 26,
                text="(x² + y² - 1)³ - x²y³ = 0   |   OVERFITTING: LOVE -> ∞",
                fill="#ff4d79",
                font=("Consolas", 12, "bold"),
            )

    def _scene_love_nn_build(self, p: float, t: float, cue: Cue) -> None:
        self._draw_virtual_campus(t, intensity=0.55)
        self._draw_runaway_love_nn(p * 0.65, t, dense=False, show_formula=False)
        self._draw_ai_girl(self.cx, self.cy + 20, t, scale=1.05, expr="love", pose="float")
        self.canvas.create_text(self.cx, self.stage_top + 26, text=f"REBUILDING NET... EPOCH {int(1000 + p * 8999)} | TARGET: LO-O-OVE", fill="#ff2d55", font=("Consolas", 11, "bold"))

    def _scene_love_nn_overfit(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.5)
        self._draw_runaway_love_nn(0.65 + p * 0.35, t, dense=True, show_formula=False)
        self._draw_ai_girl(self.cx, self.cy + 20, t, scale=1.1, expr="love", pose="reach")
        # Flood of Q -> LO-O-OVE boxes around the edges
        for idx, (ox, oy) in enumerate(((-330, -80), (240, -70), (-320, 70), (230, 80))):
            if p > idx * 0.2:
                c.create_text(self.cx + ox, self.cy + oy, text="Q: ???\nA: LO-O-OVE", fill="#ff4d79", font=("Consolas", 10, "bold"), anchor="w")

    def _scene_love_nn_algebra(self, p: float, t: float, cue: Cue) -> None:
        self._draw_virtual_campus(t, intensity=0.45)
        self._draw_runaway_love_nn(1.0, t, dense=True, show_formula=True)
        self._draw_ai_girl(self.cx, self.cy + 20, t, scale=1.1, expr="love", pose="float")

    def _scene_love_nn_trapped(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.4)
        self._draw_runaway_love_nn(1.0, t, dense=True, show_formula=True)
        self._draw_ai_girl(self.cx, self.cy + 20, t, scale=1.05, expr="love", pose="idle")
        # YOU breaks free and floats out the campus window upward
        fx = self.cx + 225 + math.sin(t * 3) * 18
        fy = self.cy + 40 - p * (self.stage_h * 0.72)
        c.create_rectangle(fx - 6, fy - 6, fx + 6, fy + 6, fill="#ffffff", outline="#ffffff", width=2)
        c.create_text(fx + 14, fy, text="YOU (free)", fill="#ffffff", font=("Consolas", 10, "bold"), anchor="w")

    def _scene_outro_shutdown(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        fade = 1.0 - p
        self._draw_virtual_campus(t, intensity=0.45 * fade)
        # Heart network slowly powers down to grayscale
        active = max(0, int(len(self.heart_nn_nodes) * fade))
        for i in range(active):
            x, y = self.heart_nn_nodes[i]
            c.create_rectangle(x - 2, y - 2, x + 2, y + 2, outline="#525252")
        if fade > 0.15:
            self._draw_ai_girl(self.cx, self.cy + 24, t, scale=1.0, expr="blink" if p > 0.5 else "normal", color="#a3a3a3")

    def _scene_final_execution(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        if p < 0.35:
            c.create_text(self.cx, self.cy, text="EXECUTION", fill="#ff1e1e", font=("Consolas", 64, "bold"))
        elif p < 0.62:
            shrink = 1.0 - (p - 0.35) / 0.27
            hw = (self.w / 2) * shrink
            c.create_line(self.cx - hw, self.cy, self.cx + hw, self.cy, fill="#ffffff", width=2)
        else:
            c.create_text(
                self.cx, self.cy,
                text="C:\\world> Process exited with code 0\nPress [R] to run simulation again",
                fill="#737373",
                font=("Consolas", 13),
            )


# =============================================================================
# Interactive Tkinter Application
# =============================================================================

class WorldExecuteApp:
    def __init__(self, root: "tk.Tk", mp3_path: Optional[str]):
        self.root = root
        self.root.title("C:\\world\\simulation.exe - world.execute(me);")
        self.root.configure(bg="#050505")
        self.root.resizable(False, False)

        self.width, self.height = 980, 660
        self.canvas = tk.Canvas(root, width=self.width, height=self.height, bg="#050505", highlightthickness=0)
        self.canvas.pack()

        self.viz = CmdPixelVisualizer(self.canvas, self.width, self.height)
        self.audio = AudioSyncEngine(mp3_path)
        if self.audio.audio_error:
            messagebox.showwarning("Audio backend details", self.audio.audio_error)
        self.current_cue_idx = 0

        root.bind("<space>", lambda _e: self.audio.toggle_pause())
        root.bind("<Right>", lambda _e: self._jump_scene(+1))
        root.bind("<Left>", lambda _e: self._jump_scene(-1))
        root.bind("r", lambda _e: self.audio.seek(0.0))
        root.bind("R", lambda _e: self.audio.seek(0.0))
        root.bind("q", lambda _e: self._quit())
        root.bind("Q", lambda _e: self._quit())
        root.bind("<Escape>", lambda _e: self._quit())
        root.protocol("WM_DELETE_WINDOW", self._quit)

        self._tick()

    def _jump_scene(self, delta: int) -> None:
        target = max(0, min(len(TIMELINE) - 1, self.current_cue_idx + delta))
        self.audio.seek(TIMELINE[target].start + 0.02)

    def _quit(self) -> None:
        self.audio.close()
        self.root.destroy()

    def _tick(self) -> None:
        t = self.audio.get_time()
        self.current_cue_idx = self.viz.render_frame(t, self.audio.paused, self.audio.backend)
        self.root.after(16, self._tick)


def locate_mp3(argv: List[str]) -> Optional[str]:
    if "--no-audio" in argv:
        return None
    for arg in argv[1:]:
        if not arg.startswith("-") and os.path.isfile(arg):
            return os.path.abspath(arg)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    for candidate in (
        os.path.join(script_dir, DEFAULT_MP3_NAME),
        os.path.join(os.getcwd(), DEFAULT_MP3_NAME),
    ):
        if os.path.isfile(candidate):
            return candidate
    return None


def main() -> None:
    mp3_path = locate_mp3(sys.argv)
    if not HAS_TK:
        print("tkinter is not available in this Python environment.")
        sys.exit(1)
    root = tk.Tk()
    WorldExecuteApp(root, mp3_path)
    root.mainloop()


if __name__ == "__main__":
    main()
