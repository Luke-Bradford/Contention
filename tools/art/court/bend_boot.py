"""Blend the boot from the rigid sole up to the shin without pinching the ankle."""
from stride_boot import build as original,TAGS


def weights(y,z,toe):
    h=min(1.,max(0.,(z-32.)/129.))
    ease=.5*h+.5*h*h*(3.-2.*h)
    ramp=min(1.,max(0.,(y+169.)/64.))
    shin=ease*ramp*(1.-toe)
    return 1.-toe-shin,toe,shin


def build(team,side,lod):
    m=original(team,side,lod)
    m.influences=[weights(y,z,w[1]) for (x,y,z),w in zip(m.points,m.influences,strict=True)]
    return m
