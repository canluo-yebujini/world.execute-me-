"""Bounded realtime playback telemetry and precise frame pacing."""
import time,json
from pathlib import Path

class FramePacer:
 def __init__(self,rate=60):self.period=1/rate;self.deadline=time.perf_counter();self.previous=self.deadline
 def tick(self):
  self.deadline+=self.period
  remaining=self.deadline-time.perf_counter()
  if remaining>.001:time.sleep(remaining-.001)
  while time.perf_counter()<self.deadline:pass
  now=time.perf_counter();dt=now-self.previous;self.previous=now
  if now-self.deadline>self.period:self.deadline=now
  return dt

class PlaybackReport:
 def __init__(self,path,renderer):
  self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
  self.renderer=renderer;self.scenes={};self.started=time.perf_counter();self.frames=0;self.maximum_lag=0
  self.rss=[];self.last_sample=-1
  try:
   import psutil
   self.process=psutil.Process()
  except ImportError:self.process=None
 def frame(self,scene,dt,t,lag):
  self.frames+=1;self.maximum_lag=max(self.maximum_lag,max(0,lag))
  stats=self.scenes.setdefault(scene,{'frames':0,'seconds':0.,'max_frame_ms':0.})
  stats['frames']+=1;stats['seconds']+=dt;stats['max_frame_ms']=max(stats['max_frame_ms'],dt*1000)
  second=int(t)
  if second!=self.last_sample and self.process:
   self.last_sample=second
   # At most 213 samples for one complete song; bounded even after repeated playback.
   sample={'t':t,'main_mb':self.process.memory_info().rss/1048576,'children_mb':sum(c.memory_info().rss for c in self.process.children() if c.is_running())/1048576}
   self.rss.append(sample);self.rss=self.rss[-220:]
 def close(self,t,backend):
  elapsed=time.perf_counter()-self.started
  report={'renderer':self.renderer,'media_end':t,'backend':backend,'frames':self.frames,'elapsed':elapsed,'average_fps':self.frames/elapsed,'maximum_target_lag':self.maximum_lag,'scenes':self.scenes,'memory_samples':self.rss}
  self.path.write_text(json.dumps(report,indent=2),encoding='utf-8')
