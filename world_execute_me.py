#!/usr/bin/env python3
"""
world.execute(me); — Interactive Lyric Animation in Python
==========================================================
Zero external dependencies (uses Python's built-in tkinter, math, random, time).
Also includes a terminal fallback mode (`python "world_execute(me).py" --cli`).

Controls (GUI mode):
  Space       : Pause / Resume
  Left / Right: Previous / Next lyric scene
  Up / Down   : Speed up / Slow down playback
  R           : Restart animation
  Q / Esc     : Quit
"""

import math
import random
import sys
import time
from dataclasses import dataclass
from typing import List, Tuple

try:
    import tkinter as tk
    HAS_TK = True
except ImportError:
    HAS_TK = False


# =============================================================================
# Timeline & Lyrics Definition
# =============================================================================

@dataclass
class Cue:
    duration: float
    lines: List[str]
    keyword: str
    scene: str
    code_log: str
    accent: str = "#00f0ff"


TIMELINE: List[Cue] = [
    Cue(
        4.2,
        ["Switch on the power line", "Remember to put on"],
        "PROTECTION",
        "protection",
        "power.switch_on(); me.equip(PROTECTION)",
        "#00f0ff",
    ),
    Cue(
        4.0,
        ["Lay down your pieces", "And let's begin"],
        "OBJECT CREATION",
        "object_creation",
        "me = Lovable('me', 0, True, -1, False)",
        "#38bdf8",
    ),
    Cue(
        3.6,
        ["Fill in my data parameters"],
        "INITIALIZATION",
        "initialization",
        "me.init_parameters(emotion=1.0, devotion=float('inf'))",
        "#22d3ee",
    ),
    Cue(
        4.0,
        ["Set up our new world", "And let's begin the"],
        "SIMULATION",
        "simulation",
        "world = World(5); world.add_thing(me); world.start()",
        "#00f0ff",
    ),
    Cue(
        4.0,
        ["If I'm a set of points", "Then I will give you my"],
        "DIMENSION",
        "dimension",
        "if isinstance(me, PointSet): you.add_attribute(me.dimensions)",
        "#38bdf8",
    ),
    Cue(
        4.0,
        ["If I'm a circle", "Then I will give you my"],
        "CIRCUMFERENCE",
        "circumference",
        "if isinstance(me, Circle): you.add_attribute(me.circumference)",
        "#60a5fa",
    ),
    Cue(
        4.2,
        ["If I'm a sine wave", "Then you can sit on all my"],
        "TANGENTS",
        "tangents",
        "if isinstance(me, SineWave): you.add_action('sit', me.tangent(x))",
        "#c084fc",
    ),
    Cue(
        4.2,
        ["If I approach infinity", "Then you can be my"],
        "LIMITATIONS",
        "limitations",
        "if me.approaches(math.inf): me.set_limit(you)",
        "#f472b6",
    ),
    Cue(
        4.6,
        ["Switch my current", "To AC to DC", "And then blind my vision", "So dizzy so dizzy"],
        "AC -> DC",
        "ac_dc",
        "me.toggle_current('AC' -> 'DC'); me.can_see(False)  # dizzy",
        "#facc15",
    ),
    Cue(
        4.6,
        ["Oh we can travel", "To A.D to B.C", "And we can unite", "So deeply so deeply"],
        "A.D -> B.C",
        "time_travel",
        "world.time_travel('A.D', 'B.C'); world.unite(me, you)",
        "#a78bfa",
    ),
    Cue(
        3.6,
        ["If I can", "If i can give you all the"],
        "STIMULATIONS",
        "stimulations",
        "if me.give(you, STIMULATIONS):",
        "#f472b6",
    ),
    Cue(
        3.6,
        ["Then I can", "Then I can be your only"],
        "SATISFACTION",
        "satisfaction",
        "    you.set_satisfaction(me)",
        "#34d399",
    ),
    Cue(
        3.6,
        ["If I can make you happy", "I will run the"],
        "EXECUTION",
        "execution_soft",
        "if you.is_happy(): world.execute(me)",
        "#fb7185",
    ),
    Cue(
        4.0,
        ["Though we are trapped", "In this strange strange"],
        "SIMULATION",
        "trapped_sim",
        "while world.trapped(me, you): continue  # strange simulation",
        "#38bdf8",
    ),
    Cue(
        3.8,
        ["If I'm an eggplant", "Then I will give you my"],
        "NUTRIENTS",
        "eggplant",
        "if isinstance(me, Eggplant): you.add(me.nutrients)",
        "#a855f7",
    ),
    Cue(
        3.8,
        ["If I'm a tomato", "Then I will give you"],
        "ANTIOXIDANTS",
        "tomato",
        "if isinstance(me, Tomato): you.add(me.antioxidants)",
        "#ef4444",
    ),
    Cue(
        4.0,
        ["If I'm a tabby cat", "Then I will purr for your"],
        "ENJOYMENT",
        "tabby_cat",
        "if isinstance(me, TabbyCat): me.purr()  # enjoyment++",
        "#fb923c",
    ),
    Cue(
        4.2,
        ["If I'm the only god", "Then you're the proof of my"],
        "EXISTENCE",
        "god_existence",
        "if world.god == me: assert you.proves(me.existence)",
        "#fde047",
    ),
    Cue(
        4.4,
        ["Switch my gender", "To F to M", "And then do whatever", "From AM to PM"],
        "F -> M  |  AM -> PM",
        "gender_clock",
        "me.toggle_gender('F', 'M'); world.loop('AM', 'PM')",
        "#e879f9",
    ),
    Cue(
        4.4,
        ["Oh my switch role", "To S to M", "So we can enter", "The trance, the trance"],
        "S -> M  |  TRANCE",
        "role_trance",
        "me.toggle_role('S', 'M'); world.enter_trance(me, you)",
        "#c084fc",
    ),
    Cue(
        3.6,
        ["If I can", "If I can feel your"],
        "VIBRATIONS",
        "vibrations",
        "if me.feel(you.vibrations):",
        "#22d3ee",
    ),
    Cue(
        3.8,
        ["Then I can", "Then I can finally be"],
        "COMPLETION",
        "completion",
        "    me.status = COMPLETE  # 100%",
        "#34d399",
    ),
    Cue(
        5.8,
        [
            "Though you have left",
            "You have left / You have left",
            "You have left / You have left",
            "You have left me in",
        ],
        "ISOLATION",
        "isolation",
        "world.remove_thing(you)  # Warning: me is alone",
        "#64748b",
    ),
    Cue(
        4.0,
        ["If I can", "If I can erase all the pointless"],
        "FRAGMENTS",
        "fragments",
        "me.erase_memory(filter='pointless_fragments')",
        "#94a3b8",
    ),
    Cue(
        4.2,
        ["Then maybe", "Then maybe you won't leave me so"],
        "DISHEARTENED",
        "disheartened",
        "me.emotion = 'DISHEARTENED'  # heart.integrity = 12%",
        "#f43f5e",
    ),
    Cue(
        3.8,
        ["Challenging your God", "You have made some"],
        "ILLEGAL ARGUMENTS",
        "illegal_args",
        "raise IllegalArgumentException('Challenging your God')",
        "#ff2a2a",
    ),
    Cue(
        5.2,
        ["EXECUTION × 12"],
        "EXECUTION",
        "execution_barrage",
        "for _ in range(12): world.execute(me)  # CRITICAL",
        "#ff1e1e",
    ),
    Cue(
        4.2,
        ["EIN  ·  DOS  ·  TROIS  ·  NE  ·  FEM  ·  LIU"],
        "EXECUTION",
        "countdown",
        "countdown(['EIN','DOS','TROIS','NE','FEM','LIU']) -> EXECUTE",
        "#ff2a2a",
    ),
    Cue(
        3.6,
        ["If I can", "If I can give them all the"],
        "EXECUTION",
        "execution_chorus",
        "world.execute_all(targets=world.things)",
        "#ff3b5c",
    ),
    Cue(
        3.6,
        ["Then I can", "Then I can be your only"],
        "EXECUTION",
        "execution_chorus",
        "you.only_execution = me",
        "#ff3b5c",
    ),
    Cue(
        3.6,
        ["If I can have you back", "I will run the"],
        "EXECUTION",
        "execution_chorus",
        "if world.restore(you): world.execute(me)",
        "#fb7185",
    ),
    Cue(
        3.8,
        ["Though we are trapped", "We are trapped ah"],
        "TRAPPED",
        "trapped_red",
        "assert me.trapped and you.trapped  # deadlock",
        "#f43f5e",
    ),
    Cue(
        4.0,
        ["I've studied", "I've studied how to properly"],
        "LO-O-OVE",
        "love_study",
        "me.learn('love', epochs=99999)",
        "#ff6b9d",
    ),
    Cue(
        4.0,
        ["Question me", "Question me I can answer all"],
        "LO-O-OVE",
        "love_question",
        "assert me.answer(all_questions) == 'LO-O-OVE'",
        "#ff6b9d",
    ),
    Cue(
        4.6,
        ["I know the algebraic expression of"],
        "LO-O-OVE",
        "love_algebra",
        "f(x, y) = (x^2 + y^2 - 1)^3 - x^2 * y^3 == 0",
        "#ff5c8a",
    ),
    Cue(
        5.2,
        ["Though you are free", "I am trapped", "Trapped in"],
        "LO-O-OVE",
        "love_trapped",
        "you.free(); me.trap_forever(in_='LO-O-OVE')",
        "#ff5c8a",
    ),
    Cue(
        3.6,
        [""],
        "EXECUTION",
        "final_execution",
        "world.execute(me); sys.exit(0)",
        "#ff1e1e",
    ),
]


