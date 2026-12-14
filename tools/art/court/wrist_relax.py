"""Reduce excessive local extension of a moving glove without changing its outline at rest."""
import numpy as np


def simplex(weights,mask):
    """Project each row onto the original support, preserving up to four influences."""
    raw=np.where(mask,weights,-1.e6)
    values=np.sort(raw,axis=1)[:,::-1]
    offsets=(np.cumsum(values,axis=1)-1.)/np.arange(1,values.shape[1]+1)
    return np.maximum(raw-offsets.max(axis=1,keepdims=True),0.)


def optimise(rest,weights,edges,allowed,poses,steps=96):
    """Lengths and point travel in mm. Use a sparse neighbourhood of wrist edges."""
    moving=allowed&(np.sum(weights>1.e-6,axis=1)>1)
    pairs=edges[moving[edges].any(axis=1)]
    used,idx=np.unique(pairs,return_inverse=True)
    a,b=idx.reshape(-1,2).T
    ids=np.argsort(-weights[used],axis=1)[:,:4]
    w0=np.take_along_axis(weights[used],ids,axis=1)
    w0/=w0.sum(axis=1,keepdims=True)
    p=rest[used]
    lengths=np.linalg.norm(p[a]-p[b],axis=1)
    xyz=np.einsum('tkij,nj->tnki',poses[:,:,:3,:3],p)+poses[:,None,:,:3,3]
    slots=xyz[:,np.arange(len(used))[:,None],ids]
    original=np.einsum('tnki,nk->tni',slots,w0)
    tangents=slots-original[:,:,None,:]
    free=allowed[used,None]
    def cost(w):
        shift=np.einsum('tnki,nk->tni',tangents,w-w0)
        pos=original+shift
        links=pos[:,a]-pos[:,b]
        size=np.maximum(.001,np.linalg.norm(links,axis=2))
        over=size-lengths
        # Penalise extension and severe compression. Resist relocating any point.
        stress=over*(1.+(over/5.)**2)
        force=links*(stress/size)[:,:,None]
        grad=.84*shift+shift*(np.sum(shift**2,axis=2,keepdims=True)/8.)
        np.add.at(grad.transpose(1,0,2),a,force.transpose(1,0,2))
        np.add.at(grad.transpose(1,0,2),b,-force.transpose(1,0,2))
        return np.einsum('tni,tnki->nk',grad,tangents)/len(poses)+36.*(w-w0)
    w=w0.copy()
    first=np.zeros_like(w)
    second=np.zeros_like(w)
    for i in range(steps):
        g=cost(w)*free*(w0>1.e-6)
        first=.85*first+.15*g
        second=.96*second+.04*g*g
        step=.011*(1.-.96*i/steps)
        w=simplex(w-step*first/(np.sqrt(second)+1.e-6),w0>1.e-6)
    out=weights.copy()
    out[used[:,None],ids]=np.where(free,w,w0)
    return out
