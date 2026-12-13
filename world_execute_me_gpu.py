"""GPU particle edition. Run: python world_execute_me_gpu.py --particles 50000"""
from pathlib import Path
import argparse, time
import sys
import numpy as np
from PIL import Image, ImageDraw
import pygame
try:
 import moderngl
except ImportError as exc:
 raise SystemExit(
  f"ModernGL is unavailable in this interpreter:\n  {sys.executable}\n"
  "Open world_execute_me.code-workspace in VS Code, select the shared "
  "..\\..\\.venv interpreter, or run start_gpu.bat once to add moderngl==5.13.0."
 ) from exc
import world_execute_me_4 as story
from gpu_support import AudioFeatures, TargetWorker
from reference_cloud import ReferenceCloud
from spatial_targets import SpatialTargets
from audio_clock import AudioClock
from chess_scene import _draw_chess_scene
from types import MethodType
from playback_diagnostics import FramePacer, PlaybackReport
from beat_events import BeatEvents
from movie_export import MovieWriter
from control_probe import ControlProbe
from scene_accents import accents

ROOT = Path(__file__).resolve().parent
TARGET_FPS = 120
SUPERSAMPLE = 2

class HiDpiDraw:
 """Scale Pillow drawing calls and fonts onto a supersampled canvas."""
 def __init__(self,draw,scale=SUPERSAMPLE):self._draw=draw;self._scale=scale
 def _coords(self,value):
  if isinstance(value,(tuple,list)):
   return type(value)(self._coords(v) for v in value)
  return value*self._scale if isinstance(value,(int,float)) else value
 def __getattr__(self,name):
  fn=getattr(self._draw,name)
  if name in ('rectangle','ellipse','polygon','line'):
   def wrapped(xy,*args,**kwargs):
    xy=self._coords(xy)
    if 'width' in kwargs:kwargs['width']=max(1,int(kwargs['width']*self._scale))
    elif name=='line' and len(args)>1 and isinstance(args[1],(int,float)):
     args=list(args);args[1]=max(1,int(args[1]*self._scale))
    return fn(xy,*args,**kwargs)
   return wrapped
  if name=='text':
   def wrapped(xy,*args,**kwargs):
    xy=self._coords(xy);font=kwargs.get('font')
    if font is None and len(args)>2:font=args[2]
    if font is not None and hasattr(font,'font_variant'):
     large=font.font_variant(size=max(1,int(font.size*self._scale)))
     if 'font' in kwargs:kwargs['font']=large
     elif len(args)>2:args=list(args);args[2]=large
    if 'spacing' in kwargs:kwargs['spacing']*=self._scale
    return fn(xy,*args,**kwargs)
   return wrapped
  return fn

