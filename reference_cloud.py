"""Reference-derived, hierarchically articulated waist-up particle targets.
Features:
- Strict parent-child transform hierarchy (Root Torso -> Shoulders -> Forearms/Hands with 80ms follow-through;
  Root Torso -> Neck Pivot -> Head -> Local Eyes/Mouth/Ears) preventing any body splitting or detachment.
- Cubic-bezier eased state continuity (0.4, 0, 0.2, 1) across pose transitions and restrained open-arm
  deceleration (0.22, 1, 0.36, 1).
- Stylized gliding translation with subtle 2-4px breathing & parallax instead of distorted walking gaits.
- Lyric- and mood-calibrated color grading per chapter (Initialization, Geometric Romance, Isolation, Execution, Love).
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from character_rig import ArmRig

# Measured normalized UV eye, mouth, and joint landmarks per waist-up pose cloud.
POSE_LANDMARKS = {
    'base': {
        'eyes': [(-0.088, 0.342, 0.060, 0.036), (0.088, 0.342, 0.060, 0.036)],
        'mouth': (0.000, 0.455),
        'neck': (0.000, 0.520),
        'spine': (0.000, 0.840),
    },
    'poise_glide': {
        'eyes': [(-0.088, 0.342, 0.060, 0.036), (0.088, 0.342, 0.060, 0.036)],
        'mouth': (0.000, 0.455),
        'neck': (0.000, 0.520),
        'spine': (0.000, 0.840),
    },
    'gentle_open': {
        'eyes': [(-0.086, 0.306, 0.055, 0.033), (0.080, 0.299, 0.055, 0.033)],
        'mouth': (0.000, 0.408),
        'neck': (0.000, 0.502),
        'spine': (0.000, 0.860),
        'shoulder_l': (-0.175, 0.575),
        'shoulder_r': (0.175, 0.575),
        'elbow_l': (-0.270, 0.700),
        'elbow_r': (0.270, 0.700),
    },
    'reach_out': {
        'eyes': [(-0.109, 0.340, 0.056, 0.033), (0.060, 0.311, 0.056, 0.033)],
        'mouth': (-0.016, 0.430),
        'neck': (-0.021, 0.528),
        'spine': (-0.015, 0.860),
        'shoulder_r': (0.104, 0.580),
        'elbow_r': (0.215, 0.610),
    },
    'embrace_self': {
        'eyes': [(-0.079, 0.356, 0.053, 0.032), (0.073, 0.344, 0.053, 0.032)],
        'mouth': (0.000, 0.458),
        'neck': (0.000, 0.527),
        'spine': (0.000, 0.860),
    },
    'lowered': {
        'eyes': [(-0.085, 0.355, 0.052, 0.030), (0.080, 0.355, 0.052, 0.030)],
        'mouth': (0.000, 0.462),
        'neck': (0.000, 0.530),
        'spine': (0.000, 0.840),
    },
    'tabby_cat': {
        # Right eye is already winking in the sprite; animate blinking on open left eye.
        'eyes': [(-0.108, 0.398, 0.062, 0.036)],
        'mouth': (0.000, 0.535),
        'neck': (0.000, 0.620),
        'spine': (0.000, 0.880),
    },
    'prayer': {
        'eyes': [(-0.082, 0.305, 0.057, 0.033), (0.074, 0.288, 0.057, 0.033)],
        'mouth': (0.005, 0.406),
        'neck': (0.000, 0.485),
        'spine': (0.000, 0.860),
    },
    'isolation': {
        'eyes': [(-0.068, 0.302, 0.054, 0.031), (0.082, 0.282, 0.054, 0.031)],
        'mouth': (0.018, 0.398),
        'neck': (0.015, 0.490),
        'spine': (0.005, 0.860),
    },
}


def _smoothstep(edge0, edge1, value):
    t = np.clip((value - edge0) / (edge1 - edge0 if abs(edge1 - edge0) > 1e-6 else 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _cubic_bezier(x, x1, y1, x2, y2):
    """Exact cubic-bezier(x1, y1, x2, y2) timing curve evaluated at progress x in [0, 1]."""
    x = float(np.clip(x, 0.0, 1.0))
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    u = x
    for _ in range(6):
        inv = 1.0 - u
        bx = 3.0 * inv * inv * u * x1 + 3.0 * inv * u * u * x2 + u * u * u
        dbx = 3.0 * inv * inv * x1 + 6.0 * inv * u * (x2 - x1) + 3.0 * u * u * (1.0 - x2)
        if abs(dbx) < 1e-6:
            break
        u = float(np.clip(u - (bx - x) / dbx, 0.0, 1.0))
    inv = 1.0 - u
    return float(np.clip(3.0 * inv * inv * u * y1 + 3.0 * inv * u * u * y2 + u * u * u, 0.0, 1.0))


def _ease_continuity(x):
    """cubic-bezier(0.4, 0, 0.2, 1) for seamless state/pose continuity."""
    return _cubic_bezier(x, 0.4, 0.0, 0.2, 1.0)


def _ease_restrained(x):
    """cubic-bezier(0.22, 1, 0.36, 1) for gentle start and long graceful deceleration."""
    return _cubic_bezier(x, 0.22, 1.0, 0.36, 1.0)


def _rotate_masked(x, y, cx, cy, angle, mask):
    """Smoothly rotate masked coordinates around joint pivot (cx, cy)."""
    if abs(angle) < 1e-5:
        return x, y
    ca, sa = float(np.cos(angle)), float(np.sin(angle))
    dx = x - cx
    dy = y - cy
    rx = cx + dx * ca - dy * sa
    ry = cy + dx * sa + dy * ca
    return x + (rx - x) * mask, y + (ry - y) * mask


def _blink_envelope(t, period, phase_offset=0.0):
    """Natural asymmetric anime blink envelope in [0, 1] with occasional gentle double-blink."""
    cycle_t = (t + phase_offset) % period
    if cycle_t < 0.055:
        b = _ease_continuity(cycle_t / 0.055)
    elif cycle_t < 0.085:
        b = 1.0
    elif cycle_t < 0.175:
        b = _ease_continuity(1.0 - (cycle_t - 0.085) / 0.090)
    else:
        b = 0.0
    cycle_idx = int((t + phase_offset) // period)
    if cycle_idx % 3 == 1 and 0.28 <= cycle_t <= 0.44:
        u = (cycle_t - 0.28) / 0.16
        b = max(b, float(np.sin(u * np.pi) ** 1.4))
    return float(np.clip(b, 0.0, 1.0))


def _apply_mood_grade(colors, scene):
    """Scene-calibrated color grading matching lyrics & emotional arc."""
    c = colors.copy()
    if scene == 'nn_build_emerge':
        # Initialization: cool luminous cyber-cyan & crisp white highlights
        c[:, 0] *= 0.90
        c[:, 1] *= 1.02
        c[:, 2] = np.minimum(1.0, c[:, 2] * 1.12)
    elif scene in ('isolation_delete_nn', 'fragments', 'trapped_sim'):
        # System Isolation: desaturated melancholic indigo-blue & pale ice-cyan
        luma = c[:, 0] * 0.299 + c[:, 1] * 0.587 + c[:, 2] * 0.114
        desat = c * 0.52 + luma[:, None] * 0.48
        c = np.column_stack([
            desat[:, 0] * 0.72,
            desat[:, 1] * 0.88,
            np.minimum(1.0, desat[:, 2] * 1.16),
        ])
    elif scene == 'disheartened':
        # Heartbreak: muted lavender-blue shadow with fragile pale highlights
        luma = c[:, 0] * 0.299 + c[:, 1] * 0.587 + c[:, 2] * 0.114
        desat = c * 0.65 + luma[:, None] * 0.35
        c = np.column_stack([
            desat[:, 0] * 0.86,
            desat[:, 1] * 0.84,
            np.minimum(1.0, desat[:, 2] * 1.08),
        ])
    elif scene == 'god_girl':
        # Divine proof: luminous pearlescent violet-gold aura
        c = np.minimum(1.0, np.column_stack([c[:, 0] * 1.08, c[:, 1] * 1.04, c[:, 2] * 1.10]))
    elif scene in ('execution_chorus', 'trapped_red'):
        # Final Execution chorus: high-contrast monochrome-dark with vivid crimson-rose rim
        luma = c[:, 0] * 0.299 + c[:, 1] * 0.587 + c[:, 2] * 0.114
        c = np.column_stack([
            np.minimum(1.0, c[:, 0] * 1.24 + luma * 0.10),
            c[:, 1] * 0.68,
            c[:, 2] * 0.76,
        ])
    elif scene.startswith('love_nn_'):
        # Love overfit: radiant rose-magenta & crimson warmth
        c = np.column_stack([
            np.minimum(1.0, c[:, 0] * 1.18),
            c[:, 1] * 0.86,
            np.minimum(1.0, c[:, 2] * 0.96),
        ])
    elif scene == 'outro_shutdown':
        # Peaceful shutdown: silver-cyan fading memory
        luma = c[:, 0] * 0.299 + c[:, 1] * 0.587 + c[:, 2] * 0.114
        c = np.column_stack([
            luma * 0.78 + c[:, 0] * 0.22,
            luma * 0.86 + c[:, 1] * 0.18,
            np.minimum(1.0, luma * 0.98 + c[:, 2] * 0.20),
        ])
    return np.clip(c, 0.0, 1.0)


def _converge_gentle_open(uv):
    """Restrain wide spread arms inward by ~35% cleanly around the shoulder pivots.
    Keeps head, neck, torso, and shoulder joints 100% seamless with zero splitting.
    """
    x = uv[:, 0].copy()
    y = uv[:, 1].copy()
    # Smoothly anchor outside shoulder joints so collarbone & armpit remain intact
    left_arm = _smoothstep(-0.155, -0.255, x) * _smoothstep(0.515, 0.620, y)
    right_arm = _smoothstep(0.155, 0.255, x) * _smoothstep(0.515, 0.620, y)
    # 1. Gently lower arms by 9 degrees toward an intimate, poised invitation angle
    x, y = _rotate_masked(x, y, -0.175, 0.575, np.deg2rad(-9.5), left_arm)
    x, y = _rotate_masked(x, y, 0.175, 0.575, np.deg2rad(9.5), right_arm)
    # 2. Smoothly narrow outer span by ~34% anchored strictly at shoulder X (±0.175)
    x = np.where(left_arm > 0.0, -0.175 + (x + 0.175) * (1.0 - 0.34 * left_arm), x)
    x = np.where(right_arm > 0.0, 0.175 + (x - 0.175) * (1.0 - 0.34 * right_arm), x)
    return np.column_stack([x, y]).astype('f4')


class ReferenceCloud:
    def __init__(self, root, count):
        files = sorted((Path(root) / '参考图').glob('*.png'))
        if len(files) != 4:
            raise RuntimeError('Expected four character PNG references in 参考图')
        images = np.stack([
            np.asarray(Image.open(f).convert('RGB').resize((768, 768)), dtype=np.float32) / 255
            for f in files
        ])
        mask = Image.new('L', (768, 768))
        d = ImageDraw.Draw(mask)
        # Hand-authored silhouette excludes terminal border, labels and background.
        d.polygon([
            (380, 6), (275, 18), (205, 78), (164, 168), (102, 245), (148, 256),
            (82, 348), (122, 380), (80, 435), (111, 475), (85, 560), (52, 750), (708, 750),
            (682, 562), (649, 480), (688, 423), (654, 365), (699, 342), (650, 277),
            (687, 256), (620, 195), (584, 96), (496, 24)
        ], fill=255)
        yy, xx = np.mgrid[:768, :768]
        lum = images.max(3).mean(0)
        gy, gx = np.gradient(lum)
        corner_samples = np.concatenate([
            images[:, :40, :40].reshape(4, -1, 3),
            images[:, :40, -40:].reshape(4, -1, 3),
            images[:, -40:, :40].reshape(4, -1, 3),
            images[:, -40:, -40:].reshape(4, -1, 3),
        ], axis=1)
        bg = np.median(corner_samples, axis=1)[:, None, None, :]
        bg_distance = np.linalg.norm(images - bg, axis=3).mean(0)
        edge = np.hypot(gx, gy)
        face = np.exp(-((xx - 384) / 140) ** 2 - ((yy - 290) / 120) ** 2)
        silhouette = np.asarray(mask) > 0
        foreground = (bg_distance > .055) | (edge > .020) | (face > .10)
        weights = (.001 + lum * .30 + 2.6 * edge + face * .85 +
                   np.clip((bg_distance - .025) / .22, 0, 1) * .48) * silhouette * foreground
        rng = np.random.default_rng(2407)
        ids = rng.choice(768 * 768, count, p=(weights / weights.sum()).ravel())
        ids.sort()
        y, x = np.divmod(ids, 768)
        self.uv = np.column_stack([x / 768 - .5, y / 768]).astype('f4')
        self.reference_edge = np.hypot(gx, gy)[y, x]
        self.colors = images[:, y, x]
        self.phase = rng.random(count).astype('f4') * 6.283
        self.arm_rig = ArmRig(self.uv)
        self.pose_clouds = {}

        # Strict waist-up upper-body framing across all poses (crop_y removes any below-waist skirt/legs).
        pose_specs = [
            ('gentle_open', 'spread_reference_v1.png', 1.08, 0.65, 0.96),
            ('reach_out', 'reach_reference_v1.png', 1.10, 0.65, 0.85),
            ('embrace_self', 'embrace_reference_v1.png', 1.00, 0.65, 0.94),
            ('lowered', 'breakdown_reference_v1.png', 0.90, 0.65, 1.00),
            ('prayer', 'prayer_reference_v1.png', 1.06, 0.65, 0.97),
            ('isolation', 'isolation_reference_v1.png', 1.06, 0.65, 0.98),
            ('tabby_cat', 'tabby_character_v1.png', 1.00, 0.08, 1.00),
        ]
        self.pose_waist_max = {'base': 1.00, 'poise_glide': 1.00}
        for name, filename, normalization, alpha_thresh, crop_y in pose_specs:
            path = Path(root) / 'assets' / filename
            if not path.exists():
                continue
            sprite = np.asarray(Image.open(path).convert('RGBA'), dtype='f4') / 255
            h_full, w = sprite.shape[:2]
            h = max(1, int(round(h_full * crop_y)))
            sprite = sprite[:h, :, :]
            alpha = sprite[:, :, 3]
            weight = (sprite[:, :, :3].max(2) + .12) * np.where(alpha > alpha_thresh, alpha, 0)
            indexes = rng.choice(w * h, count, p=(weight / weight.sum()).ravel())
            indexes.sort()
            sy, sx = np.divmod(indexes, w)
            uv = np.column_stack([(sx / w - .5) * w / h, sy / h]).astype('f4') * normalization
            if name == 'gentle_open':
                uv = _converge_gentle_open(uv)
            gy2, gx2 = np.gradient(sprite[:, :, :3].max(2))
            self.pose_clouds[name] = (uv, sprite[sy, sx, :3], np.hypot(gx2, gy2)[sy, sx])
            self.pose_waist_max[name] = normalization

        # Dedicated dignified upright silhouette for stylized horizontal gliding (no distorted walk pose).
        self.pose_clouds['poise_glide'] = (self.uv.copy(), self.colors[0].copy(), self.reference_edge.copy())
        self._last_pose_key = None
        self._prev_pose_key = None
        self._pose_switch_t = -10.0

    def _choose_pose(self, t, cue, progress):
        """Select lyric-driven waist-up pose with restrained multi-phase choreography."""
        sc = cue.scene
        pose = cue.shot.pose
        breakdown = sc in ('illegal_args', 'glitch_solo', 'execution_barrage', 'countdown')
        if breakdown:
            return 'lowered', True
        if sc == 'nn_build_emerge':
            return ('prayer' if progress > 0.72 and 'prayer' in self.pose_clouds else 'hands_chest'), False
        if sc == 'circumference':
            return 'poise_glide', False
        if sc == 'time_travel':
            if progress < 0.42:
                return 'poise_glide', False
            if progress < 0.70:
                return 'reach_out', False
            return 'embrace_self', False
        if sc == 'satisfaction':
            return ('prayer' if 'prayer' in self.pose_clouds else pose), False
        if sc == 'trapped_sim':
            if progress < 0.38:
                return 'poise_glide', False
            return ('isolation' if 'isolation' in self.pose_clouds else 'embrace_self'), False
        if sc == 'tabby_cat':
            return 'tabby_cat', False
        if sc == 'god_girl':
            return 'gentle_open', False
        if sc == 'gender_clock':
            return 'poise_glide', False
        if sc == 'vibrations':
            return ('isolation' if 'isolation' in self.pose_clouds else 'prayer'), False
        if sc == 'completion':
            if progress < 0.58 and 'prayer' in self.pose_clouds:
                return 'prayer', False
            return 'hands_chest', False
        if sc == 'isolation_delete_nn':
            if progress < 0.24:
                return 'reach_out', False
            if progress < 0.72 and 'isolation' in self.pose_clouds:
                return 'isolation', False
            return 'embrace_self', False
        if sc == 'fragments':
            return ('isolation' if 'isolation' in self.pose_clouds else 'embrace_self'), False
        if sc == 'disheartened':
            return ('prayer' if 'prayer' in self.pose_clouds else pose), False
        if sc in ('love_nn_build', 'outro_shutdown'):
            return ('prayer' if 'prayer' in self.pose_clouds else pose), False
        if pose in ('spread_out', 'god'):
            return 'gentle_open', False
        return pose, False

    def pose_at(self, t, cue):
        duration = max(cue.end - cue.start, 1e-3)
        progress = float(np.clip((t - cue.start) / duration, 0.0, 1.0))
        pose, _ = self._choose_pose(t, cue, progress)
        return pose

    def _evaluate_pose(self, asset_pose, breakdown, t, cue, progress, duration, anim, audio_rms, audio_bass, beat_pulse):
        """Evaluate a single pose through a strict parent-child kinematic hierarchy:
        1) Head-local facial features (blink, gaze, lip breath, cat ears)
        2) Shoulder-anchored arms -> 80ms delayed forearm/hand follow-through
        3) Neck-pivoted head tilt (pure rotation, zero detaching translation)
        4) Root torso breath/glide/lean applied uniformly to the whole upper body
        """
        sc = cue.scene
        expr = cue.shot.expr
        key = (
            1 if expr == 'pain_smile' else
            3 if expr == 'breakdown' else
            2 if expr == 'cry' else
            1 if asset_pose in ('hands_chest', 'embrace_self', 'gentle_open', 'reach_out') else
            0
        )

        if asset_pose in self.pose_clouds:
            asset_uv, asset_colors, _ = self.pose_clouds[asset_pose]
            if asset_pose == 'tabby_cat':
                morph = _ease_continuity((t - cue.start - .08) / .55)
                uv = self.uv * (1 - morph) + asset_uv * morph
                colors = self.colors[key] * (1 - morph) + asset_colors * morph
            else:
                uv = asset_uv.copy()
                colors = asset_colors.copy()
        else:
            uv = self.uv.copy()
            colors = self.colors[key].copy()

        # Apply chapter/scene mood color grading before local shading
        colors = _apply_mood_grade(colors, sc)

        lm_key = asset_pose if asset_pose in POSE_LANDMARKS else 'base'
        lm = POSE_LANDMARKS[lm_key]
        neck_x, neck_y = lm['neck']
        spine_x, spine_y = lm['spine']

        x = uv[:, 0].copy()
        y = uv[:, 1].copy()

        is_gliding = (asset_pose == 'poise_glide')
        is_emotional = sc in ('isolation_delete_nn', 'fragments', 'disheartened', 'trapped_sim', 'trapped_red')
        is_upbeat = sc in ('tangents', 'stimulations', 'eggplant', 'tomato', 'tabby_cat', 'completion')
        is_dizzy = (sc == 'ac_dc')
        is_trance = (sc == 'role_trance')
        is_divine = (sc == 'god_girl')
        is_love = sc.startswith('love_nn_')

        # ------------------------------------------------------------------
        # STAGE 1: Head-Local Micro-Features (evaluated in head-local frame FIRST!)
        # ------------------------------------------------------------------
        gaze_x_dyn = float(np.clip(anim.gaze_x.v * 0.55 + np.sin(t * 0.90) * 0.18 + np.sin(t * 1.95) * 0.06, -1.0, 1.0))
        gaze_y_dyn = float(np.clip(anim.gaze_y.v * 0.55 + np.cos(t * 0.75) * 0.12, -1.0, 1.0))

        eyes_already_closed = (lm_key == 'base' and key == 1)
        if not eyes_already_closed:
            if sc == 'nn_build_emerge':
                blink_amt = float(1.0 - _smoothstep(0.72, 0.85, progress))
                if progress > 0.87:
                    blink_amt = max(blink_amt, _blink_envelope(t, 3.2, 0.4))
            elif sc == 'vibrations':
                blink_amt = max(0.85 * float(np.sin(progress * np.pi) ** 1.8), _blink_envelope(t, 3.6, 0.2))
            elif sc == 'outro_shutdown':
                blink_amt = max(float(_smoothstep(0.38, 0.84, progress)), _blink_envelope(t, 3.4, 0.1))
            elif is_dizzy or is_emotional:
                blink_amt = _blink_envelope(t, 2.35, 0.35)
            elif breakdown:
                blink_amt = max(_blink_envelope(t, 1.95, 0.15), float(beat_pulse ** 2) * 0.70)
            elif is_trance:
                blink_amt = max(0.26 + 0.14 * float(np.sin(t * 1.35)), _blink_envelope(t, 4.1, 0.9))
            elif is_upbeat:
                blink_amt = _blink_envelope(t, 2.80, 0.65)
            else:
                blink_amt = _blink_envelope(t, 3.40, 0.25)

            for ex, ey, rx, ry in lm['eyes']:
                e_dx = (x - ex) / rx
                e_dy = (y - ey) / ry
                eye_r2 = e_dx * e_dx + e_dy * e_dy
                eye_mask = np.exp(-eye_r2 * 1.45)
                iris_mask = np.exp(-eye_r2 * 2.8) * (1.0 - blink_amt)
                x += gaze_x_dyn * 0.0065 * iris_mask
                y += gaze_y_dyn * 0.0040 * iris_mask
                if blink_amt > 0.01:
                    lid_y = ey + ry * 0.15 - (e_dx * e_dx) * ry * 0.16
                    pull = 0.86 * blink_amt * eye_mask
                    y = y * (1.0 - pull) + lid_y * pull
                    lash_shade = 1.0 - 0.62 * blink_amt * eye_mask
                    colors *= lash_shade[:, None]

        # Subtle vocal lip-sync breath in head-local coordinates
        if audio_rms > 0.10 and not is_divine and sc not in ('outro_shutdown',):
            mx, my = lm['mouth']
            mouth_mask = np.exp(-(((x - mx) / 0.040) ** 2 + ((y - my) / 0.024) ** 2) * 2.2)
            vocal_open = float(np.clip((audio_rms - 0.10) * 0.85, 0.0, 0.75)) * (0.65 + 0.35 * float(np.sin(t * 13.5)))
            y += np.sign(y - my) * 0.0042 * vocal_open * mouth_mask

        # Cat-ear independent flicks (children of head, anchored cleanly at ear roots)
        if asset_pose == 'tabby_cat':
            ear_l = _smoothstep(-0.07, -0.14, x) * _smoothstep(-0.30, -0.22, x) * _smoothstep(0.26, 0.16, y)
            ear_r = _smoothstep(0.07, 0.14, x) * _smoothstep(0.30, 0.22, x) * _smoothstep(0.26, 0.16, y)
            flick_l = float(np.exp(-(((t % 1.85) - 0.45) / 0.075) ** 2))
            flick_r = float(np.exp(-((((t + 0.85) % 2.15) - 0.60) / 0.075) ** 2))
            x, y = _rotate_masked(x, y, -0.15, 0.21, np.deg2rad(-10.5 * flick_l - 2.0 * np.sin(t * 3.5)), ear_l)
            x, y = _rotate_masked(x, y, 0.15, 0.21, np.deg2rad(10.5 * flick_r + 2.0 * np.sin(t * 3.5 + 0.6)), ear_r)

        # ------------------------------------------------------------------
        # STAGE 2: Shoulder-Anchored Arms -> 80ms Delayed Wrist/Hand Follow-Through
        # (Zero independent translations that could slit shoulders or collarbones!)
        # ------------------------------------------------------------------
        if asset_pose == 'gentle_open':
            # Restrained gentle invitation: cubic-bezier(0.22, 1, 0.36, 1) ease-out + 80ms hand lag
            lag_t = max(cue.start, t - 0.080)
            lag_prog = float(np.clip((lag_t - cue.start) / duration, 0.0, 1.0))
            open_arm = _ease_restrained(min(1.0, progress / 0.65))
            open_hand = _ease_restrained(min(1.0, lag_prog / 0.65))

            breath_arm = 0.42 * open_arm + 0.32 * float(np.sin(t * 1.55)) + 0.14 * audio_bass
            breath_hand = 0.42 * open_hand + 0.32 * float(np.sin(lag_t * 1.55)) + 0.14 * audio_bass

            sh_l = lm['shoulder_l']
            sh_r = lm['shoulder_r']
            el_l = lm['elbow_l']
            el_r = lm['elbow_r']

            # Parent: upper arms anchored cleanly at shoulders (restrained ±3.0 deg max)
            arm_l = _smoothstep(-0.165, -0.245, x) * _smoothstep(0.525, 0.615, y)
            arm_r = _smoothstep(0.165, 0.245, x) * _smoothstep(0.525, 0.615, y)
            theta_l = np.deg2rad(3.2 * breath_arm)
            theta_r = np.deg2rad(-3.2 * breath_arm)
            x, y = _rotate_masked(x, y, sh_l[0], sh_l[1], theta_l, arm_l)
            x, y = _rotate_masked(x, y, sh_r[0], sh_r[1], theta_r, arm_r)

            # Child: forearms/hands inherit parent rotation and follow through 80ms later around elbows
            hand_l = _smoothstep(-0.240, -0.325, x) * _smoothstep(0.575, 0.665, y)
            hand_r = _smoothstep(0.240, 0.325, x) * _smoothstep(0.575, 0.665, y)
            # Transform elbow pivots by parent shoulder rotation so child pivot stays rigidly bound!
            cl, sl = float(np.cos(theta_l)), float(np.sin(theta_l))
            cr, sr = float(np.cos(theta_r)), float(np.sin(theta_r))
            cur_el_l = (sh_l[0] + (el_l[0] - sh_l[0]) * cl - (el_l[1] - sh_l[1]) * sl,
                        sh_l[1] + (el_l[0] - sh_l[0]) * sl + (el_l[1] - sh_l[1]) * cl)
            cur_el_r = (sh_r[0] + (el_r[0] - sh_r[0]) * cr - (el_r[1] - sh_r[1]) * sr,
                        sh_r[1] + (el_r[0] - sh_r[0]) * sr + (el_r[1] - sh_r[1]) * cr)
            x, y = _rotate_masked(x, y, cur_el_l[0], cur_el_l[1], np.deg2rad(2.3 * breath_hand), hand_l)
            x, y = _rotate_masked(x, y, cur_el_r[0], cur_el_r[1], np.deg2rad(-2.3 * breath_hand), hand_r)

        elif asset_pose == 'reach_out':
            # Restrained hierarchical reach: shoulder extension -> 75ms delayed wrist feathering
            lag_t = max(cue.start, t - 0.075)
            lag_prog = float(np.clip((lag_t - cue.start) / duration, 0.0, 1.0))
            reach_arm = _ease_restrained(min(1.0, progress / 0.62))
            reach_hand = _ease_restrained(min(1.0, lag_prog / 0.62))
            sh_r = lm['shoulder_r']
            el_r = lm['elbow_r']

            arm_mask = _smoothstep(0.09, 0.19, x) * _smoothstep(0.46, 0.56, y) * _smoothstep(0.90, 0.77, y)
            # Smooth radial foreshortening anchored strictly at shoulder pivot (zero tearing!)
            ext = 0.055 * (0.40 + 0.60 * reach_arm + 0.15 * float(np.sin(t * 2.1)))
            x += (x - sh_r[0]) * ext * arm_mask
            y += (y - sh_r[1]) * ext * arm_mask
            theta_sh = np.deg2rad(-3.0 * reach_arm + 1.2 * float(np.sin(t * 2.2)))
            x, y = _rotate_masked(x, y, sh_r[0], sh_r[1], theta_sh, arm_mask)

            # Child wrist/hand follow-through 75ms behind upper arm
            hand_mask = _smoothstep(0.20, 0.30, x) * _smoothstep(0.46, 0.56, y) * _smoothstep(0.86, 0.74, y)
            cr, sr = float(np.cos(theta_sh)), float(np.sin(theta_sh))
            cur_el = (sh_r[0] + (el_r[0] - sh_r[0]) * (1 + ext) * cr - (el_r[1] - sh_r[1]) * (1 + ext) * sr,
                      sh_r[1] + (el_r[0] - sh_r[0]) * (1 + ext) * sr + (el_r[1] - sh_r[1]) * (1 + ext) * cr)
            x, y = _rotate_masked(x, y, cur_el[0], cur_el[1], np.deg2rad(-2.2 * reach_hand + 1.4 * float(np.sin(lag_t * 2.4))), hand_mask)

        # Note: 'prayer', 'embrace_self', 'poise_glide', 'shush', 'lowered' keep shoulders/arms
        # rigidly cohesive with torso (zero local translations across collarbone/neck!).

        # ------------------------------------------------------------------
        # STAGE 3: Head Child of Torso (PURE Neck-Pivot Rotation, Zero Vertical Detach!)
        # ------------------------------------------------------------------
        head_nod_deg = 0.0
        if is_gliding:
            head_nod_deg = 1.4 * float(np.sin(t * 1.35))
        elif is_upbeat:
            head_nod_deg = 2.8 * float(np.sin(t * 3.8)) + 1.2 * audio_bass * float(np.cos(t * 1.9))
        elif is_dizzy:
            head_nod_deg = 4.5 * float(np.cos(t * 4.2))
        elif is_trance:
            head_nod_deg = -3.0 * float(np.sin(t * 1.35 - 0.5))
        elif is_divine:
            head_nod_deg = -1.4 * float(np.sin(t * 1.05))
        elif is_emotional:
            head_nod_deg = 2.6 * float(np.sin(t * 1.0)) + 1.8 * _ease_continuity(progress)
        elif breakdown:
            head_nod_deg = (1.0 if int(t * 9.0) % 2 == 0 else -1.0) * 5.2 * beat_pulse + 1.8 * float(np.sin(t * 7.5))
        elif is_love:
            head_nod_deg = 2.4 * float(np.sin(t * 3.0))
        elif sc == 'outro_shutdown':
            head_nod_deg = 3.5 * _ease_continuity(progress)
        else:
            head_nod_deg = 1.6 * float(np.sin(t * 1.45))

        head_mask = _smoothstep(neck_y + 0.055, neck_y - 0.095, y)
        x, y = _rotate_masked(x, y, neck_x, neck_y, np.deg2rad(head_nod_deg), head_mask)

        # Flowing hair secondary follow-through (child of head; lags softly behind glide/sway)
        hair = np.clip((np.abs(x) - .13) * 5, 0, 1) * np.clip((.68 - y) * 4, 0, 1)
        wind_speed = 2.5 if breakdown else 2.05
        wind = t * wind_speed + self.phase
        curl = np.sin(wind) + .32 * np.sin(wind * 2.05 + x * 20.0)
        hair_lag_x = -0.0055 * float(np.sin(progress * np.pi)) if is_gliding else 0.0
        x += (curl * .0052 + hair_lag_x) * hair
        y += np.cos(wind * .72 + x * 13.0) * .0022 * hair

        # ------------------------------------------------------------------
        # STAGE 4: Continuous Dark Cyber-Simulation Torso Shading & Soft Waist Feather
        # ------------------------------------------------------------------
        skin = (colors.max(1) > .48) & (colors[:, 0] > colors[:, 2] * .76)
        if asset_pose == 'gentle_open':
            hands = skin & (np.abs(x) > .24)
        elif asset_pose == 'reach_out':
            hands = skin & (x > .16) & (y > .38)
        elif asset_pose == 'prayer':
            hands = skin & (np.abs(x) < .13) & (y > .44) & (y < .82)
        elif asset_pose == 'isolation':
            hands = (colors.max(1) > .34) & (x > -.10) & (x < .14) & (y > .51) & (y < .75)
        elif asset_pose in ('shush', 'poise_glide'):
            hands = skin & (np.abs(x) < .10) & (y > .48)
        elif asset_pose == 'tabby_cat':
            hands = np.zeros(len(x), bool)
        else:
            hands = skin & (y > .66) & (np.abs(x) < .22)
        arms = (np.abs(y - (.79 + np.abs(x) * .55)) < .075) & (y > .70) if asset_pose == 'embrace_self' else np.zeros(len(x), bool)

        boundary = .48 + .20 * np.clip(np.abs(x) / .22, 0, 1)
        blend = np.clip((y - boundary) / .20, 0, 1)
        blend = blend * blend * (3 - 2 * blend)
        lateral = np.clip((.39 - np.abs(x)) / .13, 0, 1)
        blend *= lateral * lateral * (3 - 2 * lateral) * (~hands) * (~arms)
        if asset_pose == 'tabby_cat':
            tabby_body = np.clip((y - .50) / .24, 0, 1)
            tabby_body = tabby_body * tabby_body * (3 - 2 * tabby_body)
            blend = np.maximum(blend, tabby_body * .82)

        stars = np.maximum(0, np.sin(self.phase * 41.7)) ** 120
        blue = np.column_stack([.018 + stars * .18, .024 + stars * .23, .055 + stars * .36])
        if breakdown:
            blue = np.column_stack([.045 + stars * .4, .004 + stars * .015, .008 + stars * .02])
        colors = colors * (1 - blend[:, None]) + blue * blend[:, None]

        # Soft feather along the waist cut-off so the waist-up subject blends cleanly
        waist_max = self.pose_waist_max.get(lm_key, 1.00)
        waist_fade = 1.0 - 0.82 * _smoothstep(waist_max * 0.87, waist_max * 0.995, y)
        colors *= waist_fade[:, None]
        x += np.sin(t * .8 + self.phase) * blend * .007
        y += np.cos(t * .7 + self.phase) * blend * .005

        # ------------------------------------------------------------------
        # STAGE 5: Root Whole-Body Transform (Uniform Gliding, 2-4px Breathing, Spine Lean)
        # ------------------------------------------------------------------
        glide_dx = 0.0
        # Minimalist 2-4px sine-wave breathing float (0.006 * 446px ≈ 2.7px)
        root_dy = -0.0060 * float(np.sin(t * 1.85))
        extra_lean_deg = 0.0

        if is_gliding:
            # Stylized mechanical-grace horizontal gliding (zero distorted gait!)
            eased = _ease_continuity(progress)
            if sc == 'circumference':
                glide_dx = -0.065 * float(np.sin(eased * np.pi))
            elif sc == 'time_travel':
                sub_p = _ease_continuity(min(1.0, progress / 0.42))
                glide_dx = (sub_p - 0.5) * 0.12
            elif sc == 'trapped_sim':
                glide_dx = float(np.sin(eased * np.pi * 1.5)) * 0.045
            elif sc == 'gender_clock':
                glide_dx = (eased - 0.5) * 0.14
            # Strictly 2.5px gentle vertical breathing wave
            root_dy = -0.0056 * float(np.sin(t * 1.75))
            extra_lean_deg = 0.8 * float(np.sin(t * 1.1))
        elif is_upbeat:
            root_dy = -0.0075 * float(np.sin(t * 3.2))
            extra_lean_deg = 2.0 * float(np.sin(t * 1.9))
            if sc == 'tangents':
                root_dy = -0.012 * float(np.sin(t * 2.6))
                extra_lean_deg = 3.0 * float(np.cos(t * 2.6))
        elif is_dizzy:
            extra_lean_deg = 5.0 * float(np.sin(t * 3.4))
            glide_dx = 0.016 * float(np.sin(t * 2.4))
            root_dy = 0.010 * float(np.cos(t * 4.8))
        elif is_trance:
            extra_lean_deg = 3.2 * float(np.sin(t * 1.35))
            glide_dx = 0.014 * float(np.sin(t * 1.35))
            root_dy = 0.007 * float(np.sin(t * 2.70))
        elif is_divine:
            root_dy = -0.018 * float(np.sin(t * 1.45))
        elif is_emotional:
            # Cohesive subtle whole-body sigh & tremor (never splits neck or arms!)
            shiver = float(np.sin(t * 26.0)) * (0.0014 + 0.0014 * anim.tear.v)
            glide_dx = shiver
            root_dy = 0.008 * _ease_continuity(progress) - 0.0045 * float(np.sin(t * 1.6))
            extra_lean_deg = -1.6 * _ease_continuity(progress)
        elif breakdown:
            tremor = float(np.sin(t * 37.0)) * (0.0030 + 0.0085 * beat_pulse)
            glide_dx = tremor
            root_dy = -0.016 * beat_pulse
            extra_lean_deg = 3.5 * float(np.sin(t * 4.3)) * beat_pulse
        elif is_love:
            root_dy = -0.0075 * float(np.sin(t * 2.8))
            extra_lean_deg = 1.8 * float(np.sin(t * 1.6))
        elif sc == 'outro_shutdown':
            root_dy = 0.012 * _ease_continuity(progress)

        # Rotate the ENTIRE connected upper body cleanly around spine root (spine_x, spine_y)
        angle = np.deg2rad(anim.head_tilt.v * 0.70 + anim.body_lean.v * 0.30 + extra_lean_deg)
        ca, sa = float(np.cos(angle)), float(np.sin(angle))
        px = spine_x + (x - spine_x) * ca - (y - spine_y) * sa
        py = spine_y + (x - spine_x) * sa + (y - spine_y) * ca

        scale = 340 * anim.char_scale.v * (.85 + .15 * anim.cam_zoom.v)
        cx = (anim.char_x.v + glide_dx) * 960 - anim.cam_x.v * 90
        cy = 34 + (anim.char_y.v + root_dy) * 446 - anim.cam_y.v * 50

        left, right = np.quantile(px, [.002, .998]) * scale
        if right - left > 870:
            scale *= 870 / (right - left)
            left, right = np.quantile(px, [.002, .998]) * scale
        cx = float(np.clip(cx, 40 - left, 920 - right))
        points = np.column_stack([(cx + px * scale) / 480 - 1, 1 - (cy + (py - .56) * scale) / 320]).astype('f4')
        return points, colors, cx, cy, scale

    def target(self, t, cue, anim, audio_rms=0.0, audio_bass=0.0, beat_pulse=0.0):
        sc = cue.scene
        duration = max(cue.end - cue.start, 1e-3)
        progress = float(np.clip((t - cue.start) / duration, 0.0, 1.0))

        asset_pose, breakdown = self._choose_pose(t, cue, progress)
        pose_key = (sc, asset_pose)

        # Track smooth pose continuity across state switches (reset cleanly on large seeks or hard cuts)
        if self._last_pose_key is None or abs(t - self._pose_switch_t) > 12.0 or cue.shot.hard_cut:
            self._last_pose_key = pose_key
            self._prev_pose_key = None
            self._pose_switch_t = t - 10.0
        elif pose_key != self._last_pose_key:
            self._prev_pose_key = self._last_pose_key
            self._last_pose_key = pose_key
            self._pose_switch_t = t

        points, colors, cx, cy, scale = self._evaluate_pose(
            asset_pose, breakdown, t, cue, progress, duration, anim, audio_rms, audio_bass, beat_pulse
        )

        # Smooth cubic-bezier(0.4, 0, 0.2, 1) continuity blend during pose transitions
        blend_dur = 0.52
        dt_sw = t - self._pose_switch_t
        if self._prev_pose_key is not None and 0.0 <= dt_sw < blend_dur:
            prev_pose = self._prev_pose_key[1]
            if prev_pose != asset_pose:
                prev_pts, prev_cols, _, _, _ = self._evaluate_pose(
                    prev_pose, breakdown, t, cue, progress, duration, anim, audio_rms, audio_bass, beat_pulse
                )
                w = _ease_continuity(dt_sw / blend_dur)
                points = prev_pts * (1.0 - w) + points * w
                colors = prev_cols * (1.0 - w) + colors * w

        vis = 0 if t < 14.9 else np.clip(anim.visibility.v, 0, 1)
        if sc == 'nn_build_emerge':
            vis = float(np.clip((progress - .08) / .80, 0, 1))
        dissolve = np.clip(anim.dissolve.v, 0, 1)
        if sc == 'outro_shutdown':
            dissolve = _ease_continuity(progress)
        dust = (np.sin(self.phase * 17) * .5 + .5) < dissolve
        points[dust, 1] += dissolve * (.2 + self.phase[dust] * .16)
        points[dust, 0] += np.sin(self.phase[dust]) * dissolve * .16
        colors *= np.asarray(vis)[..., None] if np.ndim(vis) else vis
        colors[dust] *= 1 - dissolve

        # Flowing tear filaments occupy a small stable subset, leaving eyes intact.
        if anim.tear.v > .05:
            k = min(320, len(points) // 80)
            phase = (t * .65 + self.phase[:k]) % 1
            points[:k, 0] = (cx + np.where(np.arange(k) % 2 == 0, -.09, .09) * scale) / 480 - 1
            points[:k, 1] = 1 - (cy + (-.19 + phase * .23) * scale) / 320
            colors[:k] = np.array([1, .03, .08] if breakdown else [.55, .85, 1]) * anim.tear.v * (1 - phase[:, None])

        return np.column_stack([points, colors]).astype('f4')
