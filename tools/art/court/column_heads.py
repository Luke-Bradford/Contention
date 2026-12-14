"""Reconstruct six separately fitted helmets, collars and heads."""
import json
from hashlib import sha256
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from patrol_mesh import distance, finish_mesh, ramp, band, mix, read, curve, HERE, ROOT

OUT = ROOT.parent/'Column'
SOURCES = json.loads((HERE/'column_sources.json').read_text())
Y,X = np.mgrid[0:418,0:418].astype('f')


def mattes(im):
    labels,count = nd.label(im.min(axis=-1)<205)
    mask = nd.binary_fill_holes(labels==labels[205,210])
    mask = nd.binary_opening(mask,iterations=3)
    mask[:3]=mask[-4:]=False
    return mask


def span(mask):
    l,r = mask.argmax(1),417-mask[:,::-1].argmax(1)
    good = np.flatnonzero(l<r)
    return tuple(nd.gaussian_filter1d(np.interp(np.arange(418),good,a[good]),2).astype('f') for a in (l,r))


def relief(mask,im,depth):
    interior = nd.binary_erosion(mask,iterations=6)
    index = nd.distance_transform_edt(~interior,return_indices=True,return_distances=False)
    d = depth[tuple(index)]
    intensity = np.log(.12+im.mean(axis=-1)/255).astype('f')
    ridges = nd.gaussian_filter(d,1.75)-nd.gaussian_filter(d,23)
    seams = nd.gaussian_filter(intensity,1.1)-nd.gaussian_filter(intensity,6)
    return np.clip(ridges*195+seams*4,-12,12)*ramp(distance(mask),1,12)


