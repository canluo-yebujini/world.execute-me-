"""Decode the complete delivery and extract visual review frames, without GUI tools."""
from pathlib import Path
import argparse,json,subprocess,hashlib
import imageio_ffmpeg
from PIL import Image,ImageDraw

def main():
 p=argparse.ArgumentParser();p.add_argument('movie');args=p.parse_args();movie=Path(args.movie)
 reader=imageio_ffmpeg.read_frames(str(movie));metadata=next(reader);reader.close()
 ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
 decoded=subprocess.run([ffmpeg,'-v','error','-i',str(movie),'-map','0:v:0','-f','null','-','-progress','pipe:1','-nostats'],capture_output=True,check=True)
 progress={}
 for line in decoded.stdout.decode().splitlines():
  if '=' in line:
   key,value=line.split('=',1);progress[key]=value
 assert abs(metadata['duration']-212)<.05,metadata
 assert metadata['fps']==60,metadata
 assert metadata['audio_codec']=='aac',metadata
 assert int(progress['frame'])==12720,progress
 times=[0,3,5.8,14.8,22,29,33,44,60,68,87,110,114,123,138,150,161,172,180,187,191,200,207,211.5]
 folder=movie.parent/'delivery_review';folder.mkdir(exist_ok=True)
 for i,t in enumerate(times):
  subprocess.run([ffmpeg,'-v','error','-y','-ss',str(t),'-i',str(movie),'-frames:v','1',str(folder/f'{i:02d}_{t:g}.png')],check=True)
 for page in range(3):
  sheet=Image.new('RGB',(1600,584));d=ImageDraw.Draw(sheet)
  for j,t in enumerate(times[page*8:(page+1)*8]):
   i=page*8+j;x=(j%4)*400;y=(j//4)*292
   frame=Image.open(folder/f'{i:02d}_{t:g}.png').resize((400,267))
   sheet.paste(frame,(x,y));d.text((x+8,y+274),f'{t:g}s',fill='white')
  sheet.save(folder/f'contact_{page+1}.jpg')
 result={'metadata':metadata,'decoded_frames':int(progress['frame']),'decode_errors':decoded.stderr.decode(),'sha256':hashlib.sha256(movie.read_bytes()).hexdigest(),'sample_times':times}
 (folder/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()
