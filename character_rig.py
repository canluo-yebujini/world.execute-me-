"""Two-bone arm articulation in normalized reference coordinates.
Only sleeve/hand masks deform; head, neck and shoulder anchors stay fixed.
"""
import numpy as np
from PIL import Image, ImageDraw

# Source image B: hands crossed over chest. Coordinates are x[-.5,.5], y[0,1].
BONES = {
 -1: np.array([[-.245,.595],[-.325,.875],[.055,.635]],dtype='f4'),
  1: np.array([[ .245,.595],[ .315,.875],[-.065,.675]],dtype='f4'),
}
POLYGONS = {
 -1:[(-.25,.59),(-.34,.69),(-.37,.96),(-.20,.98),(.13,.67),(.14,.59),(.04,.57),(-.21,.79)],
  1:[(.25,.59),(.34,.69),(.37,.96),(.21,.99),(-.16,.73),(-.16,.65),(-.06,.62),(.21,.80)]
}

def chain(side,pose):
    src=BONES[side]; lengths=np.linalg.norm(np.diff(src,axis=0),axis=1)
    if pose in ('spread_out','god'):
        directions=[(side*.96,.28),(side*.99,-.12)]
    elif pose=='reach_out':
        directions=[(side*.78,.63),(.92,-.39)] if side==1 else [(-.30,.95),(.8,-.60)]
    elif pose=='embrace_self':
        directions=[(side*.20,.98),(-side*.97,-.24)]
    else:return src.copy()
    dst=[src[0]]
    for direction,length in zip(directions,lengths):
        vector=np.array(direction);dst.append(dst[-1]+vector/np.linalg.norm(vector)*length)
    return np.asarray(dst,dtype='f4')

class ArmRig:
    def __init__(self,uv):
        self.uv=uv;self.masks={}
        x=np.clip(((uv[:,0]+.5)*768).astype(int),0,767)
        y=np.clip((uv[:,1]*768).astype(int),0,767)
        for side,poly in POLYGONS.items():
            im=Image.new('L',(768,768));ImageDraw.Draw(im).polygon([((a+.5)*768,b*768) for a,b in poly],fill=255)
            self.masks[side]=np.asarray(im)[y,x]>0
    def deform(self,pose):
        result=self.uv.copy()
        if pose not in ('spread_out','reach_out','embrace_self','god'):return result
        for side in (-1,1):
            mask=self.masks[side];points=self.uv[mask];src=BONES[side];dst=chain(side,pose)
            transforms=[];distances=[]
            for i in range(2):
                axis=src[i+1]-src[i];target=dst[i+1]-dst[i]
                angle=np.arctan2(target[1],target[0])-np.arctan2(axis[1],axis[0])
                rotation=np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
                transforms.append((points-src[i])@rotation.T+dst[i])
                projection=np.clip(((points-src[i])*axis).sum(1)/(axis@axis),0,1)
                distances.append(np.linalg.norm(points-src[i]-projection[:,None]*axis,axis=1))
            weights=np.exp(-np.stack(distances,1)*55)
            weights/=np.maximum(weights.sum(1,keepdims=True),1e-12)
            result[mask]=sum(transforms[i]*weights[:,i,None] for i in range(2))
        return result
