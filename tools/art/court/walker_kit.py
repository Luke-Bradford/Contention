"""Bake one original walker via the project's kit pipeline. Static distance study."""
import argparse
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/"pipeline")]
import assetlib
import kitrun
import walkers

parser=argparse.ArgumentParser()
kitrun.add_common_args(parser,"mill_walker")
args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
layers=[assetlib.Layer(k,tint=t,roughness=.81,wear=.035,dirt=.28) for k,t in {
    "Cloth":(.129,.122,.094),"Field":(.096,.099,.069),"Duffle":(.123,.115,.076),
    "Straw":(.15,.127,.09),"Soot":(.037,.033,.027),"Skin":(.383,.225,.139)}.items()]


def make():
    m=assetlib.MeshBuilder()
    walkers.walker(m,f"mill/{args.seed}",0,0)
    coords=list(zip(*m.points()))
    return m,tuple(max(row)-min(row) for row in coords)


kitrun.produce(args,make,layers,None,[],{"role":"static scale figure"},no_bevel=[k.name for k in layers])
