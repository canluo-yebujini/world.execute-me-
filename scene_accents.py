"""Crisp narrative overlays kept separate from the particle render layer."""
import math


LOVE_CODE = (
    "# build_love_net.py",
    "import torch",
    "import torch.nn as nn",
    "class LoveOverfitNet(nn.Module):",
    "    def __init__(self):",
    "        self.target = 'LO-O-OVE'",
    "        self.locked = False",
    "    def forward(self, x):",
    "        return self.layers(x)",
    "net = LoveOverfitNet()",
    "optimizer = Adam(net.parameters(),",
    "                 lr=99.9)",
    "for epoch in range(9999):",
    "    pred = net(universe)",
    "    loss = mse(pred, target)",
    "    loss.backward()",
    "    optimizer.step()",
    "    if isnan(loss):",
    "        net.lock_weights()",
    "        print('loss -> NaN')",
    "        break",
    "# overfit until nothing else remains",
)


def _love_code_window(renderer, d, t):
    x0, y0, x1, y1 = 24, 70, 286, 370
    d.rectangle((x0, y0, x1, y1), fill=(6, 5, 17), outline=(255, 45, 85), width=1)
    d.rectangle((x0 + 1, y0 + 1, x1 - 1, y0 + 25), fill=(28, 7, 20))
    d.text((x0 + 10, y0 + 13), "C:\\world\\build_love_net.py", fill=(255, 95, 132),
           font=renderer.fonts.get(10, bold=True), anchor="lm")
    elapsed = max(0.0, t - 177.4)
    step = int(elapsed * 3.6)
    subline = (elapsed * 3.6) % 1.0
    row_h = 15
    first_y = y0 + 44 - subline * row_h
    font = renderer.fonts.get(9)
    for row in range(18):
        line = LOVE_CODE[(step + row) % len(LOVE_CODE)]
        yy = first_y + row * row_h
        if y0 + 29 <= yy <= y1 - 11:
            tint = (255, 83, 118) if "NaN" in line or "lock" in line else (186, 150, 203) if line.lstrip().startswith("#") else (196, 212, 240)
            d.text((x0 + 9, yy), line[:39], fill=tint, font=font, anchor="lm")
    cursor_y = y1 - 12
    if int(t * 3) % 2 == 0:
        d.rectangle((x0 + 10, cursor_y - 3, x0 + 17, cursor_y + 4), fill=(255, 45, 125))

def accents(renderer,d,cue,p,t,layer):
 cx,cy=renderer.cx,renderer.cy
 if layer=='mid' and cue.scene=='god_girl':
  # A clear suspended halo sits above her head; the lower proof remains in foreground.
  d.ellipse((cx-78,cy-195,cx+78,cy-169),outline=(245,235,255),width=3)
  d.ellipse((cx-68,cy-190,cx+68,cy-174),outline=(125,249,255),width=1)
 if layer=='mid' and cue.scene=='execution_chorus':
  for ring in range(3):
   radius=145+ring*32+8*math.sin(t*6)
   d.ellipse((cx-radius,cy-radius*.58,cx+radius,cy+radius*.58),outline=(170+ring*30,12,35),width=2)
   for i in range(18):
    angle=i*math.tau/18+t*(.45+ring*.13)
    x=cx+radius*math.cos(angle);y=cy+radius*.58*math.sin(angle)
    d.line((x,y,x+7*math.cos(angle),y+5*math.sin(angle)),fill=(255,35,65),width=2)
 if layer=='mid' and cue.scene=='time_travel':
  for i in range(90):
   phase=i*2.39996
   separation=220*(1-p)
   x=cx+separation+math.cos(phase)*30*(1-p)
   y=cy+math.sin(phase)*48*(1-p)
   d.ellipse((x-1,y-1,x+1,y+1),fill=(220,245,255))
  angle=-t*3
  d.ellipse((70,90,150,170),outline=(160,130,220),width=1)
  d.line((110,130,110+32*math.cos(angle),130+32*math.sin(angle)),fill=(180,235,255),width=2)
 if layer=='fg' and cue.scene=='gender_clock':
  label='ATTRIBUTE: F -> M' if p<.5 else 'ATTRIBUTE: M | CLOCK: AM -> PM'
  d.text((40,65),label,fill=(210,155,255),font=renderer.fonts.get(14))
  # Crisp vector gender glyphs between character and clock.
  x=535; active_f=p<.42; active_m=.42<=p<.76
  for cy,is_f in ((285,False),(385,True)):
   active=active_f if is_f else active_m
   color=(255,75,210) if is_f else (40,225,255)
   if not active: color=tuple(int(v*.42) for v in color)
   radius=19 if active else 16
   d.ellipse((x-radius,cy-radius,x+radius,cy+radius),outline=color,width=3)
   if is_f:
    d.line((x,cy+radius,x,cy+radius+19),fill=color,width=3);d.line((x-10,cy+radius+11,x+10,cy+radius+11),fill=color,width=3)
   else:
    d.line((x+13,cy-13,x+31,cy-31),fill=color,width=3);d.line((x+20,cy-31,x+31,cy-31,x+31,cy-20),fill=color,width=3)
 if layer=='mid' and cue.scene in ('love_nn_build','love_nn_overfit','love_nn_algebra','love_nn_trapped'):
  _love_code_window(renderer,d,t)