def build(team,row,src,depth):
    adc = team=='adc'
    images = np.split(src[row*418:(row+1)*418],3,axis=1)
    masks = [mattes(im) for im in images]
    reliefs = [relief(m,i,d) for m,i,d in zip(masks,images,depth)]
    centre = ([211,211,211] if adc else [217,226,221])[row]
    rear = ([208,208,207] if adc else [192,189,187])[row]
    brow = ([115,132,133] if adc else [142,153,144])[row]
    x = X-centre
    a = abs(x)
    front,side,back = masks
    l,r = span(front)
    p,q = span(side)
    # Fraying at the edge of the scrim must not change the entire profile.
    if row==1:
        p = nd.median_filter(p,19)
        q = nd.median_filter(q,19)
    width = np.maximum(8,(r-l)/2)[:,None]
    dist = nd.gaussian_filter(distance(front),1.2)
    crown = np.sqrt(np.maximum(0,1-np.clip((x-((r+l)*.5-centre)[:,None])/width,-1,1)**2))
    lens = np.sqrt(1-np.maximum(0,1-np.maximum(dist,0)/(width*.86))**2)
    lens = mix(lens,crown,.76*ramp(Y,brow+20,brow-20))
    middle = ((p+q)*.5)[:,None]
    depth_radius = ((q-p)*.5)[:,None]
    f,b = middle-depth_radius*lens,middle+depth_radius*lens
    # Shape the face beneath a sharply projecting brow. The two contours
    # meet at different heights about the temples and the front lip.
    lip = brow+36*ramp(a,85,148)
    head = ramp(Y,lip+4,lip+15)*ramp(Y,386,335)
    if row==0:
        eye = 180 if adc else 191
        base = curve(Y,(136,69),(eye,78 if adc else 64),(224,79 if adc else 67),
                     (257,74 if adc else 62),(278,66 if adc else 53),
                     (308,74 if adc else 59),(331,69 if adc else 56),(357,106))
        fx = x-(5 if adc else 9)
        def oval(cx,cy,u,v):
            return np.exp(-((fx-cx)/u)**2-((Y-cy)/v)**2)
        face = base+.0038*fx**2+.00000024*fx**4
        face -= 14*oval(0,eye+37,11,42)+21*oval(0,242,18,13)+4*oval(0,278,34,7)
        for s in (-1,1):
            face += 7*oval(42*s,eye,22,11)-8*oval(39*s,eye-14,28,9)-7*oval(43*s,eye+34,28,15)
        f = mix(f,face,head*band(fx,-89,89,15))
    if row==2:
        # Curved, rigid goggle planes project ahead of the cheek and mask.
        f = mix(f,p[:,None]+.0037*x*x+11*np.exp(-(x/19)**2)*ramp(Y,204,247),
                band(Y,158,242,9)*band(x,-109,109,11))
    # Bracket, liner recess and rear fittings. Keep the helmet walls round
    # where a flat projection sees the side rails at a grazing angle.
    if not (row==0 and not adc):
        tab = band(x,-40,40,5)*band(Y,brow-87,brow-16,4)
        f += 14*(1-tab)*band(Y,brow-85,brow-24,14)*band(x,-105,105,12)
    else:
        f += 16*band(Y,15,110,10)*ramp(a,95,135)
    f += 9*band(Y,lip+4,lip+20,6)*band(x,-117,117,12)
    f -= 5*band(Y,lip-9,lip-2,4)
    b += 6*band(x,-31,31,5)*band(Y,108,169,8)*(1 if adc else .45)
    f -= reliefs[0]*(1-.55*head)
    b += read(reliefs[2],rear-x,Y)
    zz = np.arange(-12,432,3,dtype='f')[None,None,:]
    vol = np.minimum(np.minimum(zz-f[::3,::3,None],b[::3,::3,None]-zz),dist[::3,::3,None]*2.)
    nd.gaussian_filter(vol,.76,output=vol)
    mesh = finish_mesh(vol,3,np.array([0,0,-12]))
    u,z,dn = mesh.vertices.T
    y = -dn
    w = u-centre
    near = read(f,u,y)
    far = read(b,u,y)
    t = np.clip((z-near)/np.maximum(1,far-near),0,1)
    # At the ears use the profile, while protecting the front-facing eyes.
    ratio = abs(w)/np.maximum(12,np.interp(y,np.arange(418),width[:,0]))
    side_weight = np.maximum(band(t,.32,.68,.17),ramp(ratio,.71,.96))
    side_weight *= 1-.98*band(y,brow+28,348,13)*ramp(abs(w),111,71)
    side_weight *= ramp(y,4,40)
    side_weight = np.maximum(side_weight,band(t,.36,.64,.12))
    def uv(i,px,py):
        safe = nd.binary_erosion(masks[i],iterations=4)
        v,h = nd.distance_transform_edt(~safe,return_distances=False,return_indices=True)
        eu = read(h.astype('f'),px,py)
        ev = read(v.astype('f'),px,py)
        return np.stack(((eu+418*i+.5)/1254,1-(ev+418*row+.5)/1254),axis=1).astype('f')
    uv0 = uv(0,u,y)
    # Under the rim the profile passes through the cheek before reaching
    # the headset. Keep the ear cups dark in a frontal view.
    ear = band(y,brow+20,288,14)*ramp(abs(w),98,124)
    side_weight *= 1-ear*ramp(z,193,140)
    rear_uv = uv(2,rear-w,y)
    uz = mix(z,np.maximum(z,198),ear)
    if (adc and row==2) or (not adc and row==1):
        # A narrow front section of the earpiece was repeated over its
        # flank. Give the uninterrupted profile to its entire outside wall.
        cheek = band(y,brow-12,317,14)
        side_weight = mix(side_weight,ramp(z,103,149)*ramp(z,345,294),cheek)
        uz = mix(z,curve(z,(80,77),(133,152),(200,202),(310,300)),cheek)
    side_uv = uv(1,uz,y)
    xp = w+np.sign(w)*read(reliefs[1],z,y)*side_weight*.73
    geo = np.stack((xp*.000775,(z-214)*.000765-.021,
                    (1.835 if adc else 1.826)-(y-5)*.000776),axis=1)
    mesh.vertices = geo
    if not mesh.is_volume or np.ptp(xp)>415:
        raise ValueError('Check head surface')
    tag = f'{team}{row}'
    np.savez(OUT/(tag+'-patrol.npz'),verts=geo.astype('f'),faces=np.int32(mesh.faces),
             front=uv0,side=side_uv,back=rear_uv,weave=uv0,arms=np.zeros(len(u),'f'),
             weights=np.stack((ramp(t,.41,.59),side_weight,np.zeros_like(t),np.ones_like(t)),axis=1).astype('f'))
    print(tag,len(mesh.faces),np.round(np.ptp(geo,axis=0),3),flush=True)


if __name__=='__main__':
    for team in ('adc','edp'):
        source = OUT/(team+'-shell.png')
        assert sha256(source.read_bytes()).hexdigest()==SOURCES[source.stem]['sha256']
        src = np.asarray(Image.open(source).convert('RGB'))
        for i,depth in enumerate(np.load(OUT/(team+'-depth.npy'))):
            build(team,i,src,depth)
