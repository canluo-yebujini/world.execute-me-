"""Musical event timing: nearby actual spectral attacks anchor storyboard beats."""
import numpy as np
class BeatEvents:
 def __init__(self,features,timeline):
  self.events={}
  for cue in timeline:
   count={'isolation_delete_nn':6,'execution_barrage':12,'countdown':7}.get(cue.scene)
   if not count:continue
   nominal=np.linspace(cue.start,cue.end,count,endpoint=False)
   times=[]
   for center in nominal:
    lo=max(int(cue.start*100),int((center-.13)*100));hi=min(len(features.data),int((center+.14)*100)+1)
    times.append((lo+int(np.argmax(features.data[lo:hi,2])))/100 if hi>lo else float(center))
   self.events[cue.scene]=np.array(times)
 def count(self,scene,t):return int(np.searchsorted(self.events.get(scene,[]),t,side='right'))
 def pulse(self,scene,t):
  events=self.events.get(scene)
  if events is None:return 0.
  past=events[events<=t]
  return float(np.exp(-(t-past[-1])*28)) if len(past) else 0.
