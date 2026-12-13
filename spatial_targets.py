"""Analytic scene point clouds, evaluated in 3D before camera projection."""
import numpy as np

class SpatialTargets:
    def __init__(self,count):
        self.n=count;self.u=(np.arange(count)+.5)/count
        rng=np.random.default_rng(11)
        self.noise=rng.uniform(-1,1,(count,3)).astype('f4')
        candidates=rng.uniform([-1.5,-1.2],[1.5,1.5],(400000,2))
        x,y=candidates.T;field=(x*x+y*y-1)**3-x*x*y**3
        shell=candidates[np.abs(field)<.014]
        self.heart=shell[rng.choice(len(shell),count)].astype('f4')
    def build(self,t,cue,anim):
        sc=cue.scene;u=self.u;out=np.zeros((self.n,5),'f4')
        if sc=='god_girl':
            # Two feathered wings, elliptical halo and a held sceptre.
            group=np.arange(self.n)%10
            side=np.where(np.arange(self.n)%2==0,-1,1)
            f=(u*17)%1
            x=side*(.10+.49*u)
            y=.56-.23*np.sin(u*np.pi)-f*.11
            halo=group<2;theta=u*2*np.pi*5
            x[halo]=.16*np.cos(theta[halo]);y[halo]=-.06+.035*np.sin(theta[halo])
            staff=group==2;x[staff]=.46;y[staff]=.22+u[staff]*.70
            jewel=group==3;x[jewel]=.46+.035*np.sin(theta[jewel]);y[jewel]=.22+.055*np.cos(theta[jewel])
            scale=340*anim.char_scale.v*(.85+.15*anim.cam_zoom.v)
            cx=anim.char_x.v*960-anim.cam_x.v*90;cy=34+anim.char_y.v*446-anim.cam_y.v*50
            out[:,0]=(cx+x*scale)/480-1;out[:,1]=1-(cy+(y-.56)*scale)/320
            out[:,2:]=np.where((side<0)[:,None],[1,.35,.85],[.4,.9,1])
            out[halo|staff|jewel,2:]=[1,.9,.65]
        elif sc in ('dimension','dimension_latent'):
            # Keep the latent-space demonstration legible: a sparse set of
            # larger points carries the geometry; unused GPU slots stay dark.
            active=min(64,self.n); xyz=self.noise[:active].copy();angle=t*.22
            x=xyz[:,0]*np.cos(angle)+xyz[:,2]*np.sin(angle)
            z=-xyz[:,0]*np.sin(angle)+xyz[:,2]*np.cos(angle)
            perspective=1/(1.7+z*.35)
            out[:active,0]=.35+x*.55*perspective;out[:active,1]=.12+xyz[:,1]*.56*perspective
            out[:active,2:]=np.column_stack([.4+.3*z,.5+.2*xyz[:,1],np.ones(active)])
        elif sc.startswith('love_nn_') or sc=='outro_shutdown':
            x,y=self.heart.T;z=self.noise[:,2]*.25
            theta=np.sin(t*.5)*.15
            pulse=1+.035*np.sin(t*7)
            formation=1.0
            if sc=='love_nn_build':
                formation=.12+.88*np.clip((t-cue.start)/(cue.end-cue.start),0,1)
            out[:,0]=.16+(x*np.cos(theta)+z*np.sin(theta))*.33*pulse*formation
            out[:,1]=y*.46*pulse*formation+.13
            out[:,2:]=[1,.04,.25]
            if sc=='love_nn_build':out[:,2:]*=np.clip((t-cue.start)/(cue.end-cue.start)*1.4,0,1)
            if sc=='outro_shutdown':out[:,2:]*=np.clip(1-(t-cue.start)/(cue.end-cue.start),0,1)
        else:return None
        return out
