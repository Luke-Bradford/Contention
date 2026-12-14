"""Compare UE component space and the artist's bind pose, then reconstruct joint motion."""
import numpy as np


def matrix(samples):
    """UE component-space bone transforms using column vectors and centimetres."""
    data=np.asarray(samples,dtype=float)
    if data.ndim!=2 or data.shape[1]!=10 or not np.isfinite(data).all():
        raise ValueError("Invalid bone data")
    xyz,q,scale=data[:,:3],data[:,3:7],data[:,7:]
    length=np.linalg.norm(q,axis=1)
    if (np.abs(length-1.)>.001).any() or (scale<=0).any():
        raise ValueError("Invalid quaternion or scale")
    x,y,z,w=(q/length[:,None]).T
    out=np.zeros((len(data),4,4))
    out[:,:3,0]=np.stack([1.-2.*(y*y+z*z),2.*(x*y+w*z),2.*(x*z-w*y)],1)
    out[:,:3,1]=np.stack([2.*(x*y-w*z),1.-2.*(x*x+z*z),2.*(y*z+w*x)],1)
    out[:,:3,2]=np.stack([2.*(x*z+w*y),2.*(y*z-w*x),1.-2.*(x*x+y*y)],1)
    out[:,:3,:3]*=scale[:,None,:]
    out[:,:3,3]=xyz
    out[:,3,3]=1.
    return out


def alignment(heads,target):
    """Rigid change of basis, allowing the handedness change but no fitted scale."""
    a=np.asarray(heads,dtype=float)
    b=np.asarray(target,dtype=float)
    if a.shape!=b.shape or a.shape[1]!=3 or not np.isfinite(a+b).all():
        raise ValueError("Joint counts or positions")
    centre=a.mean(0)
    other=b.mean(0)
    u,s,v=np.linalg.svd((a-centre).T@(b-other))
    if s[-1]<1.e-6:
        raise ValueError("Ambiguous frame")
    rotation=u@v
    translation=other-centre@rotation
    residual=np.linalg.norm(a@rotation+translation-b,axis=1)
    if residual.max()>.05:
        raise ValueError("Check rig axes and scale, max error cm "+str(residual.max()))
    return rotation,translation,float(residual.max())


def pose(rest,indices,weights,matrices):
    """Four influences per vertex. Work in cm and leave the result in UE coordinates."""
    if (indices.shape!=weights.shape or indices.shape[0]!=rest.shape[0] or
        (indices<0).any() or (indices>=len(matrices)).any() or (weights<0).any()
        or not np.isfinite(weights).all() or np.max(np.abs(weights.sum(1)-1.))>.001):
        raise ValueError("Check the joint weights")
    posed=np.zeros_like(rest,dtype=float)
    for j in range(weights.shape[1]):
        sel=matrices[indices[:,j]]
        positions=np.einsum("nij,nj->ni",sel[:,:3,:3],rest)+sel[:,:3,3]
        posed+=positions*weights[:,j,None]
    return posed/weights.sum(1,keepdims=True)