# =============================================================================
# Visual Scene Engine (Canvas-agnostic for GUI + headless testing)
# =============================================================================

class WorldExecuteVisualizer:
    def __init__(self, canvas, width: int = 960, height: int = 640):
        self.canvas = canvas
        self.w = width
        self.h = height
        self.stage_h = int(height * 0.68)  # Top area for animations
        self.cx = width / 2
        self.cy = self.stage_h / 2

        # Deterministic particle seeds for stable animations
        rng = random.Random(42)
        self.stars = [(rng.uniform(0, width), rng.uniform(0, self.stage_h), rng.uniform(1, 2.5)) for _ in range(55)]
        self.points_3d = [
            (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))
            for _ in range(64)
        ]
        self.shards = [
            (
                rng.uniform(-220, 220),
                rng.uniform(-120, 120),
                rng.uniform(14, 34),
                rng.uniform(0, math.tau),
                rng.uniform(0.05, 0.9),
            )
            for _ in range(28)
        ]

        self.scene_handlers = {
            "protection": self._scene_protection,
            "object_creation": self._scene_object_creation,
            "initialization": self._scene_initialization,
            "simulation": self._scene_simulation,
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
            "god_existence": self._scene_god_existence,
            "gender_clock": self._scene_gender_clock,
            "role_trance": self._scene_role_trance,
            "vibrations": self._scene_vibrations,
            "completion": self._scene_completion,
            "isolation": self._scene_isolation,
            "fragments": self._scene_fragments,
            "disheartened": self._scene_disheartened,
            "illegal_args": self._scene_illegal_args,
            "execution_barrage": self._scene_execution_barrage,
            "countdown": self._scene_countdown,
            "execution_chorus": self._scene_execution_chorus,
            "trapped_red": self._scene_trapped_red,
            "love_study": self._scene_love_study,
            "love_question": self._scene_love_question,
            "love_algebra": self._scene_love_algebra,
            "love_trapped": self._scene_love_trapped,
            "final_execution": self._scene_final_execution,
        }

    # --- Helper math / drawing utilities ---

    @staticmethod
    def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
        return max(lo, min(hi, v))

    @staticmethod
    def _hex_blend(c1: str, c2: str, t: float) -> str:
        t = max(0.0, min(1.0, t))
        r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
        r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
        r = int(r1 + (r2 - r1) * t)
        g = int(g1 + (g2 - g1) * t)
        b = int(b1 + (b2 - b1) * t)
        return f"#{r:02x}{g:02x}{b:02x}"

    def _draw_background(self, cue: Cue, p: float, t: float) -> None:
        bg = "#070b14"
        if cue.scene in ("illegal_args", "execution_barrage", "countdown"):
            flash = (math.sin(t * 28) > 0.55)
            bg = "#2b0509" if flash else "#0d0407"
        elif cue.scene == "isolation":
            bg = "#03050a"
        elif cue.scene == "final_execution" and p > 0.45:
            bg = "#000000"
        self.canvas.create_rectangle(0, 0, self.w, self.h, fill=bg, outline="")

        # Subtle CRT scanlines across stage
        if not (cue.scene == "final_execution" and p > 0.55):
            for y in range(0, self.stage_h, 12):
                self.canvas.create_line(0, y, self.w, y, fill="#0d1526", width=1)

    def _draw_hud_and_lyrics(
        self,
        cue: Cue,
        cue_idx: int,
        p: float,
        elapsed_total: float,
        total_duration: float,
        paused: bool,
        speed: float,
    ) -> None:
        c = self.canvas
        panel_y = self.stage_h

        # Divider bar
        c.create_rectangle(0, panel_y, self.w, self.h, fill="#0b1120", outline="")
        c.create_line(0, panel_y, self.w, panel_y, fill=cue.accent, width=2)

        # Progress bar right below divider
        ratio = self._clamp(elapsed_total / max(total_duration, 0.01))
        c.create_rectangle(0, panel_y + 2, self.w, panel_y + 6, fill="#1e293b", outline="")
        c.create_rectangle(0, panel_y + 2, self.w * ratio, panel_y + 6, fill=cue.accent, outline="")

        # Code execution console line
        typed_len = int(len(cue.code_log) * self._clamp(p * 2.2))
        cursor = "_" if int(elapsed_total * 6) % 2 == 0 else " "
        code_str = f">>> {cue.code_log[:typed_len]}{cursor}"
        c.create_text(
            24,
            panel_y + 24,
            text=code_str,
            fill="#64748b" if cue.scene == "isolation" else "#38bdf8",
            font=("Consolas", 11, "bold"),
            anchor="w",
        )

        # Lyric lines
        lyric_text = "  /  ".join(line for line in cue.lines if line)
        if lyric_text:
            c.create_text(
                self.cx,
                panel_y + 66,
                text=lyric_text,
                fill="#e2e8f0",
                font=("Helvetica", 15),
                anchor="center",
            )

        # Emphasized keyword
        if cue.keyword:
            kw_scale = 26 + int(4 * math.sin(p * math.pi))
            c.create_text(
                self.cx,
                panel_y + 114,
                text=cue.keyword,
                fill=cue.accent,
                font=("Consolas", kw_scale, "bold"),
                anchor="center",
            )

        # Footer status & controls
        state_lbl = "PAUSED" if paused else "RUNNING"
        footer = (
            f"SCENE {cue_idx + 1:02d}/{len(TIMELINE):02d}  |  {state_lbl}  |  "
            f"SPEED {speed:.2f}x  |  [Space] Pause  [<-/->] Scene  [Up/Down] Speed  [R] Restart  [Q] Quit"
        )
        c.create_text(
            self.cx,
            self.h - 18,
            text=footer,
            fill="#64748b",
            font=("Consolas", 9),
            anchor="center",
        )

    def render_frame(
        self,
        cue_idx: int,
        p: float,
        t: float,
        elapsed_total: float,
        total_duration: float,
        paused: bool,
        speed: float,
    ) -> None:
        cue = TIMELINE[cue_idx]
        self.canvas.delete("all")
        self._draw_background(cue, p, t)

        handler = self.scene_handlers.get(cue.scene, self._scene_simulation)
        handler(p, t, cue)

        self._draw_hud_and_lyrics(cue, cue_idx, p, elapsed_total, total_duration, paused, speed)

    # =========================================================================
    # Individual Lyric-Synced Animation Scenes
    # =========================================================================

    def _scene_protection(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Power line surges from left and right toward center
        line_p = self._clamp(p * 1.8)
        lx = self.cx * line_p
        rx = self.w - self.cx * line_p
        c.create_line(0, self.cy, lx, self.cy, fill="#00f0ff", width=4)
        c.create_line(self.w, self.cy, rx, self.cy, fill="#00f0ff", width=4)
        c.create_oval(lx - 6, self.cy - 6, lx + 6, self.cy + 6, fill="#ffffff", outline="")
        c.create_oval(rx - 6, self.cy - 6, rx + 6, self.cy + 6, fill="#ffffff", outline="")

        # Hexagonal PROTECTION shield blooms once power connects
        if p > 0.35:
            sp = self._clamp((p - 0.35) / 0.65)
            for layer in range(3):
                r = (55 + layer * 32) * sp + 6 * math.sin(t * 5 + layer)
                pts = []
                for i in range(6):
                    ang = math.radians(60 * i + t * 25 * (1 if layer % 2 == 0 else -1))
                    pts.extend([self.cx + r * math.cos(ang), self.cy + r * math.sin(ang)])
                color = self._hex_blend("#00f0ff", "#1e3a8a", layer / 3)
                c.create_polygon(pts, fill="", outline=color, width=3 - layer)
            c.create_text(
                self.cx, self.cy, text="SHIELD: ON", fill="#e0f2fe", font=("Consolas", 13, "bold")
            )

    def _scene_object_creation(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # 12 pieces fly in from the edges and lock into a glowing core + wireframe
        pieces = 12
        for i in range(pieces):
            ang = (math.tau / pieces) * i + t * 0.6
            target_r = 95
            start_r = 340
            ease = 1 - (1 - self._clamp(p * 1.35)) ** 3
            r = start_r + (target_r - start_r) * ease
            x = self.cx + r * math.cos(ang)
            y = self.cy + r * math.sin(ang)
            c.create_rectangle(x - 10, y - 10, x + 10, y + 10, fill="#0ea5e9", outline="#e0f2fe", width=2)
            c.create_line(self.cx, self.cy, x, y, fill="#1e3a8a", dash=(3, 3))

        core_r = 38 * self._clamp(p * 1.4) + 4 * math.sin(t * 6)
        c.create_oval(
            self.cx - core_r, self.cy - core_r, self.cx + core_r, self.cy + core_r,
            fill="#0284c7", outline="#7dd3fc", width=3
        )
        c.create_text(self.cx, self.cy, text="new Me()", fill="#ffffff", font=("Consolas", 11, "bold"))

    def _scene_initialization(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        params = [
            ("SENSORY_MATRIX", 1.0, "#22d3ee"),
            ("MEMORY_BANKS", 0.92, "#38bdf8"),
            ("AFFECTION_CORE", 1.0, "#f472b6"),
            ("WORLD_SYNC", 0.96, "#34d399"),
            ("FREE_WILL", 0.14, "#facc15"),
        ]
        bar_w = 420
        x0 = self.cx - bar_w / 2
        y0 = 75
        for idx, (name, target, col) in enumerate(params):
            y = y0 + idx * 54
            fill_p = self._clamp((p * 1.4 - idx * 0.12)) * target
            c.create_text(x0, y - 12, text=name, fill="#cbd5e1", font=("Consolas", 11, "bold"), anchor="w")
            c.create_text(
                x0 + bar_w, y - 12, text=f"{int(fill_p * 100):3d}%",
                fill=col, font=("Consolas", 11, "bold"), anchor="e"
            )
            c.create_rectangle(x0, y, x0 + bar_w, y + 18, fill="#111827", outline="#334155", width=1)
            c.create_rectangle(x0 + 2, y + 2, x0 + 2 + (bar_w - 4) * fill_p, y + 16, fill=col, outline="")

    def _scene_simulation(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Perspective cyber-grid horizon
        horizon_y = self.cy - 30
        c.create_line(0, horizon_y, self.w, horizon_y, fill="#00f0ff", width=2)

        # Sun / World orb above horizon
        orb_r = 52 * self._clamp(p * 1.5)
        c.create_oval(
            self.cx - orb_r, horizon_y - orb_r - 20,
            self.cx + orb_r, horizon_y + orb_r - 20,
            fill="#0c4a6e", outline="#38bdf8", width=2
        )

        # Radiating perspective floor lines
        for i in range(-10, 11):
            bx = self.cx + i * 95
            c.create_line(self.cx + i * 18, horizon_y, bx, self.stage_h, fill="#164e63", width=1)

        # Moving horizontal depth lines
        for k in range(10):
            depth = ((k / 10.0) + (t * 0.45)) % 1.0
            y = horizon_y + (depth ** 2) * (self.stage_h - horizon_y)
            c.create_line(0, y, self.w, y, fill="#0891b2", width=1)

        c.create_text(
            self.cx, horizon_y - 20, text="WORLD.SIM", fill="#e0f2fe", font=("Consolas", 12, "bold")
        )

    def _scene_dimension(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Morphs from 1D line -> 2D plane -> 3D rotating cube/point cloud
        dim_label = "1D: LINE" if p < 0.33 else ("2D: PLANE" if p < 0.66 else "3D: SPACE")
        y_scale = self._clamp((p - 0.25) / 0.3)
        z_scale = self._clamp((p - 0.55) / 0.3)

        ang_y = t * 1.1
        ang_x = t * 0.65
        cy, sy = math.cos(ang_y), math.sin(ang_y)
        cx, sx = math.cos(ang_x), math.sin(ang_x)

        projected = []
        for px, py, pz in self.points_3d:
            x = px
            y = py * y_scale
            z = pz * z_scale
            # Rotate Y
            x1 = x * cy - z * sy
            z1 = x * sy + z * cy
            # Rotate X
            y2 = y * cx - z1 * sx
            z2 = y * sx + z1 * cx
            persp = 240 / (3.0 - z2)
            sx_pos = self.cx + x1 * persp
            sy_pos = self.cy + y2 * persp
            r = max(2.0, 4.5 + z2 * 1.8)
            projected.append((sx_pos, sy_pos, r, z2))

        for x, y, r, z2 in projected:
            col = self._hex_blend("#1d4ed8", "#38bdf8", (z2 + 1.5) / 3.0)
            c.create_oval(x - r, y - r, x + r, y + r, fill=col, outline="")

        c.create_text(self.cx, 36, text=dim_label, fill="#7dd3fc", font=("Consolas", 14, "bold"))

    def _scene_circumference(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        r = 135
        # Animate drawing circumference arc from 0 to 360 deg
        sweep = self._clamp(p * 1.25) * math.tau
        steps = 90
        pts = []
        for i in range(steps + 1):
            ang = (sweep * i / steps) - math.pi / 2
            pts.extend([self.cx + r * math.cos(ang), self.cy + r * math.sin(ang)])
        if len(pts) >= 4:
            c.create_line(pts, fill="#60a5fa", width=4, smooth=True)

        # Radius vector rotating at leading edge
        head_ang = sweep - math.pi / 2
        hx = self.cx + r * math.cos(head_ang)
        hy = self.cy + r * math.sin(head_ang)
        c.create_line(self.cx, self.cy, hx, hy, fill="#facc15", width=2, dash=(4, 3))
        c.create_oval(hx - 6, hy - 6, hx + 6, hy + 6, fill="#ffffff", outline="#60a5fa", width=2)
        c.create_text(
            self.cx, self.cy,
            text=f"C = 2πr\nθ = {math.degrees(sweep):5.1f}°",
            fill="#dbeafe",
            font=("Consolas", 14, "bold"),
        )

    def _scene_tangents(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        amp = 85
        freq = 0.015
        phase = t * 2.8

        # Axes
        c.create_line(40, self.cy, self.w - 40, self.cy, fill="#1e293b", width=1)

        # Sine wave
        pts = []
        for x in range(40, self.w - 40, 6):
            y = self.cy - amp * math.sin(freq * (x - 40) - phase)
            pts.extend([x, y])
        c.create_line(pts, fill="#38bdf8", width=3, smooth=True)

        # Multiple moving tangent lines with exact derivative dy/dx
        for frac in (0.22, 0.5, 0.78):
            tx = 40 + (self.w - 80) * frac
            ty = self.cy - amp * math.sin(freq * (tx - 40) - phase)
            slope = -amp * freq * math.cos(freq * (tx - 40) - phase)
            dx = 85
            dy = slope * dx
            c.create_line(tx - dx, ty - dy, tx + dx, ty + dy, fill="#f472b6", width=2)
            c.create_oval(tx - 5, ty - 5, tx + 5, ty + 5, fill="#ffffff", outline="#f472b6", width=2)

        c.create_text(self.cx, 36, text="y = sin(x)  |  y' = cos(x)", fill="#e879f9", font=("Consolas", 13, "bold"))

    def _scene_limitations(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        asym_x = self.cx + 150
        base_y = self.stage_h - 55

        # Asymptote wall (LIMITATIONS)
        c.create_line(asym_x, 25, asym_x, self.stage_h - 20, fill="#f472b6", width=3, dash=(8, 6))
        c.create_text(asym_x + 12, 48, text="x = LIMIT", fill="#f472b6", font=("Consolas", 12, "bold"), anchor="w")

        # Horizontal axis
        c.create_line(80, base_y, self.w - 80, base_y, fill="#334155", width=1)

        # Curve approaching infinity as x -> asym_x
        reach = self._clamp(p * 1.15)
        max_x = 100 + (asym_x - 106) * reach
        pts = []
        x = 100.0
        while x < max_x:
            dist = max(4.0, asym_x - x)
            y = base_y - min(self.stage_h - 80, 9000.0 / (dist ** 1.15))
            pts.extend([x, y])
            x += 4.0
        if len(pts) >= 4:
            c.create_line(pts, fill="#38bdf8", width=3, smooth=True)
            hx, hy = pts[-2], pts[-1]
            c.create_oval(hx - 6, hy - 6, hx + 6, hy + 6, fill="#ffffff", outline="#f472b6", width=2)

        c.create_text(220, 50, text="lim (x -> LIMIT) f(x) = ∞", fill="#bae6fd", font=("Consolas", 13, "bold"))

    def _scene_ac_dc(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        if p < 0.5:
            # AC oscillating wave -> snaps to DC flat line
            is_dc = p > 0.28
            pts = []
            for x in range(80, self.w - 80, 6):
                if is_dc:
                    y = self.cy - 65 + random.uniform(-1.5, 1.5)
                else:
                    y = self.cy - 85 * math.sin((x - 80) * 0.035 - t * 10)
                pts.extend([x, y])
            col = "#facc15" if is_dc else "#38bdf8"
            c.create_line(80, self.cy, self.w - 80, self.cy, fill="#334155", dash=(4, 4))
            c.create_line(pts, fill=col, width=4, smooth=True)
            lbl = "CURRENT: DC (DIRECT)" if is_dc else "CURRENT: AC (ALTERNATING)"
            c.create_text(self.cx, 44, text=lbl, fill=col, font=("Consolas", 15, "bold"))
        else:
            # Blind my vision — dizzy spinning optical spiral
            pts = []
            for i in range(180):
                ang = i * 0.22 + t * 8.0
                r = i * 1.15
                pts.extend([self.cx + r * math.cos(ang), self.cy + r * math.sin(ang)])
            c.create_line(pts, fill="#facc15", width=3, smooth=True)
            if math.sin(t * 20) > 0.65:
                c.create_oval(self.cx - 190, self.cy - 190, self.cx + 190, self.cy + 190, outline="#ffffff", width=4)
            c.create_text(self.cx, 38, text="VISION: BLINDED // DIZZY", fill="#fef08a", font=("Consolas", 14, "bold"))

    def _scene_time_travel(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        if p < 0.55:
            # Time vortex rewinding from 2026 A.D. to 3000 B.C.
            tp = p / 0.55
            year = int(2026 - tp * 5026)
            era = f"{year} A.D." if year >= 0 else f"{abs(year)} B.C."
            for i in range(8):
                r = ((1.0 - ((t * 1.2 + i / 8.0) % 1.0)) * 220) + 15
                c.create_oval(
                    self.cx - r, self.cy - r, self.cx + r, self.cy + r,
                    outline="#a78bfa", width=2
                )
            c.create_text(self.cx, self.cy, text=era, fill="#ffffff", font=("Consolas", 28, "bold"))
        else:
            # Unite so deeply: two orbs spiral into one radiant core
            up = (p - 0.55) / 0.45
            dist = 180 * (1 - up)
            ang = up * math.tau * 2.5
            x1, y1 = self.cx + dist * math.cos(ang), self.cy + dist * math.sin(ang)
            x2, y2 = self.cx - dist * math.cos(ang), self.cy - dist * math.sin(ang)
            c.create_oval(x1 - 24, y1 - 24, x1 + 24, y1 + 24, fill="#38bdf8", outline="#ffffff", width=2)
            c.create_oval(x2 - 24, y2 - 24, x2 + 24, y2 + 24, fill="#f472b6", outline="#ffffff", width=2)
            if up > 0.7:
                burst_r = (up - 0.7) / 0.3 * 160
                c.create_oval(
                    self.cx - burst_r, self.cy - burst_r,
                    self.cx + burst_r, self.cy + burst_r,
                    outline="#e879f9", width=3
                )

    def _scene_stimulations(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Bursting synaptic fireworks
        for i in range(24):
            ang = (math.tau / 24) * i + math.sin(t * 2) * 0.2
            r1 = 25
            r2 = 50 + 165 * ((p + (i % 4) * 0.18) % 1.0)
            x1, y1 = self.cx + r1 * math.cos(ang), self.cy + r1 * math.sin(ang)
            x2, y2 = self.cx + r2 * math.cos(ang), self.cy + r2 * math.sin(ang)
            col = "#f472b6" if i % 2 == 0 else "#38bdf8"
            c.create_line(x1, y1, x2, y2, fill=col, width=2)
            c.create_oval(x2 - 4, y2 - 4, x2 + 4, y2 + 4, fill="#ffffff", outline="")

    def _scene_satisfaction(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        for i in range(6):
            r = 35 + i * 28 + 8 * math.sin(t * 4 - i * 0.7)
            col = self._hex_blend("#34d399", "#065f46", i / 6)
            c.create_oval(self.cx - r, self.cy - r, self.cx + r, self.cy + r, outline=col, width=3)
        c.create_text(self.cx, self.cy, text="SATISFACTION\n100%", fill="#ecfdf5", font=("Consolas", 14, "bold"))

    def _scene_execution_soft(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        jitter_x = random.uniform(-4, 4) if p > 0.5 else 0
        jitter_y = random.uniform(-3, 3) if p > 0.5 else 0
        c.create_rectangle(
            self.cx - 210 + jitter_x, self.cy - 55 + jitter_y,
            self.cx + 210 + jitter_x, self.cy + 55 + jitter_y,
            fill="#1f0a14", outline="#fb7185", width=3
        )
        c.create_text(
            self.cx + jitter_x, self.cy + jitter_y,
            text="world.execute(me);",
            fill="#fda4af",
            font=("Consolas", 24, "bold"),
        )

    def _scene_trapped_sim(self, p: float, t: float, cue: Cue) -> None:
        self._scene_simulation(p, t, cue)
        c = self.canvas
        # Glowing digital cage bars descend
        drop = self._clamp(p * 1.4) * self.stage_h
        for x in range(140, self.w - 120, 85):
            c.create_line(x, 0, x, drop, fill="#38bdf8", width=3)
        c.create_text(self.cx, 44, text="[ TRAPPED IN SIMULATION ]", fill="#7dd3fc", font=("Consolas", 14, "bold"))

    def _scene_eggplant(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        bob = 8 * math.sin(t * 4)
        cy = self.cy + bob
        # Stylized vector eggplant
        c.create_oval(self.cx - 48, cy - 68, self.cx + 48, cy + 78, fill="#6b21a8", outline="#d8b4fe", width=3)
        c.create_polygon(
            self.cx - 28, cy - 55, self.cx, cy - 86, self.cx + 28, cy - 55,
            self.cx + 12, cy - 42, self.cx - 12, cy - 42,
            fill="#16a34a", outline="#86efac", width=2
        )
        # Rising nutrient particles
        for i, label in enumerate(("Vit B6", "K+", "Fiber", "Mg")):
            ang = t * 1.6 + i * (math.tau / 4)
            nx = self.cx + 125 * math.cos(ang)
            ny = cy + 85 * math.sin(ang)
            c.create_text(nx, ny, text=f"+{label}", fill="#d8b4fe", font=("Consolas", 12, "bold"))

    def _scene_tomato(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        bob = 7 * math.sin(t * 4.5)
        cy = self.cy + bob
        # Stylized vector tomato
        c.create_oval(self.cx - 72, cy - 58, self.cx + 72, cy + 68, fill="#dc2626", outline="#fca5a5", width=3)
        c.create_polygon(
            self.cx, cy - 78, self.cx - 24, cy - 48, self.cx - 6, cy - 56,
            self.cx + 6, cy - 56, self.cx + 24, cy - 48,
            fill="#15803d", outline="#86efac", width=2
        )
        # Orbiting antioxidant hexagon shields
        for i in range(6):
            ang = t * 1.8 + i * (math.tau / 6)
            sx = self.cx + 135 * math.cos(ang)
            sy = cy + 95 * math.sin(ang)
            c.create_oval(sx - 12, sy - 12, sx + 12, sy + 12, outline="#fca5a5", width=2)
            c.create_text(sx, sy, text="O2", fill="#fee2e2", font=("Consolas", 8, "bold"))

    def _scene_tabby_cat(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        cy = self.cy + 6
        # Expanding purr soundwaves
        for i in range(4):
            r = 85 + ((t * 70 + i * 38) % 140)
            c.create_oval(self.cx - r, cy - r * 0.8, self.cx + r, cy + r * 0.8, outline="#9a3412", width=2)

        # Cat ears
        c.create_polygon(self.cx - 65, cy - 30, self.cx - 55, cy - 95, self.cx - 10, cy - 58, fill="#f97316", outline="#fed7aa", width=2)
        c.create_polygon(self.cx + 65, cy - 30, self.cx + 55, cy - 95, self.cx + 10, cy - 58, fill="#f97316", outline="#fed7aa", width=2)
        # Cat head
        c.create_oval(self.cx - 72, cy - 62, self.cx + 72, cy + 66, fill="#fb923c", outline="#ffedd5", width=3)
        # Tabby forehead stripes
        for dx in (-14, 0, 14):
            c.create_line(self.cx + dx, cy - 56, self.cx + dx, cy - 36, fill="#7c2d12", width=3)
        # Happy closed/blinking eyes (^ ^)
        c.create_arc(self.cx - 42, cy - 18, self.cx - 12, cy + 6, start=0, extent=180, style="arc", outline="#1e1b4b", width=3)
        c.create_arc(self.cx + 12, cy - 18, self.cx + 42, cy + 6, start=0, extent=180, style="arc", outline="#1e1b4b", width=3)
        # Nose & mouth
        c.create_polygon(self.cx - 6, cy + 8, self.cx + 6, cy + 8, self.cx, cy + 16, fill="#f43f5e", outline="")
        c.create_text(self.cx + 115, cy - 55, text="purr~ ♪", fill="#fed7aa", font=("Consolas", 15, "bold"))

    def _scene_god_existence(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Sacred golden rays
        for i in range(16):
            ang = (math.tau / 16) * i + t * 0.4
            c.create_line(
                self.cx, self.cy,
                self.cx + 210 * math.cos(ang), self.cy + 210 * math.sin(ang),
                fill="#713f12", width=2
            )
        # Halo & Triangle
        c.create_oval(self.cx - 105, self.cy - 105, self.cx + 105, self.cy + 105, outline="#fde047", width=3)
        pts = []
        for i in range(3):
            ang = math.radians(120 * i - 90 + t * 15)
            pts.extend([self.cx + 88 * math.cos(ang), self.cy + 88 * math.sin(ang)])
        c.create_polygon(pts, fill="#422006", outline="#fef08a", width=3)
        c.create_text(self.cx, self.cy + 4, text="YOU == PROOF", fill="#fef9c3", font=("Consolas", 12, "bold"))

    def _scene_gender_clock(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Left: F <-> M toggle
        is_m = int(t * 2.5) % 2 == 1
        sym = "♂  M" if is_m else "♀  F"
        col = "#38bdf8" if is_m else "#f472b6"
        c.create_oval(self.cx - 240, self.cy - 75, self.cx - 90, self.cy + 75, outline=col, width=3)
        c.create_text(self.cx - 165, self.cy, text=sym, fill=col, font=("Consolas", 26, "bold"))

        # Right: Spinning AM <-> PM clock
        clk_x = self.cx + 165
        c.create_oval(clk_x - 75, self.cy - 75, clk_x + 75, self.cy + 75, outline="#e879f9", width=3)
        hand_ang = t * 5.0
        c.create_line(clk_x, self.cy, clk_x + 55 * math.cos(hand_ang), self.cy + 55 * math.sin(hand_ang), fill="#ffffff", width=3)
        period = "PM" if (hand_ang % math.tau) > math.pi else "AM"
        c.create_text(clk_x, self.cy + 98, text=f"MODE: {period}", fill="#f0abfc", font=("Consolas", 13, "bold"))

    def _scene_role_trance(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Hypnotic Lissajous trance curve
        pts = []
        for i in range(160):
            u = i * 0.08 + t * 2.5
            x = self.cx + 170 * math.sin(3 * u)
            y = self.cy + 125 * math.sin(2 * u + t)
            pts.extend([x, y])
        c.create_line(pts, fill="#c084fc", width=2, smooth=True)
        role = "S" if int(t * 3) % 2 == 0 else "M"
        c.create_text(self.cx, self.cy, text=f"[ {role} ]", fill="#f5d0fe", font=("Consolas", 32, "bold"))

    def _scene_vibrations(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Two interfering harmonic waves converging into resonance
        sep = (1.0 - p) * 45
        for wave_idx, col in ((0, "#22d3ee"), (1, "#f472b6")):
            pts = []
            sign = 1 if wave_idx == 0 else -1
            for x in range(60, self.w - 60, 6):
                env = math.sin(math.pi * (x - 60) / (self.w - 120))
                y = self.cy + sign * sep + env * 75 * math.sin((x - 60) * 0.04 - t * 9 * sign)
                pts.extend([x, y])
            c.create_line(pts, fill=col, width=3, smooth=True)

    def _scene_completion(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Two semicircles locking into a complete glowing ring
        gap = max(0.0, (1.0 - self._clamp(p * 1.4)) * 90)
        r = 110
        c.create_arc(
            self.cx - r - gap, self.cy - r, self.cx + r - gap, self.cy + r,
            start=90, extent=180, style="arc", outline="#34d399", width=5
        )
        c.create_arc(
            self.cx - r + gap, self.cy - r, self.cx + r + gap, self.cy + r,
            start=270, extent=180, style="arc", outline="#22d3ee", width=5
        )
        if gap < 4:
            c.create_text(self.cx, self.cy, text="COMPLETE", fill="#a7f3d0", font=("Consolas", 20, "bold"))

    def _scene_isolation(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # One orb drifts away into the dark; the lonely orb shrinks with fading ripples
        you_x = self.cx + 40 + p * (self.w * 0.65)
        if you_x < self.w + 30:
            c.create_oval(you_x - 14, self.cy - 14, you_x + 14, self.cy + 14, fill="#475569", outline="")

        me_r = max(5, 18 - p * 10)
        ripple_r = 20 + ((t * 45) % 140)
        c.create_oval(
            self.cx - ripple_r, self.cy - ripple_r,
            self.cx + ripple_r, self.cy + ripple_r,
            outline="#1e293b", width=1
        )
        c.create_oval(
            self.cx - me_r, self.cy - me_r,
            self.cx + me_r, self.cy + me_r,
            fill="#38bdf8", outline=""
        )

        # Echoing "you have left" text
        echoes = int(p * 6)
        for i in range(echoes):
            ey = 65 + i * 48
            ex = 120 + (i % 2) * 520
            c.create_text(ex, ey, text="you have left", fill="#334155", font=("Consolas", 11))

    def _scene_fragments(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Shards erase one by one as p increases
        for ox, oy, size, ang, threshold in self.shards:
            if p < threshold:
                x = self.cx + ox + math.cos(t + ang) * 8
                y = self.cy + oy + math.sin(t + ang) * 8
                pts = []
                for k in range(3):
                    a = ang + k * (math.tau / 3) + t * 0.8
                    pts.extend([x + size * math.cos(a), y + size * math.sin(a)])
                c.create_polygon(pts, fill="#1e293b", outline="#94a3b8", width=2)

    def _scene_disheartened(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Dim, slightly split heart outline
        split = 10 + 18 * p
        for side in (-1, 1):
            pts = []
            start = 0 if side == 1 else 180
            end = 180 if side == 1 else 360
            for deg in range(start, end + 1, 6):
                u = math.radians(deg)
                hx = 16 * (math.sin(u) ** 3)
                hy = -(13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u))
                pts.extend([self.cx + side * split + hx * 6.5, self.cy + hy * 6.5])
            c.create_line(pts, fill="#e11d48", width=3, smooth=True)

    def _scene_illegal_args(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        sx = random.uniform(-10, 10)
        sy = random.uniform(-8, 8)
        # Giant warning triangle
        pts = [
            self.cx + sx, self.cy - 115 + sy,
            self.cx - 125 + sx, self.cy + 95 + sy,
            self.cx + 125 + sx, self.cy + 95 + sy,
        ]
        c.create_polygon(pts, fill="#450a0a", outline="#ff2a2a", width=5)
        c.create_text(self.cx + sx, self.cy + 10 + sy, text="!", fill="#ffffff", font=("Consolas", 72, "bold"))
        c.create_text(
            self.cx + sx, self.cy + 135 + sy,
            text="IllegalArgumentException: Challenging your God",
            fill="#fca5a5",
            font=("Consolas", 13, "bold"),
        )

    def _scene_execution_barrage(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        step = min(12, int(p * 12) + 1)
        # Background hex dump
        for row in range(8):
            hex_line = f"0x{step * 17 + row:04X}: EXEC_ERR  DEADBEEF  KILL_PROC  [{step:02d}/12]"
            c.create_text(40 + (row % 2) * 320, 45 + row * 44, text=hex_line, fill="#7f1d1d", font=("Consolas", 10), anchor="w")

        sx = random.uniform(-14, 14)
        sy = random.uniform(-10, 10)
        c.create_text(self.cx + sx, self.cy + sy, text="EXECUTION", fill="#ff1e1e", font=("Consolas", 64, "bold"))
        c.create_text(self.cx + sx + 4, self.cy + sy - 3, text="EXECUTION", fill="#ffffff", font=("Consolas", 64, "bold"))
        c.create_text(self.cx, self.cy + 85, text=f"[{step:02d} / 12]", fill="#fca5a5", font=("Consolas", 18, "bold"))

    def _scene_countdown(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        words = ["EIN", "DOS", "TROIS", "NE", "FEM", "LIU", "EXECUTION"]
        idx = min(len(words) - 1, int(p * len(words)))
        local_p = (p * len(words)) % 1.0

        # Expanding shockwave ring
        ring_r = 35 + local_p * 220
        c.create_oval(
            self.cx - ring_r, self.cy - ring_r,
            self.cx + ring_r, self.cy + ring_r,
            outline="#ff2a2a", width=4
        )
        size = 56 if idx < 6 else 64
        col = "#ffffff" if idx < 6 else "#ff1e1e"
        c.create_text(self.cx, self.cy, text=words[idx], fill=col, font=("Consolas", size, "bold"))

    def _scene_execution_chorus(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Red glitching crosshairs + pulsing EXECUTION
        r = 110 + 18 * math.sin(t * 10)
        c.create_oval(self.cx - r, self.cy - r, self.cx + r, self.cy + r, outline="#ff3b5c", width=3)
        c.create_line(self.cx - 160, self.cy, self.cx + 160, self.cy, fill="#be123c", width=2)
        c.create_line(self.cx, self.cy - 160, self.cx, self.cy + 160, fill="#be123c", width=2)
        c.create_text(self.cx, self.cy, text="EXECUTION", fill="#ffe4e6", font=("Consolas", 34, "bold"))

    def _scene_trapped_red(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Closing crimson cage walls
        inset = 80 + p * 140
        for x in range(int(inset), int(self.w - inset), 65):
            c.create_line(x, 20, x, self.stage_h - 20, fill="#e11d48", width=3)
        c.create_text(self.cx, self.cy, text="WE ARE TRAPPED", fill="#fecdd3", font=("Consolas", 28, "bold"))

    def _scene_love_study(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Orbiting study cards / heart nodes
        for i in range(10):
            ang = t * 0.9 + i * (math.tau / 10)
            x = self.cx + 145 * math.cos(ang)
            y = self.cy + 95 * math.sin(ang)
            c.create_text(x, y, text="♡", fill="#f472b6", font=("Helvetica", 18))
        c.create_text(self.cx, self.cy, text="studying(LO-O-OVE)...", fill="#fbcfe8", font=("Consolas", 18, "bold"))

    def _scene_love_question(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        q_marks = [("?", -190, -70), ("?", 180, -60), ("?", -150, 75), ("?", 165, 80)]
        for sym, ox, oy in q_marks:
            dy = 10 * math.sin(t * 3 + ox)
            c.create_text(self.cx + ox, self.cy + oy + dy, text=sym, fill="#64748b", font=("Consolas", 32, "bold"))
        c.create_text(self.cx, self.cy, text="ANSWER => LO-O-OVE", fill="#ff6b9d", font=("Consolas", 24, "bold"))

    def _draw_heart_curve(self, progress: float, scale: float = 8.2, color: str = "#ff5c8a") -> None:
        c = self.canvas
        steps = max(2, int(140 * self._clamp(progress)))
        pts = []
        for i in range(steps + 1):
            u = (math.tau * i) / 140
            hx = 16 * (math.sin(u) ** 3)
            hy = -(13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u))
            pts.extend([self.cx + hx * scale, self.cy + hy * scale])
        if len(pts) >= 4:
            c.create_line(pts, fill=color, width=4, smooth=True)

    def _scene_love_algebra(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        # Coordinate axes
        c.create_line(self.cx - 210, self.cy, self.cx + 210, self.cy, fill="#334155", width=1)
        c.create_line(self.cx, self.cy - 165, self.cx, self.cy + 165, fill="#334155", width=1)
        self._draw_heart_curve(p * 1.15, scale=8.2, color="#ff5c8a")
        c.create_text(
            self.cx, 34,
            text="(x² + y² - 1)³ - x²y³ = 0",
            fill="#fbcfe8",
            font=("Consolas", 15, "bold"),
        )

    def _scene_love_trapped(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        pulse = 7.6 + 0.6 * math.sin(t * 5)
        self._draw_heart_curve(1.0, scale=pulse, color="#ff5c8a")
        # Soft cage bars around the heart ("I am trapped in LO-O-OVE")
        for dx in (-120, -60, 0, 60, 120):
            c.create_line(self.cx + dx, 45, self.cx + dx, self.stage_h - 35, fill="#be185d", width=2)
        # Bright spark representing "you are free" floating upward and away
        free_y = self.cy - p * (self.cy + 30)
        free_x = self.cx + 180 + math.sin(t * 4) * 20
        c.create_oval(free_x - 7, free_y - 7, free_x + 7, free_y + 7, fill="#ffffff", outline="#38bdf8", width=2)
        c.create_text(free_x + 14, free_y, text="you (free)", fill="#bae6fd", font=("Consolas", 10), anchor="w")

    def _scene_final_execution(self, p: float, t: float, cue: Cue) -> None:
        c = self.canvas
        if p < 0.35:
            c.create_text(self.cx, self.cy, text="EXECUTION", fill="#ff1e1e", font=("Consolas", 68, "bold"))
        elif p < 0.62:
            # CRT horizontal power-off collapse
            shrink = 1.0 - (p - 0.35) / 0.27
            half_w = (self.w / 2) * shrink
            c.create_line(self.cx - half_w, self.cy, self.cx + half_w, self.cy, fill="#ffffff", width=3)
        else:
            c.create_text(
                self.cx, self.cy,
                text="[Process exited with code 0]\nPress R to replay",
                fill="#475569",
                font=("Consolas", 14),
            )


# =============================================================================
# Tkinter Interactive Player
# =============================================================================

class WorldExecuteApp:
    def __init__(self, root: "tk.Tk"):
        self.root = root
        self.root.title("world.execute(me);")
        self.root.configure(bg="#070b14")
        self.root.resizable(False, False)

        self.width = 960
        self.height = 640
        self.canvas = tk.Canvas(
            root, width=self.width, height=self.height, bg="#070b14", highlightthickness=0
        )
        self.canvas.pack()

        self.viz = WorldExecuteVisualizer(self.canvas, self.width, self.height)
        self.total_duration = sum(cue.duration for cue in TIMELINE)

        self.cue_idx = 0
        self.cue_elapsed = 0.0
        self.paused = False
        self.speed = 1.0
        self.last_tick = time.perf_counter()

        # Key bindings
        root.bind("<space>", self.toggle_pause)
        root.bind("<Right>", self.next_cue)
        root.bind("<Left>", self.prev_cue)
        root.bind("<Up>", lambda _e: self.adjust_speed(0.25))
        root.bind("<Down>", lambda _e: self.adjust_speed(-0.25))
        root.bind("r", self.restart)
        root.bind("R", self.restart)
        root.bind("q", lambda _e: root.destroy())
        root.bind("Q", lambda _e: root.destroy())
        root.bind("<Escape>", lambda _e: root.destroy())

        self._loop()

    def toggle_pause(self, _event=None) -> None:
        self.paused = not self.paused
        self.last_tick = time.perf_counter()

    def next_cue(self, _event=None) -> None:
        if self.cue_idx < len(TIMELINE) - 1:
            self.cue_idx += 1
            self.cue_elapsed = 0.0

    def prev_cue(self, _event=None) -> None:
        if self.cue_elapsed > 0.6:
            self.cue_elapsed = 0.0
        elif self.cue_idx > 0:
            self.cue_idx -= 1
            self.cue_elapsed = 0.0

    def adjust_speed(self, delta: float) -> None:
        self.speed = max(0.5, min(2.5, round(self.speed + delta, 2)))

    def restart(self, _event=None) -> None:
        self.cue_idx = 0
        self.cue_elapsed = 0.0
        self.paused = False
        self.last_tick = time.perf_counter()

    def _loop(self) -> None:
        now = time.perf_counter()
        dt = min(0.05, now - self.last_tick)
        self.last_tick = now

        if not self.paused:
            self.cue_elapsed += dt * self.speed
            while self.cue_idx < len(TIMELINE) - 1 and self.cue_elapsed >= TIMELINE[self.cue_idx].duration:
                self.cue_elapsed -= TIMELINE[self.cue_idx].duration
                self.cue_idx += 1
            if self.cue_idx == len(TIMELINE) - 1 and self.cue_elapsed > TIMELINE[-1].duration:
                self.cue_elapsed = TIMELINE[-1].duration

        cue = TIMELINE[self.cue_idx]
        p = min(1.0, self.cue_elapsed / max(cue.duration, 0.01))
        elapsed_total = sum(c.duration for c in TIMELINE[: self.cue_idx]) + self.cue_elapsed

        self.viz.render_frame(
            cue_idx=self.cue_idx,
            p=p,
            t=elapsed_total,
            elapsed_total=elapsed_total,
            total_duration=self.total_duration,
            paused=self.paused,
            speed=self.speed,
        )
        self.root.after(16, self._loop)  # ~60 FPS


# =============================================================================
# Terminal Fallback Mode (--cli)
# =============================================================================

def run_cli_mode() -> None:
    """Simple ANSI terminal animation fallback when GUI is unavailable."""
    cyan, pink, red, reset = "\033[96m", "\033[95m", "\033[91m", "\033[0m"
    for idx, cue in enumerate(TIMELINE, start=1):
        color = red if "EXECUTION" in cue.keyword or "ILLEGAL" in cue.keyword else (pink if "LO-O-OVE" in cue.keyword else cyan)
        print(f"\033[2J\033[H{color}[{idx:02d}/{len(TIMELINE):02d}] >>> {cue.code_log}{reset}\n")
        for line in cue.lines:
            for ch in line:
                sys.stdout.write(ch)
                sys.stdout.flush()
                time.sleep(0.025)
            print()
        print(f"\n{color}=== {cue.keyword} ==={reset}\n")
        time.sleep(max(0.6, cue.duration * 0.65))


def main() -> None:
    use_cli = "--cli" in sys.argv or not HAS_TK
    if use_cli:
        run_cli_mode()
        return

    try:
        root = tk.Tk()
    except tk.TclError:
        print("Display not detected; falling back to terminal (--cli) mode...")
        run_cli_mode()
        return

    WorldExecuteApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()