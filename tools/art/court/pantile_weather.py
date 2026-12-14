"""Procedural masks in slope coordinates. One continuous map per roof, independent of camera."""
import numpy as np
from PIL import Image
from pantile_kit import RUN,HALF,WIDTH,GAUGE,repair_centre
from pantile_project import BUILD

SIZE=2048
W,H=27.,10.
LEFT=-W/2
TOP=(RUN-H)/2


def uv(side,x,s,sheltered=False):
    if sheltered:
        # Sheltered felt and laths use a dry strip above the north chart.
        return (x-LEFT)/W,.014+.002*s
    return (x-LEFT)/W,((s-TOP)/H+int(side>0))*.5


def sat(a):
    return np.clip(a,0.,1.)


def layer(x,s,dx,dy,n):
    gx=(x-LEFT)/dx
    gy=(s-TOP)/dy
    i,j=gx.astype(np.int32),gy.astype(np.int32)
    p,q=gx-i.astype(np.float32),gy-j.astype(np.float32)
    p*=p*(3-2*p)
    q*=q*(3-2*q)
    r=np.random.default_rng(n).uniform(-1,1,(int(H/dy)+2,int(W/dx)+2)).astype(np.float32)
    return (r[j,i]*(1-p)+r[j,i+1]*p)*(1-q)+(r[j+1,i]*(1-p)+r[j+1,i+1]*p)*q


def growth(side,x,s,address=0):
    def noise(a,b,n):
        return layer(x,s,a,b,n+320*(side+1)+address*2053)
    clouds=noise(3.44,2.14,154)
    patch=noise(.87,.945,78)
    channel=noise(.21,3.88,16)
    drip=noise(.088,.87,108)
    pocket=noise(.162,.186,17)
    fleck=noise(.061,.072,2)
    pits=noise(.023,.022,31)
    grit=noise(.014,.012,91)
    row=np.mod(s/GAUGE,1.)
    xcourse=np.mod((x+HALF)/WIDTH,1.)
    lip=sat((.216-row)*4.8)
    rain=sat((.22-abs(xcourse-.31))*4.8)
    # The verge and course below a raised lip retain more water. The leeward roof stays drier.
    damp=sat(.26+.19*channel+.169*drip+.162*patch+.132*clouds+.21*lip+.14*rain+
             .095*pocket+.217*sat((s-RUN+1.44)/1.16)+(.071 if side<0 else -.117))
    colony=.09*channel+.226*clouds+.223*patch+.19*pocket+.18*fleck+.166*pits+.124*grit
    # Drier terra cotta in the group of recent replacements.
    cx,cs=repair_centre(side,address)
    dx=x-cx
    dy=s-cs
    new=sat((1.1-abs(dx+.29*dy)-.62*abs(dy))*2.71)
    green=sat((colony+.72*damp-.591-new*.31)*3.98)*sat(.73+.33*grit+.185*pits)
    lichen=sat((.451*pocket+.58*fleck+.445*pits+.33*grit-.933)*3.38)*(1-new)
    density=sat(.055+damp*.71+.163*clouds+.103*pits+.169*grit-.169*new)
    return np.stack((density,green,lichen),axis=2)


def bake(address=0):
    a=np.empty((SIZE,SIZE,3),np.uint8)
    x=LEFT+W*(np.arange(SIZE,dtype=np.float32)[None,:]+.5)/SIZE
    for side,offset in ((-1,0),(1,SIZE//2)):
        for j in range(0,SIZE//2,128):
            s=TOP+H*(np.arange(j,j+128,dtype=np.float32)[:,None]+.5)/(SIZE//2)
            a[j+offset:j+offset+128]=np.rint(255*growth(side,x,s,address))
    a[:74,:,:]=(51,0,0)
    BUILD.mkdir(exist_ok=True,parents=True)
    path=BUILD/("ClayWear.png" if not address else f"ClayWear_{address}.png")
    Image.fromarray(a).save(path,compress_level=2)
    return path
