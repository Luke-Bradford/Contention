"""Redistribute cloth weights along connected sleeve edges, independent of render LOD."""
import numpy as np


def smooth(x):
    t=np.clip(x,0.,1.)
    return t*t*(3.-2.*t)


def tailored(points,edges,skin,names,shoulder_z):
    """Metres in the character rest frame. Keep the four largest influences."""
    if skin.shape!=(len(points),len(names)) or not np.isfinite(skin).all() or (skin<0).any():
        raise ValueError("Invalid influence table")
    x=np.abs(points[:,0])
    z=points[:,2]-shoulder_z
    active=smooth((x-.092)/.074)*smooth((z+.286)/.137)
    # Diffuse over the jacket topology. Nearby body panels, gloves and the
    # two sides of a bent elbow mustn't exchange weights through open air.
    a,b=edges.T
    near=np.r_[a,b]
    far=np.r_[b,a]
    distance=np.maximum(.005,np.linalg.norm(points[near]-points[far],axis=1))
    inv=1/distance
    total=np.bincount(near,weights=inv,minlength=len(x))
    span=np.bincount(near,weights=distance,minlength=len(x))/np.maximum(total,1.)
    # Solve in physical units. A coarse LOD needs fewer smoothing steps.
    target=.066**2
    alpha=np.minimum(.82,target/(15*np.maximum(span,1.e-6)))
    limit=np.minimum(.9,np.maximum(0,target/np.maximum(span,1.e-6)))
    out=skin.copy()
    budget=np.full(len(x),target)
    for _ in range(24):
        rate=np.minimum(np.minimum(np.maximum(alpha,.25),limit),budget/np.maximum(span,1.e-6))
        accum=np.zeros_like(out)
        np.add.at(accum,near,out[far]*inv[:,None])
        out+=(accum/np.maximum(total,1.e-7)[:,None]-out)*rate[:,None]
        budget=np.maximum(0,budget-rate*span)
    out=skin+(out-skin)*active[:,None]
    # The elbow bends about the lower arm origin. Spread the abrupt jump
    # between the inner sleeve and the lower arm over a short panel.
    for sign,suffix in ((1,"l"),(-1,"r")):
        upper,lower=[names.index(prefix+"_"+suffix) for prefix in ("upperarm","lowerarm")]
        at_elbow=(points[:,0]*sign>.24)&(x<.444)&(z<-.045)
        aa,bb=near[at_elbow[near]],far[at_elbow[near]]
        w=out[:,lower].copy()
        for _ in range(3):
            accum=np.bincount(aa,weights=w[bb],minlength=len(x))
            count=np.bincount(aa,minlength=len(x))
            f=.56*smooth((x-.24)/.07)*smooth((.444-x)/.049)*at_elbow
            w+=f*(accum/np.maximum(1,count)-w)
        combined=out[:,upper]+out[:,lower]
        out[:,lower]=np.minimum(combined,w)
        out[:,upper]=combined-out[:,lower]
    # Coarse edges can span an entire elbow. The reference weights there
    # already distribute the bend over a single ring. Keep this ring intact.
    coarse=len(points)<800
    keep=coarse*smooth((x-.189)/.067)
    out=out+(skin-out)*keep[:,None]
    ranks=np.argsort(-out,axis=1,kind="stable")[:,4:]
    np.put_along_axis(out,ranks,0.,axis=1)
    out[out<.004]=0
    result=out/out.sum(1,keepdims=True)
    return np.where(((active>0)|((x>.24)&(x<.444)))[:,None],result,skin)
