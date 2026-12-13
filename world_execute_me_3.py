#!/usr/bin/env python3
"""
world.execute(me); — CMD Pixel-Line AI Training & Virtual Campus Animation
==========================================================================
Audio-synced to: world_execute_me_audio_clean.mp3 (or world.execute(me);-Mili.mp3)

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


DEFAULT_MP3_NAMES = (
    "world_execute_me_audio_clean.mp3",
    "world.execute(me);-Mili.mp3",
)
TOTAL_AUDIO_DURATION = 212.0


# =============================================================================
# Audio Sync Engine (Preserved user fixes: pygame -> Windows MCI -> Silent Clock)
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
                    self._mci(f'close {self._mci_alias}')
                except Exception:
                    pass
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
# Audio-Synced Timeline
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
        "protection", "power.on(); sandbox.enable_firewall(guard=True)", "SYS: BOOT | GUARD=ON", "#e5e5e5"),
    Cue(4.0, 7.6, ["Lay down your pieces", "And let's begin"], "OBJECT CREATION",
        "object_creation_chess", "board.place(piece='QUEEN', pos=('E', 4), by='HAND_OF_GOD')", "BOARD: LAY_PIECES", "#ffffff"),
    Cue(7.6, 11.1, ["Fill in my data parameters"], "INITIALIZATION",
        "initialization", "nn.init.xavier_uniform_(weights); lr=1e-3; seed=2026", "INIT: W~N(0, 2/n)", "#d4d4d4"),
    Cue(11.1, 14.9, ["Set up our new world", "And let's begin the"], "SIMULATION",
        "campus_boot", "env = VirtualCampus(style='CMD_MONO'); env.start()", "ENV: CAMPUS_BOOT", "#ffffff"),
    Cue(14.9, 29.5, ["[ BUILDING NEURAL NETWORK :: AI_GIRL EMERGING ]"], "SIMULATION",
        "nn_build_emerge", "model = AIGirlNet(layers=[4,6,6,4]); model.awaken()", "BUILD: NN -> GIRL", "#e5e5e5"),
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


# Scrolling code lines for Scene 05 (building the neural network on the left)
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
            for _ in range(60)
        ]
        self.shards = [
            (rng.uniform(-260, 260), rng.uniform(-120, 120), rng.randint(10, 26), rng.uniform(0.05, 0.92))
            for _ in range(30)
        ]

        # Standard 4-layer neural network layout (can be offset horizontally!)
        self.nn_layers_spec = [4, 6, 6, 4]
        self.nn_nodes_rel: List[Tuple[int, float, float]] = []  # (layer_idx, dx, dy)
        layer_dxs = [-210, -70, 70, 210]
        for l_idx, count in enumerate(self.nn_layers_spec):
            span = (count - 1) * 44
            y0 = -span / 2
            for n_idx in range(count):
                self.nn_nodes_rel.append((l_idx, layer_dxs[l_idx], y0 + n_idx * 44))

        # Runaway heart-shaped neural network nodes for the climax
        self.heart_nn_nodes: List[Tuple[float, float]] = []
        for i in range(44):
            u = (math.tau * i) / 44
            hx = 16 * (math.sin(u) ** 3)
            hy = -(13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u))
            self.heart_nn_nodes.append((self.cx + hx * 10.2, self.cy + hy * 10.2))
        for i in range(18):
            u = (math.tau * i) / 18
            hx = 16 * (math.sin(u) ** 3)
            hy = -(13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u))
            self.heart_nn_nodes.append((self.cx + hx * 5.4, self.cy + hy * 5.4))

        self.scene_handlers = {
            "protection": self._scene_protection,
            "object_creation_chess": self._scene_object_creation_chess,
            "initialization": self._scene_initialization,
            "campus_boot": self._scene_campus_boot,
            "nn_build_emerge": self._scene_nn_build_emerge,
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

    @staticmethod
    def _gray(level: float) -> str:
        g = max(0, min(255, int(level * 255)))
        return f"#{g:02x}{g:02x}{g:02x}"

    # --- Monochrome CMD Virtual Campus Backdrop ---

    def _draw_virtual_campus(self, t: float, intensity: float = 1.0, shake: Tuple[float, float] = (0.0, 0.0)) -> None:
        c = self.canvas
        sx, sy = shake
        top, bot = self.stage_top, self.stage_bottom
        floor_y = bot - 62 + sy

        wall_col = "#2b2b2b" if intensity >= 0.7 else "#161616"
        grid_col = "#1d1d1d" if intensity >= 0.7 else "#0f0f0f"
        accent_col = "#4a4a4a" if intensity >= 0.7 else "#222222"

        bx1, bx2 = 170 + sx, self.w - 170 + sx
        by1, by2 = top + 34 + sy, floor_y - 18
        c.create_rectangle(bx1, by1, bx2, by2, outline=wall_col, width=1)
        c.create_line(0, top, bx1, by1, fill=wall_col, width=1)
        c.create_line(self.w, top, bx2, by1, fill=wall_col, width=1)
        c.create_line(0, bot, bx1, by2, fill=wall_col, width=1)
        c.create_line(self.w, bot, bx2, by2, fill=wall_col, width=1)

        bb_x1, bb_x2 = self.cx - 175 + sx, self.cx + 175 + sx
        bb_y1, bb_y2 = by1 + 18, by1 + 106
        c.create_rectangle(bb_x1, bb_y1, bb_x2, bb_y2, fill="#080808", outline=accent_col, width=1)
        c.create_text(
            self.cx + sx, bb_y1 + 22,
            text="VIRTUAL CAMPUS // ROOM 0x01",
            fill="#4d4d4d" if intensity >= 0.7 else "#242424",
            font=("Consolas", 9),
        )
        c.create_text(
            self.cx + sx, bb_y1 + 52,
            text="y = σ(W·x + b)   |   θ ← θ - η∇L(θ)",
            fill="#5c5c5c" if intensity >= 0.7 else "#242424",
            font=("Consolas", 10),
        )

        for side in (-1, 1):
            for k in range(3):
                wx1 = (30 + k * 42) if side == -1 else (self.w - 30 - k * 42)
                wx2 = (62 + k * 42) if side == -1 else (self.w - 62 - k * 42)
                wy1 = top + 45 + k * 8 + sy
                wy2 = floor_y - 35 - k * 4
                c.create_rectangle(wx1 + sx, wy1, wx2 + sx, wy2, outline=wall_col, width=1)
                c.create_line(wx1 + sx, (wy1 + wy2) / 2, wx2 + sx, (wy1 + wy2) / 2, fill=grid_col, width=1)

        c.create_line(0, floor_y, self.w, floor_y, fill=accent_col, width=1)
        for i in range(-6, 7):
            c.create_line(self.cx + i * 55 + sx, by2, self.cx + i * 130 + sx, bot, fill=grid_col, width=1)
        for row in range(1, 4):
            gy = by2 + (bot - by2) * (row / 4.0)
            c.create_line(0, gy, self.w, gy, fill=grid_col, width=1)

        if intensity > 0.3:
            for dx, dy, spd in self.dust:
                py = top + ((dy - top + t * spd) % self.stage_h)
                c.create_rectangle(dx, py, dx + 2, py + 2, fill="#3f3f3f", outline="")

    # =========================================================================
    # Upgraded Expressive Bust-Up CMD Pixel-Line AI Girl (Original Silhouette)
    # =========================================================================

    def _draw_ai_girl_bust(
        self,
        x: float,
        y: float,
        t: float,
        scale: float = 1.0,
        expr: str = "normal",
        pose: str = "idle",
        visibility: float = 1.0,
        glitch: float = 0.0,
        dissolve: float = 0.0,
        outline_col: str = "#f2f2f2",
        accent_col: str = "#8a8a8a",
    ) -> None:
        """
        Expressive chest-up CMD pixel-line silhouette of the AI Girl protagonist.
        Inspired by high-contrast dark-fill rim-lit glitch aesthetics while remaining
        100% original and faithful to the monochrome CMD pixel-line style.

        expr:
          normal, blink, happy, dizzy, cry, pain_smile, love, glitch, stern, closed_calm
        pose:
          idle, reach_hand, hands_chest, shush_glitch, god, cat_ears, gender_m, cover_face
        visibility: 0.0..1.0 (for progressive reveal behind the neural network)
        glitch: 0.0..1.0 (adds monochrome/crimson pixel-tear blocks over one eye & hair)
        dissolve: 0.0..1.0 (pixel-dust dissolution while weeping)
        """
        if visibility <= 0.03:
            return

        c = self.canvas
        s = scale
        bob = 3.5 * math.sin(t * 3.4) * s
        gx = x + (random.uniform(-4, 4) * glitch if glitch > 0.25 else 0.0)
        gy = y + bob

        # Progressive fade color when emerging or dissolving
        alpha = self._clamp(visibility * (1.0 - dissolve * 0.75))
        line_col = outline_col if alpha > 0.75 else self._gray(0.18 + 0.75 * alpha)
        sub_col = accent_col if alpha > 0.75 else self._gray(0.12 + 0.45 * alpha)
        fill_dark = "#060606"

        # 1. Optional GOD wings + halo + staff (behind shoulders & head)
        if pose == "god":
            for side in (-1, 1):
                wing = [
                    gx + side * 24 * s, gy + 18 * s,
                    gx + side * 96 * s, gy - 42 * s,
                    gx + side * 112 * s, gy - 14 * s,
                    gx + side * 78 * s, gy + 6 * s,
                    gx + side * 96 * s, gy + 26 * s,
                    gx + side * 62 * s, gy + 36 * s,
                    gx + side * 26 * s, gy + 44 * s,
                ]
                c.create_polygon(wing, fill="#090909", outline=line_col, width=2)
                # Inner feather lines
                c.create_line(gx + side * 34 * s, gy + 16 * s, gx + side * 86 * s, gy - 20 * s, fill=sub_col, width=1)
                c.create_line(gx + side * 34 * s, gy + 26 * s, gx + side * 78 * s, gy + 18 * s, fill=sub_col, width=1)
            # Pixel halo floating above crown
            hy = gy - 76 * s + 2.5 * math.sin(t * 5.0)
            c.create_oval(gx - 34 * s, hy - 7 * s, gx + 34 * s, hy + 7 * s, outline="#ffffff", width=2)
            c.create_oval(gx - 26 * s, hy - 4 * s, gx + 26 * s, hy + 4 * s, outline="#737373", width=1)
            # Pixel staff on right side
            stx = gx + 62 * s
            c.create_line(stx, gy - 54 * s, stx, gy + 74 * s, fill="#d4d4d4", width=2)
            c.create_polygon(
                stx, gy - 72 * s, stx - 10 * s, gy - 56 * s,
                stx, gy - 40 * s, stx + 10 * s, gy - 56 * s,
                fill="#060606", outline="#ffffff", width=2,
            )

        # 2. Flowing layered back-hair silhouette (sharp expressive strands, distinct from chibi box!)
        sway = 3.5 * math.sin(t * 2.6) * s
        if pose == "gender_m":
            # Shorter sharper back hair
            back_hair = [
                gx - 36 * s, gy - 32 * s,
                gx - 42 * s, gy - 4 * s,
                gx - 28 * s, gy + 14 * s,
                gx + 28 * s, gy + 14 * s,
                gx + 42 * s, gy - 4 * s,
                gx + 36 * s, gy - 32 * s,
                gx + 22 * s, gy - 56 * s,
                gx - 22 * s, gy - 56 * s,
            ]
        else:
            back_hair = [
                gx - 38 * s, gy - 40 * s,
                gx - 58 * s - sway, gy - 6 * s,
                gx - 46 * s - sway, gy + 14 * s,
                gx - 62 * s - sway * 1.2, gy + 38 * s,
                gx - 34 * s, gy + 44 * s,
                gx + 34 * s, gy + 44 * s,
                gx + 62 * s + sway * 1.2, gy + 38 * s,
                gx + 46 * s + sway, gy + 14 * s,
                gx + 58 * s + sway, gy - 6 * s,
                gx + 38 * s, gy - 40 * s,
                gx + 20 * s, gy - 60 * s,
                gx - 20 * s, gy - 60 * s,
            ]
        c.create_polygon(back_hair, fill=fill_dark, outline=sub_col, width=2)

        # 3. Chest-up shoulders, neck & collar (graceful bust-up framing)
        neck_top = gy + 14 * s
        # Shoulders & upper torso
        torso = [
            gx - 10 * s, neck_top,
            gx - 12 * s, gy + 28 * s,
            gx - 46 * s, gy + 40 * s,
            gx - 54 * s, gy + 74 * s,
            gx + 54 * s, gy + 74 * s,
            gx + 46 * s, gy + 40 * s,
            gx + 12 * s, gy + 28 * s,
            gx + 10 * s, neck_top,
        ]
        c.create_polygon(torso, fill=fill_dark, outline=line_col, width=2)
        if pose == "gender_m":
            # Crisp shirt collar + tie
            c.create_line(gx - 14 * s, gy + 28 * s, gx, gy + 44 * s, fill=sub_col, width=1)
            c.create_line(gx + 14 * s, gy + 28 * s, gx, gy + 44 * s, fill=sub_col, width=1)
            c.create_polygon(gx - 4 * s, gy + 44 * s, gx + 4 * s, gy + 44 * s, gx + 6 * s, gy + 68 * s, gx, gy + 74 * s, gx - 6 * s, gy + 68 * s, fill="#111111", outline=line_col, width=1)
        else:
            # Minimalist sailor/school uniform collar lines
            c.create_line(gx - 24 * s, gy + 33 * s, gx, gy + 54 * s, fill=sub_col, width=2)
            c.create_line(gx + 24 * s, gy + 33 * s, gx, gy + 54 * s, fill=sub_col, width=2)
            c.create_polygon(gx - 5 * s, gy + 52 * s, gx + 5 * s, gy + 52 * s, gx, gy + 62 * s, fill=fill_dark, outline=line_col, width=1)

        # 4. Sculpted angular-chin anime/pixel-line face contour
        face = [
            gx - 28 * s, gy - 34 * s,
            gx - 28 * s, gy - 6 * s,
            gx - 18 * s, gy + 10 * s,
            gx, gy + 20 * s,
            gx + 18 * s, gy + 10 * s,
            gx + 28 * s, gy - 6 * s,
            gx + 28 * s, gy - 34 * s,
        ]
        c.create_polygon(face, fill=fill_dark, outline=line_col, width=2)

        # 5. Sweeping bangs & crown hair strands (layered, rim-lit)
        bangs = [
            gx - 34 * s, gy - 26 * s,
            gx - 28 * s, gy - 54 * s,
            gx - 6 * s, gy - 62 * s,
            gx + 14 * s, gy - 60 * s,
            gx + 32 * s, gy - 46 * s,
            gx + 36 * s, gy - 22 * s,
            gx + 26 * s, gy - 14 * s,
            gx + 20 * s, gy - 30 * s,
            gx + 12 * s, gy - 16 * s,
            gx + 4 * s, gy - 28 * s,
            gx - 4 * s, gy - 12 * s,
            gx - 14 * s, gy - 28 * s,
            gx - 24 * s, gy - 14 * s,
        ]
        c.create_polygon(bangs, fill=fill_dark, outline=line_col, width=2)

        # Optional cat ears
        if pose == "cat_ears":
            c.create_polygon(gx - 28 * s, gy - 46 * s, gx - 24 * s, gy - 72 * s, gx - 6 * s, gy - 56 * s, fill=fill_dark, outline="#f59e0b", width=2)
            c.create_polygon(gx + 28 * s, gy - 46 * s, gx + 24 * s, gy - 72 * s, gx + 6 * s, gy - 56 * s, fill=fill_dark, outline="#f59e0b", width=2)

        # 6. Expressive Eyes, Brows, Mouth & Tears
        ey = gy - 10 * s
        auto_blink = (expr == "normal") and (int(t * 2.0) % 10 == 0) and ((t * 2.0) % 1.0 < 0.14)
        eff = "blink" if auto_blink else expr

        if eff == "normal":
            # Crisp rim-lit stylized eyes
            for side in (-1, 1):
                ex = gx + side * 13 * s
                c.create_line(ex - 7 * s, ey - 3 * s, ex + 7 * s, ey - 3 * s, fill=line_col, width=2)
                c.create_polygon(ex - 5 * s, ey - 2 * s, ex + 5 * s, ey - 2 * s, ex + 4 * s, ey + 4 * s, ex - 4 * s, ey + 4 * s, fill="#111111", outline=line_col, width=1)
                c.create_rectangle(ex - 1 * s, ey - 1 * s, ex + 2 * s, ey + 2 * s, fill="#ffffff", outline="")
            c.create_line(gx - 4 * s, gy + 9 * s, gx + 4 * s, gy + 9 * s, fill=sub_col, width=1)

        elif eff in ("blink", "closed_calm"):
            for side in (-1, 1):
                ex = gx + side * 13 * s
                c.create_arc(ex - 7 * s, ey - 4 * s, ex + 7 * s, ey + 6 * s, start=195, extent=150, style="arc", outline=line_col, width=2)
            c.create_arc(gx - 5 * s, gy + 5 * s, gx + 5 * s, gy + 12 * s, start=200, extent=140, style="arc", outline=line_col, width=1)

        elif eff == "happy":
            for side in (-1, 1):
                ex = gx + side * 13 * s
                c.create_arc(ex - 7 * s, ey - 4 * s, ex + 7 * s, ey + 6 * s, start=15, extent=150, style="arc", outline=line_col, width=2)
            c.create_arc(gx - 6 * s, gy + 4 * s, gx + 6 * s, gy + 13 * s, start=190, extent=160, style="arc", outline=line_col, width=2)

        elif eff == "dizzy":
            for side in (-1, 1):
                ex = gx + side * 13 * s
                c.create_text(ex, ey, text="@", fill="#facc15", font=("Consolas", max(9, int(12 * s)), "bold"))
            c.create_oval(gx - 3 * s, gy + 6 * s, gx + 3 * s, gy + 12 * s, outline=line_col, width=1)

        elif eff in ("cry", "pain_smile"):
            # Downcast brows & glistening eyes + animated falling pixel tears
            for side in (-1, 1):
                ex = gx + side * 13 * s
                c.create_line(ex - 6 * s, ey - 7 * s + side * 1.5 * s, ex + 6 * s, ey - 7 * s - side * 1.5 * s, fill=sub_col, width=1)
                if eff == "pain_smile":
                    c.create_arc(ex - 7 * s, ey - 3 * s, ex + 7 * s, ey + 5 * s, start=20, extent=140, style="arc", outline=line_col, width=2)
                else:
                    c.create_line(ex - 6 * s, ey, ex + 6 * s, ey + 2 * s, fill=line_col, width=2)
                # Animated falling pixel tear drops
                tear_off = ((t * 28 + (0 if side == -1 else 14)) % 28) * s
                ty = ey + 5 * s + tear_off
                c.create_rectangle(ex - 1.5 * s, ty, ex + 1.5 * s, ty + 4 * s, fill="#e5e5e5", outline="")
            if eff == "pain_smile":
                # Trembling bittersweet smile
                c.create_arc(gx - 7 * s, gy + 4 * s, gx + 7 * s, gy + 13 * s, start=195, extent=150, style="arc", outline=line_col, width=2)
            else:
                # Sad quivering mouth
                c.create_arc(gx - 6 * s, gy + 8 * s, gx + 6 * s, gy + 15 * s, start=20, extent=140, style="arc", outline=sub_col, width=2)

        elif eff == "love":
            for side in (-1, 1):
                ex = gx + side * 13 * s
                c.create_text(ex, ey, text="♥", fill="#ff2d55", font=("Consolas", max(9, int(13 * s)), "bold"))
            # Soft tear + ecstatic smile for runaway love
            tear_off = ((t * 26) % 24) * s
            c.create_rectangle(gx + 13 * s, ey + 6 * s + tear_off, gx + 16 * s, ey + 10 * s + tear_off, fill="#ff4d79", outline="")
            c.create_arc(gx - 7 * s, gy + 4 * s, gx + 7 * s, gy + 14 * s, start=190, extent=160, style="arc", outline="#ff4d79", width=2)

        elif eff == "glitch":
            # One bright narrowed eye + one glitched red/black eye
            c.create_line(gx - 20 * s, ey - 1 * s, gx - 6 * s, ey + 1 * s, fill="#ff2a2a", width=2)
            c.create_polygon(gx + 6 * s, ey - 2 * s, gx + 20 * s, ey - 3 * s, gx + 18 * s, ey + 3 * s, gx + 7 * s, ey + 2 * s, fill="#ffffff", outline="#ffffff", width=1)
            c.create_arc(gx - 7 * s, gy + 4 * s, gx + 7 * s, gy + 12 * s, start=195, extent=150, style="arc", outline="#ffffff", width=2)

        elif eff == "stern":
            for side in (-1, 1):
                ex = gx + side * 13 * s
                c.create_line(ex - 7 * s, ey - 4 * s - side * 1.5 * s, ex + 7 * s, ey - 2 * s + side * 1.5 * s, fill=line_col, width=2)
                c.create_rectangle(ex - 2 * s, ey - 1 * s, ex + 2 * s, ey + 3 * s, fill="#ffffff", outline="")
            c.create_line(gx - 5 * s, gy + 9 * s, gx + 5 * s, gy + 9 * s, fill=line_col, width=1)

        # 7. Rich Upper-Body Hand & Arm Gestures (foreground over torso!)
        if pose == "hands_chest":
            # Both hands clasped gently over her heart/chest
            c.create_line(gx - 42 * s, gy + 44 * s, gx - 14 * s, gy + 54 * s, fill=line_col, width=2)
            c.create_line(gx + 42 * s, gy + 44 * s, gx + 14 * s, gy + 54 * s, fill=line_col, width=2)
            c.create_polygon(
                gx - 14 * s, gy + 48 * s, gx, gy + 42 * s, gx + 14 * s, gy + 48 * s,
                gx + 10 * s, gy + 60 * s, gx - 10 * s, gy + 60 * s,
                fill=fill_dark, outline=line_col, width=2,
            )

        elif pose == "reach_hand":
            # Slender arm & open palm reaching out to hold your hand
            rx = gx + 58 * s + 5 * math.sin(t * 3.0) * s
            ry = gy + 24 * s
            c.create_line(gx + 34 * s, gy + 46 * s, rx - 10 * s, ry + 6 * s, fill=line_col, width=2)
            # Open pixel palm + 4 slender fingers reaching forward
            c.create_polygon(rx - 12 * s, ry + 4 * s, rx + 2 * s, ry - 4 * s, rx + 4 * s, ry + 12 * s, rx - 10 * s, ry + 14 * s, fill=fill_dark, outline=line_col, width=2)
            for dy in (-6, -1, 4, 9):
                c.create_line(rx + 2 * s, ry + dy * s, rx + 14 * s, ry + (dy - 2) * s, fill=line_col, width=2)

        elif pose == "shush_glitch":
            # Dramatic slender hand & single index finger raised softly to lips (glitch climax gesture)
            c.create_line(gx - 8 * s, gy + 74 * s, gx - 6 * s, gy + 38 * s, fill=line_col, width=2)
            c.create_line(gx + 8 * s, gy + 74 * s, gx + 10 * s, gy + 42 * s, fill=line_col, width=2)
            # Curled palm + slender raised index finger
            c.create_polygon(
                gx - 8 * s, gy + 38 * s, gx + 10 * s, gy + 38 * s,
                gx + 14 * s, gy + 56 * s, gx - 8 * s, gy + 56 * s,
                fill=fill_dark, outline=line_col, width=2,
            )
            c.create_polygon(
                gx - 3 * s, gy + 38 * s, gx - 2 * s, gy + 8 * s,
                gx + 3 * s, gy + 8 * s, gx + 4 * s, gy + 38 * s,
                fill=fill_dark, outline="#ffffff", width=2,
            )

        # 8. High-contrast Glitch Pixel Blocks (inspired by glitch art, used in climax/trance/error)
        if glitch > 0.08:
            g_col = "#ff2a2a" if glitch > 0.55 else "#ffffff"
            # Asymmetric stepped dark glitch cluster masking left eye/temple
            bx = gx - 42 * s + math.sin(t * 24) * 3 * s
            by = gy - 32 * s
            c.create_rectangle(bx, by, bx + 36 * s, by + 22 * s, fill="#050505", outline=g_col, width=1)
            c.create_rectangle(bx - 12 * s, by + 10 * s, bx + 26 * s, by + 28 * s, fill="#050505", outline="")
            c.create_line(bx - 12 * s, by + 28 * s, bx + 28 * s, by + 28 * s, fill=g_col, width=2)
            # Horizontal scanline glitch bars slicing across hair & shoulders
            for k in range(int(3 + glitch * 5)):
                sy_bar = gy - 48 * s + ((int(t * 20) * 19 + k * 27) % int(115 * s))
                sx_bar = gx + ((-55 + (k * 37) % 80) * s)
                sw_bar = (24 + (k * 17) % 45) * s
                c.create_rectangle(sx_bar, sy_bar, sx_bar + sw_bar, sy_bar + 4 * s, fill="#050505", outline=g_col if k % 2 == 0 else "#737373", width=1)

        # 9. Dissolving pixel fragments rising off her silhouette (for "流着泪消失")
        if dissolve > 0.05:
            count = int(dissolve * 34)
            for i in range(count):
                px = gx + math.sin(i * 1.9 + t) * 48 * s
                py = gy + 45 * s - ((t * 38 + i * 17) % (125 * s))
                sz = 2 + (i % 3) * 1.5
                c.create_rectangle(px, py, px + sz, py + sz, fill="#d4d4d4" if i % 2 == 0 else "#525252", outline="")

    # --- Reusable Neural Network Renderer (supports custom center_x!) ---

    def _draw_standard_nn(
        self,
        t: float,
        center_x: Optional[float] = None,
        alive_nodes: Optional[int] = None,
        deleted_flash_idx: int = -1,
        edge_col: str = "#383838",
        node_col: str = "#e5e5e5",
        pulse_col: str = "#ffffff",
        scale_x: float = 1.0,
    ) -> None:
        c = self.canvas
        ox = self.cx if center_x is None else center_x
        total = len(self.nn_nodes_rel)
        alive = total if alive_nodes is None else max(0, min(total, alive_nodes))

        def pos(idx: int) -> Tuple[int, float, float]:
            l_idx, dx, dy = self.nn_nodes_rel[idx]
            return l_idx, ox + dx * scale_x, self.cy + dy

        for i in range(alive):
            l1, x1, y1 = pos(i)
            for j in range(alive):
                l2, x2, y2 = pos(j)
                if l2 == l1 + 1:
                    c.create_line(x1, y1, x2, y2, fill=edge_col, width=1)
                    if (i + j) % 5 == 0:
                        u = (t * 1.5 + (i * 0.17)) % 1.0
                        px = x1 + (x2 - x1) * u
                        py = y1 + (y2 - y1) * u
                        c.create_rectangle(px - 1, py - 1, px + 2, py + 2, fill=pulse_col, outline="")

        for i in range(alive):
            _, nx, ny = pos(i)
            c.create_rectangle(nx - 6, ny - 6, nx + 6, ny + 6, fill="#080808", outline=node_col, width=2)

        for i in range(alive, total):
            _, nx, ny = pos(i)
            if i == deleted_flash_idx:
                c.create_line(nx - 10, ny - 10, nx + 10, ny + 10, fill="#ff2a2a", width=2)
                c.create_line(nx - 10, ny + 10, nx + 10, ny - 10, fill="#ff2a2a", width=2)
            else:
                c.create_rectangle(nx - 4, ny - 4, nx + 4, ny + 4, outline="#242424", dash=(2, 2))

    # --- Chess Piece & Hand-of-God Helpers for Scene 02 ---

    def _draw_chess_piece(self, x: float, y: float, kind: str = "pawn", scale: float = 1.0, col: str = "#e5e5e5") -> None:
        c = self.canvas
        s = scale
        # Base pedestal
        c.create_rectangle(x - 10 * s, y - 4 * s, x + 10 * s, y, fill="#0a0a0a", outline=col, width=2)
        if kind == "queen":
            c.create_polygon(x - 7 * s, y - 4 * s, x - 5 * s, y - 24 * s, x + 5 * s, y - 24 * s, x + 7 * s, y - 4 * s, fill="#0a0a0a", outline=col, width=2)
            c.create_polygon(x - 9 * s, y - 24 * s, x - 11 * s, y - 34 * s, x - 4 * s, y - 28 * s, x, y - 36 * s, x + 4 * s, y - 28 * s, x + 11 * s, y - 34 * s, x + 9 * s, y - 24 * s, fill="#0a0a0a", outline=col, width=2)
            c.create_oval(x - 2.5 * s, y - 41 * s, x + 2.5 * s, y - 36 * s, fill=col, outline="")
        elif kind == "king":
            c.create_polygon(x - 8 * s, y - 4 * s, x - 6 * s, y - 26 * s, x + 6 * s, y - 26 * s, x + 8 * s, y - 4 * s, fill="#0a0a0a", outline=col, width=2)
            c.create_rectangle(x - 7 * s, y - 33 * s, x + 7 * s, y - 26 * s, fill="#0a0a0a", outline=col, width=2)
            c.create_line(x, y - 43 * s, x, y - 33 * s, fill=col, width=2)
            c.create_line(x - 5 * s, y - 39 * s, x + 5 * s, y - 39 * s, fill=col, width=2)
        else:  # pawn
            c.create_polygon(x - 6 * s, y - 4 * s, x - 3 * s, y - 18 * s, x + 3 * s, y - 18 * s, x + 6 * s, y - 4 * s, fill="#0a0a0a", outline=col, width=2)
            c.create_oval(x - 5 * s, y - 27 * s, x + 5 * s, y - 17 * s, fill="#0a0a0a", outline=col, width=2)

    def _draw_god_hand(self, tip_x: float, tip_y: float) -> None:
        """Draws a monumental CMD pixel-line 'Hand of God' reaching in from top-right."""
        c = self.canvas
        # Forearm extending off top-right edge of screen
        wrist_x, wrist_y = tip_x + 125, tip_y - 105
        c.create_line(wrist_x, wrist_y - 26, self.w + 20, self.stage_top - 40, fill="#ffffff", width=2)
        c.create_line(wrist_x + 18, wrist_y + 18, self.w + 40, self.stage_top + 10, fill="#d4d4d4", width=2)
        # Palm silhouette
        palm = [
            wrist_x, wrist_y - 26,
            tip_x + 36, tip_y - 46,
            tip_x + 48, tip_y - 12,
            wrist_x + 18, wrist_y + 18,
        ]
        c.create_polygon(palm, fill="#070707", outline="#ffffff", width=2)
        # Index finger & thumb pinching the chess piece crown
        c.create_polygon(tip_x + 36, tip_y - 46, tip_x + 4, tip_y - 18, tip_x - 2, tip_y - 6, tip_x + 14, tip_y - 10, tip_x + 42, tip_y - 30, fill="#070707", outline="#ffffff", width=2)
        c.create_polygon(tip_x + 44, tip_y - 16, tip_x + 14, tip_y + 2, tip_x + 4, tip_y - 2, tip_x + 12, tip_y + 12, tip_x + 48, tip_y - 4, fill="#070707", outline="#d4d4d4", width=2)
        # Subtle middle/ring curled fingers
        c.create_line(tip_x + 44, tip_y - 34, tip_x + 22, tip_y - 24, fill="#737373", width=1)
        c.create_line(tip_x + 46, tip_y - 24, tip_x + 26, tip_y - 14, fill="#737373", width=1)

    # --- CMD Frame Chrome & Lyrics ---

    def _draw_cmd_chrome(self, cue: Cue, cue_idx: int, p: float, t: float, paused: bool, audio_backend: str) -> None:
        c = self.canvas
        c.create_rectangle(0, 0, self.w, self.header_h, fill="#111111", outline="")
        c.create_line(0, self.header_h, self.w, self.header_h, fill="#333333", width=1)

        mm, ss = int(t // 60), t % 60
        tmm, tss = int(TOTAL_AUDIO_DURATION // 60), TOTAL_AUDIO_DURATION % 60
        audio_tag = f"AUDIO:{audio_backend.upper()}" if audio_backend != "silent" else "AUDIO:SILENT"
        c.create_text(14, self.header_h // 2, text=f"C:\\WORLD\\SIMULATION.EXE  |  {cue.ml_tag}  |  {audio_tag}", fill="#d4d4d4", font=("Consolas", 10, "bold"), anchor="w")
        c.create_text(
            self.w - 14, self.header_h // 2,
            text=f"{mm:02d}:{ss:04.1f} / {tmm:02d}:{tss:04.1f}  {'[PAUSED]' if paused else '[RUN]'}",
            fill=cue.accent, font=("Consolas", 10, "bold"), anchor="e",
        )

        py = self.stage_bottom
        c.create_rectangle(0, py, self.w, self.h, fill="#080808", outline="")
        c.create_line(0, py, self.w, py, fill="#444444", width=1)

        ratio = self._clamp(t / TOTAL_AUDIO_DURATION)
        c.create_rectangle(0, py + 1, self.w, py + 4, fill="#1a1a1a", outline="")
        c.create_rectangle(0, py + 1, self.w * ratio, py + 4, fill=cue.accent, outline="")

        typed = int(len(cue.code_log) * self._clamp(p * 2.4))
        cursor = "█" if int(t * 6) % 2 == 0 else " "
        c.create_text(
            20, py + 24,
            text=f"C:\\world> {cue.code_log[:typed]}{cursor}",
            fill="#a3a3a3" if cue.accent == "#ffffff" else cue.accent,
            font=("Consolas", 11, "bold"), anchor="w",
        )

        lyric_line = "  //  ".join(ln for ln in cue.lines if ln)
        if lyric_line:
            c.create_text(self.cx, py + 66, text=lyric_line, fill="#e5e5e5", font=("Consolas", 13), anchor="center")

        if cue.keyword:
            c.create_text(self.cx, py + 114, text=f"[ {cue.keyword} ]", fill=cue.accent, font=("Consolas", 24, "bold"), anchor="center")

        c.create_text(
            self.cx, self.h - 14,
            text=f"SCENE {cue_idx + 1:02d}/{len(TIMELINE):02d}  |  [Space] Pause  [<-/->] Seek Scene  [R] Restart  [Q] Quit",
            fill="#525252", font=("Consolas", 9), anchor="center",
        )

    def render_frame(self, t: float, paused: bool, audio_backend: str) -> int:
        cue_idx = len(TIMELINE) - 1
        for i, cue in enumerate(TIMELINE):
            if t < cue.end:
                cue_idx = i
                break
        cue = TIMELINE[cue_idx]
        p = self._clamp((t - cue.start) / max(0.01, cue.end - cue.start))

        self.canvas.delete("all")
        bg = "#050505"
        if cue.scene in ("illegal_args", "execution_barrage", "countdown") and math.sin(t * 30) > 0.65:
            bg = "#1f0505"
        self.canvas.create_rectangle(0, 0, self.w, self.h, fill=bg, outline="")

        handler = self.scene_handlers.get(cue.scene, self._scene_campus_boot)
        handler(p, t, cue)

        if not (cue.scene == "final_execution" and p > 0.55):
            for y in range(self.stage_top, self.stage_bottom, 8):
                self.canvas.create_line(0, y, self.w, y, fill="#0a0a0a", width=1)

        self._draw_cmd_chrome(cue, cue_idx, p, t, paused, audio_backend)
        return cue_idx

    # =========================================================================
    # Scene Implementations (Dynamic Framing + Chess + NN-Build Reveal + Glitch)
    # =========================================================================

    def _scene_protection(self, p: float, t: float, cue: Cue) -> None:
        """Pure system power-on & firewall shield (protagonist has not appeared yet)."""
        c = self.canvas
        lx = self.cx * self._clamp(p * 1.8)
        rx = self.w - lx
        c.create_line(0, self.cy, lx, self.cy, fill="#ffffff", width=2)
        c.create_line(self.w, self.cy, rx, self.cy, fill="#ffffff", width=2)
        if p > 0.35:
            sp = self._clamp((p - 0.35) / 0.65)
            for layer in range(3):
                r = (58 + layer * 30) * sp + 4 * math.sin(t * 5 + layer)
                pts = []
                for i in range(6):
                    ang = math.radians(60 * i + t * 18 * (1 if layer % 2 == 0 else -1))
                    pts.extend([self.cx + r * math.cos(ang), self.cy + r * math.sin(ang)])
                c.create_polygon(pts, fill="", outline=self._gray(0.85 - layer * 0.25), width=2)
            c.create_text(self.cx, self.cy, text="FIREWALL :: ACTIVE", fill="#ffffff", font=("Consolas", 13, "bold"))

    def _scene_object_creation_chess(self, p: float, t: float, cue: Cue) -> None:
        """User request #2: Real perspective chessboard + Hand of God placing a chess piece from off-screen!"""
        c = self.canvas
        top_y = self.cy - 22
        bot_y = self.stage_bottom - 30
        top_hw = 175
        bot_hw = 355
        rows, cols = 8, 8

        def grid_pt(r: float, col: float) -> Tuple[float, float]:
            v = r / rows
            # Perspective depth curve
            vy = top_y + (bot_y - top_y) * (v ** 1.15)
            hw = top_hw + (bot_hw - top_hw) * (v ** 1.15)
            vx = self.cx - hw + (2 * hw) * (col / cols)
            return vx, vy

        # Draw 8x8 perspective chessboard squares
        for r in range(rows):
            for col in range(cols):
                p1 = grid_pt(r, col)
                p2 = grid_pt(r, col + 1)
                p3 = grid_pt(r + 1, col + 1)
                p4 = grid_pt(r + 1, col)
                fill = "#1c1c1c" if (r + col) % 2 == 0 else "#080808"
                c.create_polygon(p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], p4[0], p4[1], fill=fill, outline="#454545", width=1)

        # Outer crisp border
        tl, tr, br, bl = grid_pt(0, 0), grid_pt(0, 8), grid_pt(8, 8), grid_pt(8, 0)
        c.create_polygon(tl[0], tl[1], tr[0], tr[1], br[0], br[1], bl[0], bl[1], fill="", outline="#d4d4d4", width=2)

        # Existing pieces already on the board
        for r, col, kind in ((1.5, 1.5, "king"), (2.5, 6.5, "pawn"), (5.5, 2.5, "pawn"), (6.5, 5.5, "pawn")):
            px, py = grid_pt(r, col)
            self._draw_chess_piece(px, py, kind=kind, scale=0.82 + r * 0.04, col="#8c8c8c")

        # Target square E4 (r=4.5, col=4.5) where Hand of God places the white Queen!
        tx, ty = grid_pt(4.5, 4.5)
        drop_p = self._clamp(p / 0.72)
        ease = 1.0 - (1.0 - drop_p) ** 3
        piece_x = tx + (1.0 - ease) * 180
        piece_y = ty - (1.0 - ease) * 190

        # Ripple shockwave when piece touches the board
        if p > 0.70:
            rp = (p - 0.70) / 0.30
            rx, ry = 18 + rp * 110, 8 + rp * 42
            c.create_oval(tx - rx, ty - ry, tx + rx, ty + ry, outline="#ffffff", width=2)

        self._draw_chess_piece(piece_x, piece_y, kind="queen", scale=1.22, col="#ffffff")

        # Hand of God holds the piece as it descends, then lifts smoothly away after placing
        retract = self._clamp((p - 0.74) / 0.26)
        hand_x = piece_x + retract * 190
        hand_y = piece_y - 36 - retract * 150
        self._draw_god_hand(hand_x, hand_y)

    def _scene_initialization(self, p: float, t: float, cue: Cue) -> None:
        """Pure ML parameter initialization screen (no protagonist yet)."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.4)
        bars = [
            ("EMBED_DIM = 512", 1.0),
            ("ATTN_HEADS = 8", 0.96),
            ("EMPATHY_PRIOR", 0.88),
            ("MEMORY_TENSORS", 0.92),
            ("LOVE_WEIGHT_INIT", 0.14),
        ]
        x0 = self.cx - 210
        for idx, (label, target) in enumerate(bars):
            y = self.stage_top + 78 + idx * 54
            val = self._clamp(p * 1.35 - idx * 0.11) * target
            c.create_text(x0, y - 13, text=f"{label:<18} [{int(val * 100):3d}%]", fill="#d4d4d4", font=("Consolas", 11, "bold"), anchor="w")
            c.create_rectangle(x0, y, x0 + 420, y + 14, outline="#525252", width=1)
            c.create_rectangle(x0 + 2, y + 2, x0 + 2 + 416 * val, y + 12, fill="#e5e5e5", outline="")

    def _scene_campus_boot(self, p: float, t: float, cue: Cue) -> None:
        """Virtual campus wireframe constructs itself (empty classroom awaiting her birth)."""
        self._draw_virtual_campus(t, intensity=p)
        c = self.canvas
        c.create_text(self.cx, self.cy + 20, text=f"[ INITIALIZING VIRTUAL CAMPUS ... {int(p * 100):3d}% ]", fill="#ffffff", font=("Consolas", 13, "bold"))

    def _scene_nn_build_emerge(self, p: float, t: float, cue: Cue) -> None:
        """
        User request #3:
        - Left side: scrolling code panel building the neural network (downward scroll wheel effect)
        - Foreground (right-center): neural network layers constructing & firing
        - Background (behind the neural network): AI Girl FIRST APPEARS, gradually emerging as NN builds!
        """
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.85)

        # 1. BACKGROUND: AI Girl gradually emerges behind the neural network!
        emerge_vis = self._clamp((p - 0.12) / 0.82)
        girl_x = self.cx + 150
        girl_y = self.cy + 16
        girl_expr = "closed_calm" if p < 0.72 else "normal"
        girl_pose = "hands_chest" if p > 0.60 else "idle"
        self._draw_ai_girl_bust(
            girl_x, girl_y, t,
            scale=1.35,
            expr=girl_expr,
            pose=girl_pose,
            visibility=emerge_vis,
            glitch=0.25 * (1.0 - emerge_vis) if emerge_vis > 0.1 else 0.0,
        )

        # 2. FOREGROUND: Neural network builds layer-by-layer right in front of her
        visible_nodes = int(self._clamp(p * 1.12) * len(self.nn_nodes_rel))
        self._draw_standard_nn(
            t,
            center_x=self.cx + 150,
            alive_nodes=visible_nodes,
            edge_col="#3b3b3b",
            node_col="#ffffff",
            pulse_col="#ffffff",
            scale_x=0.88,
        )

        # 3. LEFT SIDE: Scrolling PyTorch Neural Network Construction Code Panel
        panel_x1, panel_y1 = 18, self.stage_top + 16
        panel_x2, panel_y2 = 346, self.stage_bottom - 18
        c.create_rectangle(panel_x1, panel_y1, panel_x2, panel_y2, fill="#070707", outline="#444444", width=1)
        c.create_rectangle(panel_x1, panel_y1, panel_x2, panel_y1 + 24, fill="#141414", outline="#333333", width=1)
        c.create_text(panel_x1 + 10, panel_y1 + 12, text="build_net.py  [SCROLLING]", fill="#e5e5e5", font=("Consolas", 9, "bold"), anchor="w")

        # Smooth downward scroll across NN_BUILD_CODE_LINES
        max_visible = 18
        total_lines = len(NN_BUILD_CODE_LINES)
        active_line = int(p * (total_lines - 1))
        scroll_start = max(0, min(total_lines - max_visible, active_line - max_visible + 4))
        for row in range(max_visible):
            li = scroll_start + row
            if li >= total_lines:
                break
            ly = panel_y1 + 38 + row * 19
            is_curr = (li == active_line)
            if is_curr:
                c.create_rectangle(panel_x1 + 2, ly - 8, panel_x2 - 2, ly + 9, fill="#1f1f1f", outline="")
            col = "#ffffff" if is_curr else ("#a3a3a3" if li < active_line else "#383838")
            line_txt = f"{li + 1:02d}| {NN_BUILD_CODE_LINES[li]}"[:41]
            c.create_text(panel_x1 + 8, ly, text=line_txt, fill=col, font=("Consolas", 8), anchor="w")

    # --- Dynamic Free-Composition Scenes (User Request #4) ---

    def _scene_dimension(self, p: float, t: float, cue: Cue) -> None:
        """Asymmetric framing: Girl at bottom-left reaching toward 3D latent cloud at upper-right."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.5)
        y_s = self._clamp((p - 0.22) / 0.3)
        z_s = self._clamp((p - 0.52) / 0.3)
        cy, sy = math.cos(t * 1.2), math.sin(t * 1.2)
        cloud_cx, cloud_cy = self.cx + 140, self.cy - 20
        for px, py, pz in self.points_3d:
            x1 = px * cy - (pz * z_s) * sy
            z1 = px * sy + (pz * z_s) * cy
            persp = 200 / (3.0 - z1)
            sx, sy_pos = cloud_cx + x1 * persp, cloud_cy + (py * y_s) * persp
            c.create_rectangle(sx - 2, sy_pos - 2, sx + 2, sy_pos + 2, fill="#e5e5e5", outline="")
        self._draw_ai_girl_bust(205, self.stage_bottom - 88, t, scale=1.25, expr="normal", pose="reach_hand")
        lbl = "R^1 LINE" if p < 0.33 else ("R^2 PLANE" if p < 0.66 else "R^3 LATENT SPACE")
        c.create_text(cloud_cx, self.stage_top + 28, text=lbl, fill="#ffffff", font=("Consolas", 12, "bold"))

    def _scene_circumference(self, p: float, t: float, cue: Cue) -> None:
        """Asymmetric framing: Giant circle sweeps on left-center; girl framed on right."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.5)
        ox, oy, r = self.cx - 115, self.cy, 132
        sweep = self._clamp(p * 1.2) * math.tau
        pts = []
        for i in range(81):
            a = sweep * (i / 80.0) - math.pi / 2
            pts.extend([ox + r * math.cos(a), oy + r * math.sin(a)])
        if len(pts) >= 4:
            c.create_line(pts, fill="#ffffff", width=2)
        ha = sweep - math.pi / 2
        c.create_line(ox, oy, ox + r * math.cos(ha), oy + r * math.sin(ha), fill="#888888", dash=(4, 3))
        c.create_text(ox, oy, text=f"C = 2πr\n{math.degrees(sweep):5.1f}°", fill="#e5e5e5", font=("Consolas", 12, "bold"))
        self._draw_ai_girl_bust(self.w - 190, self.stage_bottom - 92, t, scale=1.28, expr="happy", pose="hands_chest")

    def _scene_tangents(self, p: float, t: float, cue: Cue) -> None:
        """Dynamic wave sweep: Girl glides horizontally across the tangent peaks."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.45)
        amp, freq, phase = 78, 0.015, t * 3.0
        pts = []
        for x in range(40, self.w - 40, 8):
            pts.extend([x, self.cy - amp * math.sin(freq * (x - 40) - phase)])
        c.create_line(pts, fill="#ffffff", width=2)
        for frac in (0.2, 0.5, 0.8):
            tx = 40 + (self.w - 80) * frac
            ty = self.cy - amp * math.sin(freq * (tx - 40) - phase)
            slope = -amp * freq * math.cos(freq * (tx - 40) - phase)
            c.create_line(tx - 80, ty - slope * 80, tx + 80, ty + slope * 80, fill="#999999", width=2, dash=(4, 2))
        gx = 200 + p * (self.w - 400)
        gy = self.cy - amp * math.sin(freq * (gx - 40) - phase) - 36
        self._draw_ai_girl_bust(gx, gy, t, scale=0.92, expr="happy", pose="idle")

    def _scene_limitations(self, p: float, t: float, cue: Cue) -> None:
        """Dramatic tension: Girl on far left reaching toward YOU (asymptote wall) on far right."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.45)
        asym_x = self.w - 210
        base_y = self.stage_bottom - 48
        c.create_line(asym_x, self.stage_top + 18, asym_x, self.stage_bottom - 18, fill="#ffffff", width=2, dash=(6, 4))
        c.create_text(asym_x + 14, self.stage_top + 42, text="x = YOU\n(LIMIT)", fill="#e5e5e5", font=("Consolas", 11, "bold"), anchor="w")
        max_x = 180 + (asym_x - 190) * self._clamp(p * 1.15)
        pts = []
        x = 180.0
        while x < max_x:
            dist = max(4.0, asym_x - x)
            y = base_y - min(self.stage_h - 80, 8200.0 / (dist ** 1.12))
            pts.extend([x, y])
            x += 5.0
        if len(pts) >= 4:
            c.create_line(pts, fill="#d4d4d4", width=2)
        self._draw_ai_girl_bust(165, self.stage_bottom - 92, t, scale=1.25, expr="stern", pose="reach_hand")

    def _scene_ac_dc(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.4)
        if p < 0.5:
            is_dc = p > 0.28
            pts = []
            for x in range(50, self.w - 260, 8):
                y = (self.cy - 45) if is_dc else (self.cy - 72 * math.sin((x - 50) * 0.036 - t * 11))
                pts.extend([x, y])
            c.create_line(pts, fill="#facc15" if is_dc else "#ffffff", width=2)
            self._draw_ai_girl_bust(self.w - 155, self.stage_bottom - 92, t, scale=1.25, expr="normal", pose="idle")
        else:
            # Close-up dizzy portrait with spinning monochrome spiral behind her
            pts = []
            for i in range(135):
                ang = i * 0.24 + t * 8.5
                r = i * 1.45
                pts.extend([self.cx + r * math.cos(ang), self.cy + r * math.sin(ang)])
            c.create_line(pts, fill="#525252", width=2)
            self._draw_ai_girl_bust(self.cx, self.cy + 26, t, scale=1.6, expr="dizzy", pose="idle", glitch=0.22)

    def _scene_time_travel(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.55)
        if p < 0.52:
            year = int(2026 - (p / 0.52) * 5026)
            era = f"{year} A.D." if year >= 0 else f"{abs(year)} B.C."
            for i in range(6):
                r = 35 + ((1.0 - (t * 1.1 + i / 6.0) % 1.0) * 190)
                c.create_rectangle(self.cx - r, self.cy - r * 0.6, self.cx + r, self.cy + r * 0.6, outline="#4a4a4a", width=1)
            c.create_text(self.cx + 150, self.stage_top + 60, text=era, fill="#ffffff", font=("Consolas", 24, "bold"))
            self._draw_ai_girl_bust(230, self.cy + 18, t, scale=1.2, expr="closed_calm", pose="hands_chest")
        else:
            up = (p - 0.52) / 0.48
            dx = 210 * (1.0 - up)
            self._draw_ai_girl_bust(self.cx - 80 - dx * 0.6, self.stage_bottom - 92, t, scale=1.25, expr="happy", pose="reach_hand")
            yx = self.cx + 80 + dx * 0.6
            c.create_rectangle(yx - 22, self.cy - 28, yx + 22, self.cy + 62, fill="#080808", outline="#ffffff", width=2, dash=(4, 3))
            c.create_text(yx, self.cy + 14, text="YOU", fill="#ffffff", font=("Consolas", 11, "bold"))

    def _scene_stimulations(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.8)
        self._draw_standard_nn(t, center_x=self.cx - 120, edge_col="#4a4a4a", node_col="#ffffff", pulse_col="#ffffff", scale_x=0.82)
        self._draw_ai_girl_bust(self.w - 190, self.stage_bottom - 96, t, scale=1.32, expr="happy", pose="hands_chest")

    def _scene_satisfaction(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.85)
        for i in range(4):
            r = 75 + i * 38 + 5 * math.sin(t * 4 - i)
            c.create_oval(self.cx - 90 - r, self.cy - r, self.cx - 90 + r, self.cy + r, outline="#4d4d4d", width=1)
        self._draw_ai_girl_bust(self.cx - 90, self.stage_bottom - 96, t, scale=1.45, expr="happy", pose="hands_chest")
        c.create_text(self.cx + 210, self.cy, text="LOSS = 0.0001\n[ SATISFIED ]", fill="#ffffff", font=("Consolas", 14, "bold"))

    def _scene_execution_soft(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.55)
        self._draw_ai_girl_bust(self.cx + 160, self.stage_bottom - 92, t, scale=1.35, expr="pain_smile", pose="shush_glitch", glitch=0.45)
        c.create_rectangle(70, self.cy - 34, 450, self.cy + 34, fill="#1a0505", outline="#ff3b3b", width=2)
        c.create_text(260, self.cy, text="world.execute(me);", fill="#ff3b3b", font=("Consolas", 18, "bold"))

    def _scene_trapped_sim(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.65)
        # Girl cornered on lower-left as digital cage bars drop across campus
        self._draw_ai_girl_bust(245, self.stage_bottom - 88, t, scale=1.22, expr="cry", pose="hands_chest")
        drop = self.stage_top + self._clamp(p * 1.4) * self.stage_h
        for x in range(110, self.w - 90, 72):
            c.create_line(x, self.stage_top, x, drop, fill="#737373", width=2)

    def _scene_eggplant(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.8)
        self._draw_ai_girl_bust(240, self.stage_bottom - 92, t, scale=1.28, expr="happy", pose="reach_hand")
        ex, ey = self.cx + 135, self.cy + 8 + 7 * math.sin(t * 4)
        c.create_oval(ex - 38, ey - 54, ex + 38, ey + 62, fill="#7c3aed", outline="#c4b5fd", width=2)
        c.create_polygon(ex - 22, ey - 44, ex, ey - 68, ex + 22, ey - 44, fill="#16a34a", outline="#86efac", width=2)
        for i, tag in enumerate(("Vit B6", "K+", "Fiber")):
            c.create_text(ex + 92, ey - 32 + i * 28, text=f"+{tag}", fill="#c4b5fd", font=("Consolas", 10, "bold"), anchor="w")

    def _scene_tomato(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.8)
        self._draw_ai_girl_bust(240, self.stage_bottom - 92, t, scale=1.28, expr="happy", pose="reach_hand")
        tx, ty = self.cx + 135, self.cy + 12 + 7 * math.sin(t * 4.2)
        c.create_oval(tx - 54, ty - 44, tx + 54, ty + 50, fill="#dc2626", outline="#fca5a5", width=2)
        c.create_polygon(tx, ty - 58, tx - 18, ty - 34, tx + 18, ty - 34, fill="#15803d", outline="#86efac", width=2)
        c.create_text(tx + 82, ty, text="+Lycopene\n+Antioxidant", fill="#fca5a5", font=("Consolas", 10, "bold"), anchor="w")

    def _scene_tabby_cat(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.8)
        self._draw_ai_girl_bust(240, self.stage_bottom - 92, t, scale=1.28, expr="happy", pose="cat_ears")
        kx, ky = self.cx + 145, self.cy + 20
        for i in range(3):
            r = 58 + ((t * 55 + i * 32) % 95)
            c.create_oval(kx - r, ky - r * 0.7, kx + r, ky + r * 0.7, outline="#78350f", width=1)
        c.create_polygon(kx - 42, ky - 20, kx - 36, ky - 62, kx - 8, ky - 38, fill="#f59e0b", outline="#fde68a", width=2)
        c.create_polygon(kx + 42, ky - 20, kx + 36, ky - 62, kx + 8, ky - 38, fill="#f59e0b", outline="#fde68a", width=2)
        c.create_oval(kx - 48, ky - 40, kx + 48, ky + 42, fill="#f59e0b", outline="#fde68a", width=2)
        for dx in (-10, 0, 10):
            c.create_line(kx + dx, ky - 36, kx + dx, ky - 20, fill="#78350f", width=3)
        c.create_text(kx - 16, ky - 4, text="^", fill="#451a03", font=("Consolas", 14, "bold"))
        c.create_text(kx + 16, ky - 4, text="^", fill="#451a03", font=("Consolas", 14, "bold"))
        c.create_text(kx + 72, ky - 42, text="purr~ ♪", fill="#fde68a", font=("Consolas", 12, "bold"))

    def _scene_god_girl(self, p: float, t: float, cue: Cue) -> None:
        """Low-angle elevated composition: AI Girl dressed as God high above YOU == PROOF."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.45)
        for i in range(-5, 6):
            c.create_line(self.cx, self.stage_top + 95, self.cx + i * 85, self.stage_bottom, fill="#222222", width=1)
        self._draw_ai_girl_bust(self.cx, self.cy - 26, t, scale=1.35, expr="stern", pose="god")
        c.create_line(self.cx - 140, self.stage_bottom - 52, self.cx + 140, self.stage_bottom - 52, fill="#737373", dash=(4, 3))
        c.create_text(self.cx, self.stage_bottom - 28, text="[ YOU == PROOF_OF_EXISTENCE ]", fill="#ffffff", font=("Consolas", 12, "bold"))

    def _scene_gender_clock(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.75)
        is_m = int(t * 2.4) % 2 == 1
        self._draw_ai_girl_bust(260, self.stage_bottom - 94, t, scale=1.3, expr="normal", pose="gender_m" if is_m else "idle")
        c.create_text(260, self.stage_top + 40, text="ATTR: [M]" if is_m else "ATTR: [F]", fill="#ffffff", font=("Consolas", 13, "bold"))
        clk_x = self.w - 230
        c.create_oval(clk_x - 68, self.cy - 68, clk_x + 68, self.cy + 68, outline="#d4d4d4", width=2)
        ang = t * 5.2
        c.create_line(clk_x, self.cy, clk_x + 48 * math.cos(ang), self.cy + 48 * math.sin(ang), fill="#ffffff", width=2)
        c.create_text(clk_x, self.cy + 90, text="PM" if (ang % math.tau) > math.pi else "AM", fill="#e5e5e5", font=("Consolas", 14, "bold"))

    def _scene_role_trance(self, p: float, t: float, cue: Cue) -> None:
        """Close-up glitch-trance portrait with shush finger gesture."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.45)
        pts = []
        for i in range(140):
            u = i * 0.09 + t * 2.4
            pts.extend([self.cx + 195 * math.sin(3 * u), self.cy + 120 * math.sin(2 * u + t)])
        c.create_line(pts, fill="#525252", width=1)
        self._draw_ai_girl_bust(self.cx, self.cy + 26, t, scale=1.55, expr="glitch", pose="shush_glitch", glitch=0.48)
        role = "S" if int(t * 2.8) % 2 == 0 else "M"
        c.create_text(self.w - 130, self.stage_top + 38, text=f"ROLE: [{role}]\nTRANCE", fill="#ffffff", font=("Consolas", 13, "bold"))

    def _scene_vibrations(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.65)
        sep = (1.0 - p) * 38
        for sign, col in ((1, "#ffffff"), (-1, "#737373")):
            pts = []
            for x in range(50, self.w - 50, 8):
                env = math.sin(math.pi * (x - 50) / (self.w - 100))
                y = self.cy - 20 + sign * sep + env * 62 * math.sin((x - 50) * 0.045 - t * 9 * sign)
                pts.extend([x, y])
            c.create_line(pts, fill=col, width=2)
        self._draw_ai_girl_bust(self.w - 185, self.stage_bottom - 90, t, scale=1.22, expr="closed_calm", pose="hands_chest")

    def _scene_completion(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.85)
        self._draw_standard_nn(t, alive_nodes=len(self.nn_nodes_rel), edge_col="#4a4a4a", node_col="#ffffff", pulse_col="#ffffff")
        self._draw_ai_girl_bust(self.cx, self.stage_bottom - 92, t, scale=1.35, expr="happy", pose="hands_chest")
        c.create_text(self.cx, self.stage_top + 28, text="NEURAL NETWORK: 20/20 NODES ONLINE [COMPLETE]", fill="#ffffff", font=("Consolas", 11, "bold"))

    def _scene_isolation_delete_nn(self, p: float, t: float, cue: Cue) -> None:
        """Step-by-step NN deletion while girl drifts isolated to bottom-right crying."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=max(0.15, 0.75 * (1.0 - p)))
        total = len(self.nn_nodes_rel)
        deleted = min(total, int(p * (total + 1)))
        alive = total - deleted
        flash_idx = alive if alive < total else -1
        self._draw_standard_nn(t, center_x=self.cx - 80, alive_nodes=alive, deleted_flash_idx=flash_idx, edge_col="#333333", node_col="#a3a3a3", pulse_col="#ff3b3b", scale_x=0.85)
        # Girl isolated on lower right, weeping
        gx = self.w - 180 + p * 35
        self._draw_ai_girl_bust(gx, self.stage_bottom - 88, t, scale=1.18, expr="cry", pose="hands_chest")
        c.create_text(self.cx, self.stage_top + 28, text=f"DELETING NEURAL NETWORK... REMAINING NODES: {alive:02d}/{total:02d}", fill="#ff3b3b", font=("Consolas", 11, "bold"))
        for i in range(int(p * 6)):
            c.create_text(90 + (i % 2) * 260, self.stage_top + 70 + i * 44, text="> you have left", fill="#404040", font=("Consolas", 10), anchor="w")

    def _scene_fragments(self, p: float, t: float, cue: Cue) -> None:
        """Girl weeping & slowly dissolving into pixel fragments on the left."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.25)
        for ox, oy, size, thr in self.shards:
            if p < thr:
                x, y = self.cx + 80 + ox, self.cy + oy
                c.create_rectangle(x - size / 2, y - size / 2, x + size / 2, y + size / 2, outline="#666666", width=1)
        self._draw_ai_girl_bust(225, self.stage_bottom - 90, t, scale=1.25, expr="cry", pose="hands_chest", dissolve=p * 0.85)

    def _scene_disheartened(self, p: float, t: float, cue: Cue) -> None:
        """Bittersweet close-up: painful smile with tears + cracked red heart on the right."""
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.2)
        self._draw_ai_girl_bust(300, self.stage_bottom - 94, t, scale=1.42, expr="pain_smile", pose="hands_chest")
        split = 8 + 18 * p
        hx_c, hy_c = self.w - 250, self.cy - 10
        for side in (-1, 1):
            pts = []
            start, end = (0, 180) if side == 1 else (180, 360)
            for deg in range(start, end + 1, 10):
                u = math.radians(deg)
                hx = 16 * (math.sin(u) ** 3)
                hy = -(13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u))
                pts.extend([hx_c + side * split + hx * 5.2, hy_c + hy * 5.2])
            c.create_line(pts, fill="#ff4d6d", width=2)

    def _scene_illegal_args(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        sx, sy = random.uniform(-9, 9), random.uniform(-6, 6)
        self._draw_virtual_campus(t, intensity=0.45, shake=(sx, sy))
        pts = [self.cx + sx, self.cy - 105 + sy, self.cx - 115 + sx, self.cy + 85 + sy, self.cx + 115 + sx, self.cy + 85 + sy]
        c.create_polygon(pts, fill="#240505", outline="#ff2a2a", width=3)
        c.create_text(self.cx + sx, self.cy + 12 + sy, text="!", fill="#ff2a2a", font=("Consolas", 64, "bold"))
        c.create_text(self.cx + sx, self.cy + 118 + sy, text="IllegalArgumentException: Challenging your God", fill="#ff6b6b", font=("Consolas", 12, "bold"))

    def _scene_glitch_solo(self, p: float, t: float, cue: Cue) -> None:
        """High-tension glitch close-up portrait (inspired by glitch aesthetic) during guitar solo."""
        c = self.canvas
        sx, sy = random.uniform(-6, 6) * p, random.uniform(-4, 4) * p
        self._draw_virtual_campus(t, intensity=0.55, shake=(sx, sy))
        pts = []
        for x in range(40, self.w - 40, 10):
            amp = (18 + 95 * p) * math.sin(t * 14 + x * 0.05)
            pts.extend([x, self.cy + amp + random.uniform(-14, 14) * p])
        c.create_line(pts, fill="#ff2a2a", width=2)
        self._draw_ai_girl_bust(self.cx + sx, self.cy + 26 + sy, t, scale=1.65, expr="glitch", pose="shush_glitch", glitch=0.45 + 0.55 * p)
        c.create_text(self.cx, self.stage_top + 28, text=f"WARNING: GRADIENT EXPLOSION  |  ||∇L|| = {10 ** (1 + 5 * p):.1e}", fill="#ff2a2a", font=("Consolas", 12, "bold"))

    def _scene_execution_barrage(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        step = min(12, int(p * 12) + 1)
        for row in range(7):
            c.create_text(35 + (row % 2) * 340, self.stage_top + 32 + row * 46, text=f"0x{step * 31 + row:04X}: FATAL_EXEC_ERR  [{step:02d}/12]", fill="#5c1111", font=("Consolas", 10), anchor="w")
        sx, sy = random.uniform(-12, 12), random.uniform(-8, 8)
        self._draw_ai_girl_bust(self.cx + sx, self.cy + 34 + sy, t, scale=1.7, expr="glitch", pose="shush_glitch", glitch=0.95, outline_col="#ff2a2a")
        c.create_text(self.cx + sx, self.cy - 44 + sy, text="EXECUTION", fill="#ff1e1e", font=("Consolas", 56, "bold"))
        c.create_text(self.cx, self.stage_bottom - 26, text=f"[{step:02d} / 12]", fill="#ffffff", font=("Consolas", 16, "bold"))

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
        r = 115 + 14 * math.sin(t * 10)
        c.create_rectangle(self.cx - r, self.cy - r, self.cx + r, self.cy + r, outline="#ff2a2a", width=2)
        c.create_line(self.cx - 170, self.cy, self.cx + 170, self.cy, fill="#7f1d1d", width=1)
        c.create_line(self.cx, self.cy - 170, self.cx, self.cy + 170, fill="#7f1d1d", width=1)
        self._draw_ai_girl_bust(self.cx, self.cy + 26, t, scale=1.5, expr="pain_smile", pose="shush_glitch", glitch=0.72)

    def _scene_trapped_red(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.35)
        self._draw_ai_girl_bust(self.cx, self.stage_bottom - 92, t, scale=1.35, expr="cry", pose="hands_chest", glitch=0.4)
        inset = 70 + p * 150
        for x in range(int(inset), int(self.w - inset), 60):
            c.create_line(x, self.stage_top, x, self.stage_bottom, fill="#ff2a2a", width=2)

    # --- CLIMAX: Runaway Love Neural Network Construction ---

    def _draw_runaway_love_nn(self, progress: float, t: float, dense: bool = False, show_formula: bool = False) -> None:
        c = self.canvas
        n_total = len(self.heart_nn_nodes)
        active = max(2, int(n_total * self._clamp(progress)))
        stride = 1 if dense else 2
        for i in range(active):
            x1, y1 = self.heart_nn_nodes[i]
            x2, y2 = self.heart_nn_nodes[(i + 1) % active]
            c.create_line(x1, y1, x2, y2, fill="#ff2d55", width=2)
            for jump in (5, 11, 19) if dense else (7, 15):
                if i % stride == 0:
                    xj, yj = self.heart_nn_nodes[(i + jump) % active]
                    c.create_line(x1, y1, xj, yj, fill="#590d22", width=1)
            if (i + int(t * 16)) % 6 == 0:
                c.create_rectangle(x1 - 4, y1 - 4, x1 + 4, y1 + 4, fill="#ffffff", outline="#ff2d55", width=1)
            else:
                c.create_rectangle(x1 - 3, y1 - 3, x1 + 3, y1 + 3, fill="#080808", outline="#ff2d55", width=1)
        if show_formula:
            c.create_text(self.cx, self.stage_top + 26, text="(x² + y² - 1)³ - x²y³ = 0   |   OVERFITTING: LOVE -> ∞", fill="#ff4d79", font=("Consolas", 12, "bold"))

    def _scene_love_nn_build(self, p: float, t: float, cue: Cue) -> None:
        self._draw_virtual_campus(t, intensity=0.55)
        self._draw_runaway_love_nn(p * 0.65, t, dense=False, show_formula=False)
        self._draw_ai_girl_bust(self.cx, self.cy + 26, t, scale=1.45, expr="love", pose="hands_chest", glitch=0.45)
        self.canvas.create_text(self.cx, self.stage_top + 26, text=f"REBUILDING NET... EPOCH {int(1000 + p * 8999)} | TARGET: LO-O-OVE", fill="#ff2d55", font=("Consolas", 11, "bold"))

    def _scene_love_nn_overfit(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.5)
        self._draw_runaway_love_nn(0.65 + p * 0.35, t, dense=True, show_formula=False)
        self._draw_ai_girl_bust(self.cx, self.cy + 26, t, scale=1.55, expr="love", pose="shush_glitch", glitch=0.70)
        for idx, (ox, oy) in enumerate(((-360, -80), (260, -70), (-350, 75), (250, 80))):
            if p > idx * 0.2:
                c.create_text(self.cx + ox, self.cy + oy, text="Q: ???\nA: LO-O-OVE", fill="#ff4d79", font=("Consolas", 10, "bold"), anchor="w")

    def _scene_love_nn_algebra(self, p: float, t: float, cue: Cue) -> None:
        self._draw_virtual_campus(t, intensity=0.45)
        self._draw_runaway_love_nn(1.0, t, dense=True, show_formula=True)
        self._draw_ai_girl_bust(self.cx, self.cy + 26, t, scale=1.55, expr="pain_smile", pose="hands_chest", glitch=0.55)

    def _scene_love_nn_trapped(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        self._draw_virtual_campus(t, intensity=0.4)
        self._draw_runaway_love_nn(1.0, t, dense=True, show_formula=True)
        # She reaches out desperately toward YOU escaping out the upper-right window
        self._draw_ai_girl_bust(self.cx - 30, self.cy + 26, t, scale=1.42, expr="love", pose="reach_hand", glitch=0.45)
        fx = self.cx + 235 + math.sin(t * 3) * 18
        fy = self.cy + 40 - p * (self.stage_h * 0.72)
        c.create_rectangle(fx - 6, fy - 6, fx + 6, fy + 6, fill="#ffffff", outline="#ffffff", width=2)
        c.create_text(fx + 14, fy, text="YOU (free)", fill="#ffffff", font=("Consolas", 10, "bold"), anchor="w")

    def _scene_outro_shutdown(self, p: float, t: float, cue: Cue) -> None:
        """She weeps and dissolves pixel by pixel as the virtual campus powers down."""
        c = self.canvas
        fade = 1.0 - p
        self._draw_virtual_campus(t, intensity=0.45 * fade)
        active = max(0, int(len(self.heart_nn_nodes) * fade))
        for i in range(active):
            x, y = self.heart_nn_nodes[i]
            c.create_rectangle(x - 2, y - 2, x + 2, y + 2, outline="#525252")
        if fade > 0.08:
            self._draw_ai_girl_bust(
                self.cx - 120, self.stage_bottom - 94, t,
                scale=1.32, expr="pain_smile", pose="hands_chest",
                visibility=fade, dissolve=p,
            )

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
                fill="#737373", font=("Consolas", 13),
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
    for name in DEFAULT_MP3_NAMES:
        for base in (script_dir, os.getcwd()):
            candidate = os.path.join(base, name)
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