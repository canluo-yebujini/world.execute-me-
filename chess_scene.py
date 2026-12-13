"""Perspective chess scene with an anatomically drawn divine hand."""
from typing import Tuple
from PIL import ImageDraw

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
    # Anchor the pinching fingertips to the queen crown, then release/retract.
    hand = self._divine_hand
    anchor_x, anchor_y = self._divine_anchor
    x = int(qx - anchor_x + retract * 310)
    y = int(qy - 48 - anchor_y - retract * 230)
    canvas = d._image
    # HiDpiDraw scales vector geometry; paste uses raw canvas coordinates.
    scale = getattr(d, '_scale', 1)
    if scale != 1:
        hand = self._divine_hand_hidpi
    canvas.paste(hand, (int(x * scale), int(y * scale)), hand)
