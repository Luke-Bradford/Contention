"""Fuse the three original Patrol views in sheet coordinates (x lateral, y down, z aft).

Use signed distances to separate the arms from the jacket in profile. Measure the
boot, leg and helmet profile directly. Interpolate hidden contours only between
measured landmarks. Fuse the front and back depth detail in the same volume.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from skimage.measure import marching_cubes
import trimesh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]/'Saved/Court/Field/Patrol'
SOURCES = json.loads((HERE/'patrol_sources.json').read_text())
Y, X = np.mgrid[0:1024, -216:217].astype('f')
A = abs(X)


def curve(y, *pairs):
    return np.interp(y, *np.array(pairs).T).astype('f')


def ramp(x, low, high):
    t = np.clip((x-low)/(high-low), 0, 1)
    return t*t*(3-2*t)


def band(x, left, right, soft):
    return ramp(x, left-soft, left+soft)*ramp(x, right+soft, right-soft)


def mix(a,b,w):
    return a+(b-a)*w


def distance(mask):
    return (nd.distance_transform_edt(mask)-nd.distance_transform_edt(~mask)).astype('f')


def read(field, u, v):
    return nd.map_coordinates(field, (v,u), order=1, mode='nearest')


def extent(mask):
    left = mask.argmax(axis=1)
    right = mask.shape[1]-1-mask[:,::-1].argmax(axis=1)
    valid = np.nonzero(right>left)[0]
    return tuple(nd.gaussian_filter1d(np.interp(np.arange(1024), valid, a[valid]), 1.1)
                 for a in (left, right))


def finish_mesh(field, step, origins):
    # Split away detached specks before extracting the triangles.
    labels, n = nd.label(field>0)
    if n > 1:
        largest = 1 + np.argmax(np.bincount(labels.ravel())[1:])
        field[(labels!=0)&(labels!=largest)] = -1
    del labels
    verts, faces, _, _ = marching_cubes(field, 0, spacing=(step,)*3, allow_degenerate=False)
    verts += origins
    mesh = trimesh.Trimesh(verts[:,[1,2,0]]*[1,1,-1], faces, process=False)
    if mesh.volume < 0:
        mesh.invert()
    if not mesh.is_watertight:
        raise ValueError('Open contour')
    return mesh


def relief(depth, gray, mask):
    # Discard edge depth where the estimator sees the background, then
    # isolate wrinkles and local change in surface depth from global tilt.
    inner = nd.binary_erosion(mask, iterations=6)
    ix = tuple(nd.distance_transform_edt(~inner, return_distances=False, return_indices=True))
    d = depth[ix].astype('f')
    near = nd.gaussian_filter(d, 1.25)
    mid = nd.gaussian_filter(d, 11)
    c = np.log(.08+gray)
    seam = nd.gaussian_filter(c, 1.)-nd.gaussian_filter(c, 4.)
    return (np.clip(175*(near-mid), -8, 8)+np.clip(seam*3.8, -2.5, 2.5))*ramp(distance(mask), 1, 10)


def viewpoints(team):
    edp = team=='edp'
    fc, bc = (290,1247) if edp else (316,1197)
    path = ROOT/(team+'.png')
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCES[team]['sha256']:
        raise ValueError('Wrong sheet for '+team)
    sheet = np.asarray(Image.open(path).convert('RGB'))
    inside = sheet.min(axis=2)<194
    mask = nd.binary_fill_holes(nd.binary_closing(inside, iterations=1))
    # Preserve air in the gap between glove and thumb, and arm and belt.
    mask = mask & (nd.binary_closing(inside,iterations=3)|nd.binary_opening(inside, iterations=1))
    mask = nd.binary_closing(mask, iterations=1)
    mask = nd.binary_opening(mask, iterations=2)
    # Remove a thin unsupported radio aerial and shadow flecks.
    labels,_ = nd.label(mask)
    mask = np.isin(labels, labels[260,[fc,760,bc]])
    if edp:
        mask[140:179,355:374]=False
        mask[135:174,1160:1181]=False
    foreground = mask[:,fc-216:fc+217]
    depths = np.load(ROOT/f'{team}-depth.npy')
    gray = sheet.mean(axis=2).astype('f')/255
    offsets = (40,508,984)
    high = [relief(d,gray[:,i:i+504],mask[:,i:i+504]) for i,d in zip(offsets, depths)]
    safe = nd.binary_erosion(mask, iterations=3)
    # Ignore narrow gaps under webbing. Sample the inside of the waist.
    if edp:
        safe[375:421,374:404]=False
        safe[369:431,167:210]=False
        safe[352:471,1126:1164]=False
        safe[355:463,1329:1367]=False
    near = nd.distance_transform_edt(~safe, return_distances=False, return_indices=True)
    def uv(i,u,v):
        # Inset the sampling footprint so that subpixel triangles at a
        # silhouette never pick up white background in the texture filter.
        px, py = read(near[1].astype('f'),u,v), read(near[0].astype('f'),u,v)
        if edp and i in (0,2):
            centre = fc if i==0 else bc
            half = np.sign(u-centre)
            offset = abs(u-centre)
            w = band(v,373,429,9)*band(offset,75,111 if i==0 else 109,5)
            px = mix(px,centre+half*np.minimum(offset,79),w)
            py = mix(py,v,w)
        return np.stack(((px+.5)/1536, 1-(py+.5)/1024),axis=-1), read(high[i],px-offsets[i],py)
    front, detail = uv(0,X+fc,Y)
    if edp:
        by = curve(Y,(10,10),(100,106),(165,162),(239,235),(321,321),(425,438),
                   (510,511),(591,595),(717,718),(850,859),(900,908),(1012,1012))
        shift = curve(Y,(0,1),(180,2),(400,3),(522,6),(630,6),(810,3),(970,1))
    else:
        by = curve(Y,(7,7),(122,118),(170,171),(273,261),(425,428),(503,517),
                   (567,580),(688,679),(788,789),(889,907),(1008,1009))
        shift = curve(Y,(0,0),(240,1),(403,1),(488,4),(640,6),(823,8),(977,12))
    bx = bc-X-shift
    # The rear reference has a slightly different stance. Register each boot.
    bx += ramp(Y,840,983)*(np.sign(X)*(6 if edp else 9))
    bx += ramp(A,119,145)*band(Y,360,600,20)*(6 if edp else 7)
    back, rev = uv(2,bx,by)
    side = mask[:,580:948].copy()
    # The near foot of EDP occludes the other one. Ignore the far toe.
    if edp:
        for y in range(833,1024):
            side[y,:int(np.interp(y,[833,850,905,946,960,978,989],[710,741,740,724,705,665,656]))-580]=False
    l,r = extent(side)
    return foreground, front, back, detail, rev, (l+580).astype('f'), (r+580).astype('f'), uv


def profile(edp, left, right):
    # Actual measured sagittal limits except where the glove, pack and
    # equipment occlude the side seam of the garment.
    if edp:
        jacket = [(112,681,797),(133,703,789),(153,706,798),(177,692,809),(200,689,821),
                  (234,683,830),(270,670,826),(311,668,819),(354,666,812),(391,672,800),
                  (408,672,799),(419,664,802),(451,667,808),(493,670,820),(536,668,814),
                  (597,675,810)]
        sleeve = [(183,766,787),(198,741,801),(227,727,820),(266,724,813),(301,729,809),
                  (346,731,802),(391,730,796),(430,723,792),(480,717,780),(510,719,763),
                  (534,700,757),(566,694,748),(601,701,738)]
    else:
        jacket = [(125,690,780),(145,713,780),(166,723,794),(186,721,817),(205,710,825),
                  (237,697,829),(268,690,824),(292,690,818),(347,693,812),(375,693,811),
                  (399,677,811),(425,678,814),(463,687,824),(501,689,825),(550,689,807),
                  (593,689,805)]
        sleeve = [(178,756,792),(197,738,813),(223,729,819),(267,732,817),(315,736,812),
                  (353,734,807),(394,730,800),(432,727,783),(480,715,767),
                  (503,695,761),(534,691,748),(572,703,732)]
    def limits(rows):
        y,a,b = np.array(rows).T
        return [np.interp(np.arange(1024),y,m).astype('f') for m in (a,b)]
    lo,hi = limits(jacket)
    arm = limits(sleeve)
    t = band(np.arange(1024), 144 if edp else 140, 580, 8).astype('f')
    return (mix(left,lo,t),mix(right,hi,t)), arm
def weave(edp):
    """Register the detail pass at eye, collar, webbing and flap landmarks."""
    path = ROOT/'weave.png'
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCES['weave']['sha256']:
        raise ValueError('Wrong uniform detail plate')
    safe = np.asarray(Image.open(path).convert('RGB')).min(axis=2)<200
    if edp:
        u = curve(X,(-160,795),(-92,935),(-49,1021),(-14,1095),(16,1168),(52,1241),(160,1463))
        pocket = curve(X,(-160,794),(-86,961),(-22,1090),(35,1219),(95,1340),(160,1475))
        u = mix(u,pocket,band(Y,306,411,22))
        u = mix(u,1126+X*2.14,band(Y,0,141,9))
        v = curve(Y,(9,13),(57,117),(84,175),(104,217),(120,253),(148,308),
                  (173,362),(215,453),(241,500),(274,572),(307,644),(360,756),
                  (401,849),(425,887),(455,959),(490,1030))
    else:
        u = 411+X*2.17
        u = mix(u,curve(X,(-163,58),(-65,271),(-16,375),(30,477),(75,580),(163,759)),band(Y,290,376,23))
        v = curve(Y,(7,13),(58,119),(76,165),(99,215),(114,245),(144,306),
                  (190,407),(218,460),(247,535),(290,624),(346,742),(374,804),
                  (410,886),(434,939),(478,1024))
    u = np.clip(u,1,1534)
    v = np.clip(v,1,1022)
    edge = read(nd.distance_transform_edt(safe).astype('f'),u,v)
    w = ramp(edge,4,17)*ramp(Y,460,431)*ramp(A,147,122)
    return np.stack(((u+.5)/1536,1-(v+.5)/1024),axis=-1),w


def shapes(team):
    edp = team=='edp'
    mask, front, back, df, db, left, right, uv = viewpoints(team)
    torso, sleeve = profile(edp, left, right)
    outer = curve(Y,(171,70),(200,111),(221,108),(266,101),(300,96),(350,94),
                  (385,95),(417,112),(470,117),(578,124)) + (5 if edp else 0)
    inner = curve(Y,(171,92),(200,82),(237,75),(286,79),(323,92),(381,115),
                  (442,121),(495,133),(572,125))
    jacket = mask & ((A<=outer)|(Y<193)|(Y> (608 if edp else 579)))
    arm = mask & (A>=inner)&(Y>=(185 if edp else 181)) & (Y<(608 if edp else 578))
    # Do not include the trouser pocket in the glove.
    arm &= (A>123)|(Y<475)
    arm &= ~((A<114)&(Y>374))
    def lens(sil, limits, width):
        near,far = limits
        d = nd.gaussian_filter(distance(sil),1.)
        r = np.minimum(width, (far-near)[:,None]*.53).clip(2)
        t = np.sqrt(1.-(1.-np.clip((d+.5)/r,0,1))**2)
        centre = ((near+far)*.5)[:,None]
        thick = ((far-near)*.5)[:,None]*t
        return d,centre-thick+np.minimum(d,0)*-4,centre+thick+np.minimum(d,0)*4
    radius = curve(Y,(28,57),(90,54),(128,39),(170,43),(260,66),(375,67),
                   (455,79),(525,64),(585,56),(670,44),(854,42),(936,29),(959,23),(983,15),(997,8))
    dj, f,b = lens(jacket,torso,radius)
    da, af,ab = lens(arm,sleeve,curve(Y,(306,35),(422,31),(489,22),(560,18)))
    # Back of the hand stays nearer the wrist than the curled fingers.
    af -= ramp(Y,490,548)*np.clip(A-164,-10,14)*.43
    ab -= ramp(Y,490,548)*np.clip(A-164,-10,14)*.43
    # Jaw breaks away from the neck. Register brow, nose bridge, cheeks,
    # mouth and chin against profile, rather than projecting a flat portrait.
    x = X-(3 if edp else 1)
    eye = 83 if edp else 75
    h = Y-eye
    def oval(dx,dy,sx,sy):
        return np.exp(-((x-dx)/sx)**2-((h-dy)/sy)**2)
    face = band(h,-15,65,4)*band(x,-36,36,6)
    plane = curve(h,(-15,682 if edp else 687),(0,684 if edp else 690),
                  (13,684 if edp else 688),(23,684 if edp else 689),(36,680 if edp else 685),
                  (44,684 if edp else 689),(53,681 if edp else 684),(59,685),(65,711))
    forehead = plane+.012*x*x+.000014*x**4
    forehead -= 6*oval(0,12,4.7,16) + 8*oval(0,21,7,5) + 2*oval(0,38,15,3)
    for s in (-1,1):
        forehead += 3*oval(15*s,0,8,4)-3*oval(17*s,12,9,6)-3*oval(14*s,-6,13,3)
    f = mix(f,forehead,face)
    df *= 1-.76*face
    # Raise the three pouch volumes straight out of the vest. Use different
    # bounds for each flap and taper only the margins at top and bottom.
    pouches = ([(-88,-24,310,399),(-19,33,306,402),(38,94,311,401)] if edp else
               [(-65,-19,291,372),(-14,29,294,374),(33,75,291,370)])
    for l,r,t,base in pouches:
        weight = band(X,l,r,4.5)*band(Y,t,base,5)
        limit = left[:,None]+(21 if edp else 8)+.0020*(X-7)**2
        limit += 6*ramp(Y,t+41,t+56)+.004*(X-(l+r)/2)**2
        f = mix(f,np.minimum(f,limit),weight)
    # Compact radio, load-bearing straps and belt pouch. The broad surface
    # layers share a continuous boundary with the material underneath.
    f -= band(X,54 if edp else 39,77 if edp else 59,4)*band(Y,193 if edp else 236,238 if edp else 267,4)*14
    f -= band(A,43,66,3)*band(Y,185,286,8)*3
    f -= band(X,58 if edp else 65,113,6)*band(Y,425 if edp else 411,495 if edp else 487,5)*23
    pack = band(Y,221 if edp else 201,424 if edp else 404,10)
    rw = 70 if edp else 46
    rear_limit = right[:,None]-.003*X*X-(23 if edp else 3)
    b = mix(b,np.maximum(b,rear_limit),pack*band(A,-10,rw,8))
    if edp:
        b = mix(b,np.maximum(b,rear_limit-16),band(Y,303,407,6)*band(A,68,99,6))
    # A hint of separation at the seat and crotch above the trouser gap.
    b -= 17*band(Y,507,563,28)*np.exp(-((X+3)/11)**2)
    f += 13*band(Y,537,565,19)*np.exp(-((X+4)/12)**2)
    # In the rear view the pack hides the jacket. Keep its depth information
    # off the upper arms. Fade the noise in both sole treads.
    df *= ramp(Y,1000,984)
    db *= ramp(Y,1000,984)
    f -= df
    b += db
    af -= df*.77
    ab += db*.77
    return (dj,f,b),(da,af,ab),front,back,uv


def build(team,step=2):
    core, arms, front, back, uv = shapes(team)
    # Implicit union with a soft transition at the shoulders only.
    zz = np.arange(595,945,step,dtype='f')[None,None,:]
    volume = np.empty((len(Y[::step]),len(X[0,::step]),zz.size),dtype='f')
    for j in range(0,len(volume),24):
        def layer(limits):
            d,f,b = [a[j*step:(j+24)*step:step,::step,None] for a in limits]
            return np.minimum(np.minimum(zz-f,b-zz),d*2.5)
        body, arm = layer(core),layer(arms)
        k = 1+10*ramp(Y[j*step:(j+24)*step:step,::step,None],301,218)
        volume[j:j+24] = np.maximum(body,arm)+.25*np.square(np.maximum(k-abs(body-arm),0))/k
    nd.gaussian_filter(volume, 1.28/step, output=volume)
    mesh = finish_mesh(volume,step,np.array([0,-216,595]))
    del volume
    x,z,down = mesh.vertices.T
    v = -down
    a = abs(x)
    screen = (x+216,v)
    def project(arr):
        return np.stack([read(channel,*screen) for channel in arr.transpose(2,0,1)],axis=1)
    # Determine which view owns a point from the same implicit boundaries
    # used for reconstruction. The weights are independent of the camera.
    def surface(part):
        d,f,b = (read(grid,*screen) for grid in part)
        return np.minimum(np.minimum(z-f,b-z),d*2.5), np.clip((z-f)/np.maximum(1,b-f),0,1), d
    core_score,tc,dc = surface(core)
    arm_score,ta,da = surface(arms)
    is_arm = ramp(arm_score-core_score,-5,5)
    t = mix(tc,ta,is_arm)
    edp = team=='edp'
    # Side projection owns the ear cups, far edges of cloth and boot sides.
    # Keep the side-view sleeve out of the areas hidden behind the arm.
    # Use the same registration as the adjusted equipment volumes.
    side_z = z + (23 if edp else 3)*ramp(z,825,891)*band(v,222,420,12)
    side_z -= (21 if edp else 8)*ramp(z,692,640)*band(v,310 if edp else 294,399 if edp else 375,8)
    side_uv,side_depth = uv(1,side_z,v)
    side = band(t,.28,.72,.15)
    border = mix(dc,da,is_arm)
    side = np.maximum(side,ramp(border,10,1))
    side *= 1-band(v,194,573 if edp else 546,20)*(1-is_arm)*band(z,724,816,9)
    side *= 1-is_arm*ramp(a,curve(v,(231,112),(310,124),(399,153),(485,169)),curve(v,(231,85),(310,101),(399,133),(485,147)))
    side *= 1-band(v,68,139,6)*ramp(a,42,27)
    side = np.maximum(side,band(v,938,1009,14)*band(t,.17,.84,.15))
    # Suppress bleed from the corresponding silhouette into the top of kit.
    side *= 1-band(v,177,417,14)*band(a,-20,65,8)*band(t,-1,.085,.05)
    # The pack corners and pouch gussets run almost parallel to the front
    # projection. Give the profile ownership of those outward-facing walls.
    gusset = ramp(a,79 if edp else 57,89 if edp else 67)*ramp(z,709,669)
    flap = band(v,316 if edp else 298,394 if edp else 368,7)
    packwall = ramp(a,57 if edp else 30,68 if edp else 43)*ramp(z,811,834)
    packwall *= band(v,230 if edp else 211,414 if edp else 395,9)
    side = np.maximum(side,np.maximum(gusset*flap,packwall)*(1-is_arm))
    # Use profile relief on the outward side of the sleeves and legs.
    outward = ramp(a,curve(v,(16,22),(144,16),(210,96),(444,155),(561,147),(605,60),(903,80)),
                      curve(v,(16,45),(144,30),(210,118),(444,175),(561,175),(605,85),(903,100)))
    x = x+np.sign(x)*side*side_depth*.72*outward
    geo = np.stack((x,z-762,down),axis=1)
    geo[:,2] -= np.min(geo[:,2])
    geo[:,2] = mix(np.zeros(len(geo)),geo[:,2],ramp(geo[:,2],5,16))
    geo *= (1.848 if edp else 1.873)/np.max(geo[:,2])
    mesh.vertices = geo
    if mesh.bounds[0,2]<0 or not mesh.is_volume:
        raise ValueError('Invalid surface')
    detail_uv,fit = weave(edp)
    np.savez(ROOT/f'{team}-patrol.npz',verts=geo.astype('f'),faces=np.int32(mesh.faces),
             weave=project(detail_uv),front=project(front),back=project(back),side=side_uv,
             arms=is_arm.astype('f'),
             weights=np.stack((ramp(t,.4,.6),side,read(fit,*screen),np.ones_like(t)),axis=1).astype('f'))
    print(team, len(mesh.faces), 'triangles, bounds', mesh.bounds, 'volume', mesh.volume,flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('teams',nargs='*',default=['adc','edp'])
    p.add_argument('--step',type=int,default=2,choices=[1,2,3,4])
    args = p.parse_args()
    for team in args.teams:
        build(team,args.step)
