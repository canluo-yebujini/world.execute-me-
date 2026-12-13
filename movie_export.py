"""Deterministic GPU-frame export with original MP3 soundtrack."""
from pathlib import Path
import subprocess
import imageio_ffmpeg
class MovieWriter:
 def __init__(self,path,width,height,fps,audio,start,duration):
  self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
  self.log=self.path.with_suffix('.ffmpeg.log').open('wb')
  command=[imageio_ffmpeg.get_ffmpeg_exe(),'-y','-v','warning','-f','rawvideo','-pix_fmt','rgb24','-s',f'{width}x{height}','-r',str(fps),'-i','-']
  if audio:command+=['-ss',str(start),'-i',str(audio)]
  command+=['-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p']
  if audio:command+=['-c:a','aac','-b:a','192k']
  command+=['-t',str(duration),'-movflags','+faststart',str(self.path)]
  self.process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=self.log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 def write(self,data):self.process.stdin.write(data)
 def close(self):
  self.process.stdin.close();code=self.process.wait(timeout=60);self.log.close()
  if code:raise RuntimeError(f'Video export failed: see {self.path.with_suffix(".ffmpeg.log")}')