def save_screenshot(path, width, height, gl_screen):
 output=Path(path).expanduser()
 if not output.is_absolute():output=Path.cwd()/output
 output.parent.mkdir(parents=True,exist_ok=True)
 frame=Image.frombytes('RGB',(width,height),gl_screen.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
 # Passing a Python file object keeps non-ASCII Windows paths out of native filename APIs.
 with output.open('wb') as stream:frame.save(stream,format='PNG')

UPDATE = '''#version 330
in vec2 pos; in vec2 vel; in vec3 color;
in vec2 target; in vec3 tint;
out vec2 next_pos; out vec2 next_vel; out vec3 next_color;
uniform float dt; uniform float clock; uniform float pulse; uniform float burst; uniform float morph;
uniform int character_start;
void main(){
 float id=float(gl_VertexID); float phase=id*2.399963;
 // Divergence-free field: curl of sin(x+t)*sin(y-t).
 vec2 curl=vec2(sin(pos.x*9.+clock)*cos(pos.y*9.-clock),
 -cos(pos.x*9.+clock)*sin(pos.y*9.-clock));
 bool character=gl_VertexID>=character_start;
 vec2 force=(target-pos)*(character?200.:100.)-vel*(character?26.:17.)+curl*(character?.003:.035);
 force+=vec2(cos(phase),sin(phase))*pulse*(character?.012:.22);
 force+=normalize(pos+vec2(.001))*burst*(character?.05:20.);
 if(character && morph>.001){
  float envelope=sin(morph*3.14159);
  force+=vec2(sin(phase*1.7+clock*2.),cos(phase*1.31-clock))*(morph*22.*envelope);
 }
 next_vel=vel+force*dt; next_pos=pos+next_vel*dt;
 next_color=mix(color,tint,1.-exp(-dt*18.));
}'''
VERT = '''#version 330
in vec2 pos; in vec2 vel; in vec3 color;
out vec3 c; out float opacity; uniform float point_size; uniform float morph; uniform int character_start;
void main(){bool character=gl_VertexID>=character_start;gl_Position=vec4(pos,0,1);gl_PointSize=point_size+min(length(vel),1.);
opacity=(color.b<0.?.35:1.)*(character?1.-morph*.38:1.);c=abs(color);gl_PointSize*=color.b<0.?.85:1.;}'''
FRAG = '''#version 330
in vec3 c; in float opacity; out vec4 frag;
void main(){float r=length(gl_PointCoord-.5)*2.; if(r>1. || max(c.r,max(c.g,c.b))<.006)discard;
float w=exp(-r*r*2.)*opacity; frag=vec4(c*w,w);}'''
QUAD = '''#version 330
out vec2 uv;
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.-1.,0,1);}'''
POST = '''#version 330
in vec2 uv; out vec4 frag; uniform sampler2D scene; uniform sampler2D history;
uniform sampler2D hud; uniform sampler2D backdrop; uniform vec2 pixel; uniform float persistence;
uniform float bloom; uniform int mode; uniform float glitch; uniform float clock; uniform vec2 face_center;
uniform float beat_pulse; uniform float exec_tier;
float hash1(float x){return fract(sin(x*127.1+311.7)*43758.5453);}
float hash2(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float vnoise(vec2 p){
 vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(hash2(i),hash2(i+vec2(1.,0.)),f.x),
            mix(hash2(i+vec2(0.,1.)),hash2(i+vec2(1.,1.)),f.x),f.y);
}
vec3 sampleComposite(vec2 p){
 vec2 cp=clamp(p,vec2(0.),vec2(1.));
 vec4 sc=texture(scene,cp);
 vec3 bg=texture(backdrop,vec2(cp.x,1.-cp.y)).rgb;
 return mix(bg,sc.rgb,sc.a);
}
// Color-Doppler / chromatic spectral ramp: deep royal-blue -> electric cyan -> neon magenta -> crimson -> amber
vec3 dopplerPalette(float x){
 x=fract(x);
 vec3 a=vec3(.04,.38,1.0);
 vec3 b=vec3(.00,.95,1.0);
 vec3 c=vec3(.96,.12,.86);
 vec3 d=vec3(1.0,.05,.18);
 vec3 e=vec3(1.0,.82,.20);
 if(x<.24)return mix(a,b,x/.24);
 if(x<.50)return mix(b,c,(x-.24)/.26);
 if(x<.78)return mix(c,d,(x-.50)/.28);
 return mix(d,e,(x-.78)/.22);
}
void main(){
 vec3 c=texture(scene,uv).rgb;
 if(mode==0){c/=max(texture(scene,uv).a,1.);frag=vec4(max(c,texture(history,uv).rgb*persistence),max(min(texture(scene,uv).a,1.),texture(history,uv).a*persistence));return;}
 float g=clamp(glitch,0.,1.);
 float g2=g*g;
 float kick=clamp(beat_pulse,0.,1.);
 float tier=clamp(exec_tier,0.,1.);
 vec2 res=vec2(textureSize(scene,0));
 // 1. Camera shake + instantaneous directional kick vector
 float shakeAng=floor(clock*26.)*2.39996+sin(clock*13.7)*1.2;
 float shakeAmp=(g2*.015+kick*g*.024)*(1.+tier*.45);
 vec2 shakeDir=vec2(cos(shakeAng),sin(shakeAng)*.58);
 vec2 fxUV=clamp(uv+shakeDir*shakeAmp,vec2(0.),vec2(1.));
 // 2. Multi-scale horizontal signal tearing (strictly gated above g>0.20 so emotional scenes never slice the body)
 float tearEnv=smoothstep(.20,.42,g);
 float tTick=floor(clock*18.);
 float macroBand=floor(fxUV.y*18.+sin(clock*5.3)*1.8);
 float macroRand=hash1(macroBand*13.7+tTick*3.1);
 float macroGate=step(.92-g*.48-kick*tearEnv*.14,macroRand)*tearEnv;
 float macroShift=(hash1(macroBand*7.3+tTick*5.7)*2.-1.)*macroGate*(g*.048+kick*g*.040);
 float fineRow=floor(fxUV.y*165.);
 float fineRand=hash1(fineRow*1.91+floor(clock*30.));
 float fineGate=step(.955-g*.22-kick*tearEnv*.10,fineRand)*tearEnv;
 float fineShift=(hash1(fineRow*4.13+floor(clock*24.))*2.-1.)*fineGate*(g*.028+kick*g*.018);
 float waveDrift=sin(fxUV.y*28.+clock*24.)*g2*.0045*tearEnv;
 vec2 tornUV=clamp(fxUV+vec2(macroShift+fineShift+waveDrift,0.),vec2(0.),vec2(1.));
 // 3. Organic spreading mosaic pixelation + datamosh macroblock displacement (gated above g>0.22)
 float mosaicEnv=smoothstep(.22,.45,g);
 vec2 delta=fxUV-face_center;
 float radial=length(delta*vec2(1.15,1.0));
 float faceProtect=1.-smoothstep(.08,.34,radial);
 // Smooth clustered corruption field (horizontal signal bands + organic blobs, NOT uniform confetti)
 float clusterField=vnoise(vec2(fxUV.x*6.5+floor(clock*9.)*.7,fxUV.y*14.0-floor(clock*11.)*.4))*.55
                   +vnoise(vec2(fxUV.x*16.0-floor(clock*13.)*.5,fxUV.y*34.0+floor(clock*7.)*.6))*.45;
 float bandBoost=smoothstep(.58,.92,sin(fxUV.y*24.+clock*16.)*.5+.5)*.22*g;
 float spreadRadius=smoothstep(.92-g*.88,.20-g*.12,radial)*.24;
 float mosaicMask=smoothstep(.88-g*.56-kick*mosaicEnv*.12,.97-g*.44,clusterField+bandBoost+spreadRadius)*mosaicEnv;
 // Protect heroine eyes on early/mid hits; let peak 11-12th execution overwhelm cleanly
 mosaicMask*=1.-faceProtect*(1.-tier*.58)*.86;
 // Two-scale rectangular mosaic blocks (wide MPEG strips + coarser datamosh blocks)
 vec2 coarseGrid=mix(vec2(58.,42.),vec2(26.,22.),g*.65+tier*.35);
 vec2 stripGrid=vec2(34.,96.);
 float useStrip=step(.55,hash2(floor(fxUV*12.)+tTick));
 vec2 mGrid=mix(coarseGrid,stripGrid,useStrip);
 vec2 blockId=floor(tornUV*mGrid);
 vec2 blockDisplace=(vec2(hash2(blockId+tTick*1.7),hash2(blockId+vec2(9.2,4.1)+tTick))-.5)*vec2(.045,.014)*g;
 vec2 mosaicUV=clamp((blockId+.5)/mGrid+blockDisplace*step(.45,hash2(blockId+3.3)),vec2(0.),vec2(1.));
 vec2 sampleUV=mix(tornUV,mosaicUV,mosaicMask);
 // 4. Directional chromatic motion blur + heavy red-channel shift (chromatic aberration)
 float chromaAmp=(g*.012+g2*.024+kick*g*.022)*(1.+tier*.65);
 vec2 radialChroma=normalize(delta+vec2(.0001))*(g*.003+g2*.011);
 vec2 rOff=vec2(chromaAmp*1.38+macroShift*.45,shakeDir.y*chromaAmp*.22)+radialChroma*.95;
 vec2 gOff=vec2(chromaAmp*.18,0.);
 vec2 bOff=vec2(-chromaAmp*1.12-fineShift*.5,-shakeDir.y*chromaAmp*.18)-radialChroma*.75;
 vec3 baseCol;
 if(g>.06){
  vec2 blurStep=shakeDir*(g2*.018+kick*g*.026);
  vec3 acc=vec3(0.);
  for(int i=-3;i<=3;i++){
   float fi=float(i)/3.;
   float w=1.-abs(fi)*.55;
   vec2 bUV=sampleUV+blurStep*fi;
   float rTap=sampleComposite(bUV+rOff+blurStep*fi*.35).r;
   float gTap=sampleComposite(bUV+gOff).g;
   float bTap=sampleComposite(bUV+bOff-blurStep*fi*.25).b;
   acc+=vec3(rTap,gTap,bTap)*w;
  }
  baseCol=acc/4.8;
 }else{
  baseCol=vec3(sampleComposite(sampleUV+rOff).r,sampleComposite(sampleUV+gOff).g,sampleComposite(sampleUV+bOff).b);
 }
 // 5. Bloom + filmic tonemap
 vec3 glow=vec3(0.);
 for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)
  glow+=texture(scene,clamp(sampleUV+vec2(x,y)*pixel*8.5,vec2(0.),vec2(1.))).rgb/9.;
 c=baseCol+glow*bloom;
 c=1.-exp(-c*1.25);
 // 6. Color-Doppler / spectral chromatic distortion (彩超光谱色散与彩噪信号)
 if(g>.05){
  float luma=dot(c,vec3(.299,.587,.114));
  float alphaHere=texture(scene,sampleUV).a;
  // Local signal gradient & displacement energy drive Doppler spectral blooms on active contours
  vec3 cLeft=sampleComposite(sampleUV-vec2(pixel.x*4.,0.));
  vec3 cRight=sampleComposite(sampleUV+vec2(pixel.x*4.,0.));
  float edgeEnergy=clamp(length(cRight-cLeft)*2.6+abs(c.r-c.b)*1.4,0.,1.);
  float signalMask=smoothstep(.03,.28,luma+alphaHere*.55+edgeEnergy*.45);
  float dopplerPhase=vnoise(vec2(sampleUV.x*10.+clock*3.2,sampleUV.y*16.-clock*2.1))
                    +abs(macroShift)*14.+edgeEnergy*.55+mosaicMask*.35;
  vec3 dopplerCol=dopplerPalette(dopplerPhase);
  // Chromatic Doppler flare hugs contours, torn bands, and active mosaic clusters
  float dopplerAmt=g*(edgeEnergy*.62+mosaicMask*signalMask*.55+macroGate*signalMask*.42)*(0.55+tier*.45+kick*.35);
  c=mix(c,max(c,dopplerCol*(.35+luma*1.15)),clamp(dopplerAmt,0.,.78));
  // Horizontal RGB phosphor signal streaks (thin chromatic scan-bars, never uniform tiles)
  float streakBand=floor(fxUV.y*90.);
  float streakHash=hash1(streakBand*11.3+floor(clock*24.));
  float streakGate=step(.968-g*.09-kick*.04,streakHash)*g;
  float streakEnv=smoothstep(.15,.85,vnoise(vec2(fxUV.x*5.+clock*9.,streakBand*.3)));
  vec3 streakCol=dopplerPalette(streakHash*3.7+fxUV.x*1.2);
  c+=streakCol*streakGate*streakEnv*(.22+signalMask*.55);
  // Subtle dark data-drop inside rare corrupted mosaic blocks (only on high glitch, never carpeting void)
  float dropCell=step(.90-tier*.14,hash2(blockId+vec2(5.1,8.7)+tTick))*mosaicMask*signalMask;
  c=mix(c,c*.12+vec3(.25,.01,.05)*tier,dropCell*.75);
  // Fine per-channel RGB chromatic snow (彩噪) concentrated on active signal & tear bands
  vec2 grainP=floor(fxUV*res*.5)+vec2(floor(clock*48.)*17.,floor(clock*37.)*29.);
  vec3 rgbSnow=vec3(hash2(grainP),hash2(grainP+vec2(19.3,7.1)),hash2(grainP+vec2(41.7,23.9)));
  float snowArea=clamp(signalMask*.65+macroGate*.75+mosaicMask*.60+fineGate*.85,0.,1.);
  float snowSpark=smoothstep(.88-g*.14,1.0,max(rgbSnow.r,max(rgbSnow.g,rgbSnow.b)));
  c+=rgbSnow*snowSpark*snowArea*g*(.28+kick*.28);
  // Subtle CRT scanline + phosphor subpixel modulation
  float scanline=.93+.07*sin(uv.y*res.y*3.14159);
  c*=mix(1.,scanline,g*.85);
  // Heavy crimson accent surge on peak execution hits (preserving cool Doppler blue/cyan contrast)
  c.r=min(1.,c.r*(1.+g*tier*.20+kick*g*.20));
  c.g*=1.-g*tier*.10*macroGate;
 }
 vec4 h=texture(hud,vec2(uv.x,1.-uv.y));
 frag=vec4(mix(c,h.rgb,h.a),1.);
}'''

class Targets:
 def __init__(self,n):
  self.character_count=int(n*.72)
  self.n=n-self.character_count;self.renderer=story.CyberMVRenderer(960,640)
  self.renderer._divine_hand=Image.open(ROOT/'assets/divine_hand_v1.png').convert('RGBA').resize((700,467),Image.Resampling.LANCZOS)
  self.renderer._divine_hand_hidpi=self.renderer._divine_hand.resize((700*SUPERSAMPLE,467*SUPERSAMPLE),Image.Resampling.LANCZOS)
  self.renderer._divine_anchor=(187,424)
  self.renderer._draw_chess_scene=MethodType(_draw_chess_scene,self.renderer)
  self.reference=ReferenceCloud(ROOT,self.character_count)
  self.spatial=SpatialTargets(min(6000,self.n))
  self.sky_count=min(96,self.n)
  rng=np.random.default_rng(20261207)
  px=rng.uniform(12,948,self.sky_count);py=rng.uniform(38,476,self.sky_count)
  self.sky_pos=np.column_stack([px/480-1,1-py/320]).astype('f4')
  self.sky_phase=rng.uniform(0,np.pi*2,self.sky_count).astype('f4')
  palette=np.array([[.24,.82,1.0],[1.0,.20,.72],[.63,.48,1.0]],dtype='f4')
  self.sky_palette=palette[rng.integers(0,len(palette),self.sky_count)]
  self.sky_drift=rng.uniform(.0015,.006,self.sky_count).astype('f4')
  self.features=AudioFeatures(story.locate_mp3([]))
  self.beats=BeatEvents(self.features,story.TIMELINE)
  original_elements=self.renderer._draw_scene_elements
  def scene_elements(d,cue,p,t,layer):
   if cue.scene=='isolation_delete_nn':p=self.beats.count(cue.scene,t)/6
   elif cue.scene in ('execution_barrage','countdown'):p=max(0,self.beats.count(cue.scene,t)-1)/len(self.beats.events[cue.scene])
   original_elements(d,cue,p,t,layer)
   accents(self.renderer,d,cue,p,t,layer)
  self.scene_elements=scene_elements
  self.renderer._draw_scene_elements=lambda d,cue,p,t,layer: self.scene_elements(d,cue,p,t,layer) if layer=="mid" else None
  self.renderer.rig.render_character=lambda **kwargs: Image.new("RGBA",(self.renderer.rig.base_size,self.renderer.rig.base_size))
  # The ambient cloud is independent of lettering and vector overlays.
 def frame(self,t):
  _,idx=self.renderer.render_frame(t,False,'GPU')
  cue=story.TIMELINE[idx]
  out=np.zeros((self.n,5),'f4')
  if self.sky_count:
   phase=self.sky_phase+t*(.28+self.sky_drift*40.)
   shimmer=.13+.40*np.maximum(0,np.sin(phase))**7
   drift=np.sin(t*.47+self.sky_phase)*self.sky_drift
   out[:self.sky_count,0]=self.sky_pos[:,0]+drift
   out[:self.sky_count,1]=self.sky_pos[:,1]+np.cos(t*.31+self.sky_phase)*self.sky_drift*.55
   tint=self.sky_palette.copy()
   if cue.scene in ('glitch_solo','execution_barrage','countdown','execution_chorus','trapped_red'):
    red=np.array([1.0,.035,.075],dtype='f4')
    blend=.38 if cue.scene=='glitch_solo' else .70
    tint=tint*(1-blend)+red*blend
   out[:self.sky_count,2:]=tint*shimmer[:,None]
  spatial=self.spatial.build(t,story.TIMELINE[idx],self.renderer.anim)
  if spatial is not None:out[-len(spatial):]=spatial
  feat=self.features.at(t)
  beat_pulse=self.beats.pulse(cue.scene,t)
  character=self.reference.target(t,story.TIMELINE[idx],self.renderer.anim,
   audio_rms=float(feat[0]),audio_bass=float(feat[1]),beat_pulse=beat_pulse)
  return np.concatenate([out,character]),idx
 def backdrop(self,t):
  idx=next((i for i,c in enumerate(story.TIMELINE) if t<c.end),len(story.TIMELINE)-1)
  cue=story.TIMELINE[idx];im=Image.new('RGBA',(960*SUPERSAMPLE,640*SUPERSAMPLE))
  d=HiDpiDraw(ImageDraw.Draw(im))
  if cue.scene not in ('protection','object_creation_chess','final_execution'):
   prog=min(1.0,max(0.0,(t-cue.start)/max(cue.end-cue.start,1e-3)))
   # Restrained background parallax drift during stylized gliding scenes
   parallax=0.0
   if cue.scene in ('circumference','time_travel','gender_clock','trapped_sim'):
    ease=prog*prog*(3.0-2.0*prog)
    parallax=(ease-0.5)*0.16 if cue.scene in ('time_travel','gender_clock') else (ease-0.5)*0.10
   self.renderer._draw_campus_bg(d,cue.shot.cam_x+parallax,cue.shot.cam_y,intensity=.72)
  self.scene_elements(d,cue,min(1,(t-cue.start)/(cue.end-cue.start)),t,'mid')
  return im
 def hud(self,t,paused,backend):
  idx=next((i for i,c in enumerate(story.TIMELINE) if t<c.end),len(story.TIMELINE)-1)
  cue=story.TIMELINE[idx];im=Image.new('RGBA',(960*SUPERSAMPLE,640*SUPERSAMPLE))
  draw=HiDpiDraw(ImageDraw.Draw(im))
  self.scene_elements(draw,cue,min(1,(t-cue.start)/(cue.end-cue.start)),t,'fg')
  self.renderer._draw_terminal_hud(draw,cue,idx,
   min(1,(t-cue.start)/(cue.end-cue.start)),t,paused,backend)
  return im

def main():
 p=argparse.ArgumentParser();p.add_argument('--particles',type=int,default=50000)
 p.add_argument('--width',type=int,default=1280);p.add_argument('--height',type=int,default=854)
 p.add_argument('--bloom',type=float,default=.55);p.add_argument('--trail',type=float,default=.40)
 p.add_argument('--start',type=float,default=0);p.add_argument('--test-frames',type=int,default=0)
 p.add_argument('--control-test',action='store_true');p.add_argument('--export');p.add_argument('--export-fps',type=int,default=30);p.add_argument('--export-duration',type=float,default=212);p.add_argument('--run-seconds',type=float);p.add_argument('--report');p.add_argument('--audit-dir');p.add_argument('--fixed-time',type=float);p.add_argument('--screenshot');p.add_argument('--silent',action='store_true');args=p.parse_args()
 if args.control_test:args.silent=True
 if args.export:args.silent=True
 if args.audit_dir:
  Path(args.audit_dir).mkdir(parents=True,exist_ok=True);args.silent=True
 if not 1000<=args.particles<=200000:p.error('particles must be 1000..200000')
 pygame.display.init();pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION,3)
 pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION,3)
 pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK,pygame.GL_CONTEXT_PROFILE_CORE)
 pygame.display.set_mode((args.width,args.height),pygame.OPENGL|pygame.DOUBLEBUF,vsync=0)
 ctx=moderngl.create_context(require=330);ctx.enable(moderngl.PROGRAM_POINT_SIZE)
 source=Targets(args.particles);target,idx=source.frame(args.start if args.fixed_time is None else args.fixed_time)
 state=np.zeros((args.particles,7),'f4');state[:,:2]=target[:,:2];state[:,4:]=target[:,2:]
 buffers=[ctx.buffer(state.tobytes()) for _ in range(2)];tb=ctx.buffer(target.tobytes())
 update=ctx.program(vertex_shader=UPDATE,varyings=['next_pos','next_vel','next_color'])
 update['character_start']=source.n
 draw=ctx.program(vertex_shader=VERT,fragment_shader=FRAG)
 draw['character_start']=source.n
 updates=[ctx.vertex_array(update,[(b,'2f 2f 3f','pos','vel','color'),(tb,'2f 3f','target','tint')]) for b in buffers]
 draws=[ctx.vertex_array(draw,[(b,'2f 2f 3f','pos','vel','color')]) for b in buffers]
 textures=[ctx.texture((args.width,args.height),4,dtype='f2') for _ in range(3)]
 for tex in textures:tex.filter=(moderngl.LINEAR,moderngl.LINEAR)
 fb=[ctx.framebuffer([tex]) for tex in textures]
 for f in fb:f.clear()
 backdrop=ctx.texture((960*SUPERSAMPLE,640*SUPERSAMPLE),4)
 hud=ctx.texture((960*SUPERSAMPLE,640*SUPERSAMPLE),4);post=ctx.program(vertex_shader=QUAD,fragment_shader=POST)
 quad=ctx.vertex_array(post,[]);post['scene']=0;post['history']=1;post['hud']=2;post['backdrop']=3
 post['pixel']=(1/args.width,1/args.height);post['bloom']=args.bloom
 features=AudioFeatures(story.locate_mp3([]))
 worker=TargetWorker(args.particles)
 worker.submit(args.start)
 while worker.poll() is None:
  pygame.event.pump();time.sleep(.005)
 audio=AudioClock(None if args.silent else story.locate_mp3([]))
 if audio.audio_error and not args.silent:story.show_warning('Audio / 静音模式',audio.audio_error)
 audio.seek(args.start)
 tick=pygame.time.Clock();running=True;step=0;trail=1;last_target=-1;last_hud=-1;frames=0;started=time.perf_counter()
 last_cue=idx;last_pose=source.reference.pose_at(args.start if args.fixed_time is None else args.fixed_time,story.TIMELINE[idx]);transition_started=-100.0
 movie=MovieWriter(args.export,args.width,args.height,args.export_fps,story.locate_mp3([]),args.start,args.export_duration) if args.export else None
 probe=ControlProbe() if args.control_test else None
 pacer=FramePacer(TARGET_FPS);report=PlaybackReport(args.report,ctx.info['GL_RENDERER']) if args.report else None
 try:
  while running:
   elapsed_frame=1/args.export_fps if movie else pacer.tick();tick.tick(0);dt=min(elapsed_frame,.033);t=audio.get_time() if args.fixed_time is None else args.fixed_time
   if movie:
    t=args.start+frames/args.export_fps
    if frames%2==0:
     target,idx=source.frame(t);tb.write(target.tobytes());last_target=t
   if args.audit_dir:
    audit_index=frames//30
    if audit_index>=len(story.TIMELINE):break
    audit_cue=story.TIMELINE[audit_index];t=(audit_cue.start+audit_cue.end)/2
    if frames%30==0:
     target,idx=source.frame(t);tb.write(target.tobytes())
     state[:,:2]=target[:,:2];state[:,2:4]=0;state[:,4:]=target[:,2:]
     for buffer in buffers:buffer.write(state.tobytes())
     for f in fb:f.clear()
   idx=next((i for i,cue in enumerate(story.TIMELINE) if t<cue.end),len(story.TIMELINE)-1)
   cur_pose=source.reference.pose_at(t,story.TIMELINE[idx])
   if idx!=last_cue or cur_pose!=last_pose:
    last_cue=idx;last_pose=cur_pose;transition_started=time.perf_counter()
   if probe:probe.step(frames,audio)
   for e in pygame.event.get():
    if e.type==pygame.QUIT:running=False
    if e.type==pygame.KEYDOWN:
     if e.key in (pygame.K_ESCAPE,pygame.K_q):running=False
     elif e.key==pygame.K_SPACE:audio.toggle_pause()
     elif e.key in (pygame.K_LEFT,pygame.K_RIGHT,pygame.K_r):
      dest=0 if e.key==pygame.K_r else story.TIMELINE[max(0,min(len(story.TIMELINE)-1,idx+(-1 if e.key==pygame.K_LEFT else 1)))].start
      audio.seek(dest);t=dest;worker.invalidate();last_target=dest;last_hud=-1
      target,idx=source.frame(dest);tb.write(target.tobytes())
      state[:,:2]=target[:,:2];state[:,2:4]=0;state[:,4:]=target[:,2:]
      for buffer in buffers:buffer.write(state.tobytes())
      for f in fb:f.clear()
   result=worker.poll()
   if result is not None:
    last_target,target,_=result;tb.write(target.tobytes())
   if not movie and not args.audit_dir and not audio.paused and abs(t-last_target)>=1/24:worker.submit(t)
   if (not audio.paused and abs(t-last_hud)>=1/30) or (audio.paused and t!=last_hud):
    hud.write(source.hud(t,audio.paused,audio.backend).tobytes());backdrop.write(source.backdrop(t).tobytes());last_hud=t
   fb[0].use();fb[0].clear(.003,.002,.009,0)
   transition_elapsed=time.perf_counter()-transition_started
   morph=1.0-min(1.0,max(0.0,transition_elapsed/.88))
   morph=morph*morph*(3.0-2.0*morph)
   cue=story.TIMELINE[idx]
   anim=source.renderer.anim
   morph_center=((cue.shot.char_x*960-cue.shot.cam_x*90)/480-1,
                 1-(34+cue.shot.char_y*446-cue.shot.cam_y*50)/320)
   if not audio.paused:
    update['burst']=source.beats.pulse(cue.scene,t);update['dt']=dt;update['clock']=t;update['pulse']=float(features.at(t)[1]*features.at(t)[2])
    update['morph']=morph
    updates[step].transform(buffers[1-step],mode=moderngl.POINTS,vertices=args.particles);step=1-step
   ctx.enable(moderngl.BLEND);ctx.blend_func=(moderngl.ONE,moderngl.ONE)
   draw['point_size']=max(3.,args.width/300);draw['morph']=morph;draws[step].render(moderngl.POINTS)
   ctx.disable(moderngl.BLEND)
   other=3-trail;fb[other].use();textures[0].use(0);textures[trail].use(1);hud.use(2);backdrop.use(3)
   post['mode']=0;post['persistence']=args.trail**(dt*60);quad.render(vertices=3);trail=other
   beat_pulse=source.beats.pulse(cue.scene,t)
   audio_flux=float(features.at(t)[2])
   glitch=cue.shot.glitch*.42
   exec_tier=0.0
   if cue.scene=='illegal_args':
    prog=min(1.0,max(0.0,(t-cue.start)/(cue.end-cue.start)))
    glitch=.14+.30*prog+.08*audio_flux; exec_tier=.25*prog
   elif cue.scene=='glitch_solo':
    prog=min(1.0,max(0.0,(t-cue.start)/(cue.end-cue.start)))
    glitch=.30+.42*prog+.12*audio_flux; exec_tier=.25+.35*prog
   elif cue.scene=='execution_barrage':
    count=source.beats.count(cue.scene,t)
    exec_tier=min(1.0,count/12.0)
    glitch=.14+.72*(exec_tier**1.45)+.22*beat_pulse*(.35+.65*exec_tier)
   elif cue.scene=='countdown':
    exec_tier=.90
    glitch=.68+.30*beat_pulse
   elif cue.scene=='execution_chorus':glitch=min(glitch,.11)+.04*audio_flux
   elif cue.scene=='trapped_red':glitch=min(glitch,.09)
   if t>=162.8 and cue.scene not in ('execution_chorus',):glitch=min(glitch,.08)
   ctx.screen.use();textures[trail].use(0);post['mode']=1;post['clock']=t;post['glitch']=min(1.0,glitch);post['beat_pulse']=min(1.0,beat_pulse+audio_flux*.25);post['exec_tier']=exec_tier;post['face_center']=(morph_center[0]*.5+.5,morph_center[1]*.5+.58);quad.render(vertices=3)
   if movie:
    rendered=Image.frombytes('RGB',(args.width,args.height),ctx.screen.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    movie.write(rendered.tobytes())
   frames+=1
   if movie and frames>=round(args.export_duration*args.export_fps):running=False
   if movie and frames%(args.export_fps*10)==0:print(f'Export {t:.1f}s / {args.export_duration}s',flush=True)
   if report:report.frame(story.TIMELINE[idx].scene,elapsed_frame,t,0 if last_target<0 else t-last_target)
   if args.run_seconds and time.perf_counter()-started>=args.run_seconds:running=False
   if args.audit_dir and frames%30==0:
    Image.frombytes('RGB',(args.width,args.height),ctx.screen.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(Path(args.audit_dir)/f'{audit_index+1:02d}_{audit_cue.scene}.png')
   if args.test_frames and frames>=args.test_frames:
    if args.screenshot:save_screenshot(args.screenshot,args.width,args.height,ctx.screen)
    running=False
   pygame.display.flip()
   pygame.display.set_caption(f'world.execute(me); | GPU {args.particles:,} | {tick.get_fps():.1f} FPS')
  print(f'GPU={ctx.info["GL_RENDERER"]}; frames={frames}; average FPS={frames/(time.perf_counter()-started):.1f}')
 finally:
  if report:report.close(t,audio.backend)
  worker.close();audio.close();ctx.release();pygame.quit()
  if movie:movie.close()
  if probe:probe.finish()
if __name__=='__main__':main()
