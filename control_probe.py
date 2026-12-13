"""Drive actual Pygame keyboard events through the app, with state assertions."""
import pygame
class ControlProbe:
 def __init__(self):self.paused_time=None;self.checks=[]
 def step(self,frame,audio):
  actions={5:pygame.K_SPACE,20:pygame.K_RIGHT,25:pygame.K_LEFT,30:pygame.K_r,35:pygame.K_SPACE,50:pygame.K_q}
  if frame==6:
   assert audio.paused;self.paused_time=audio.get_time();self.checks.append('Space pauses')
  if frame==18:
   assert audio.get_time()==self.paused_time;self.checks.append('Paused time stays frozen')
  if frame==21:
   assert audio.paused and abs(audio.get_time()-4)<.001;self.checks.append('Right seeks while paused')
  if frame==26:
   assert audio.get_time()==0;self.checks.append('Left returns to first cue')
  if frame==31:
   assert audio.get_time()==0;self.checks.append('R resets playback')
  if frame==45:
   assert not audio.paused and audio.get_time()>0;self.checks.append('Space resumes')
  if frame in actions:pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=actions[frame]))
 def finish(self):
  assert len(self.checks)==6,self.checks
  print('CONTROL PROBE PASSED: '+', '.join(self.checks)+', Q exits',flush=True)
