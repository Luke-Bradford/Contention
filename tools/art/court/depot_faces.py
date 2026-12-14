"""Orthographic profile checks in identical light with and without albedo."""
from pathlib import Path
import sys
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from depot_parts import scene,aim,photograph,surface
from depot_people import member,place


def check():
    sc=scene(1860,950,6)
    clay=surface('Unpainted',(.28,.28,.28),.63)[0]
    for j,team in enumerate(('adc','edp')):
        for k in range(6):
            i=k%3
            fig,prop=member(team,i)
            for ob in fig.children:
                if ob==prop or ob.dimensions.z>1:
                    ob.hide_render=True
                elif k<3:
                    ob.data.materials.clear()
                    ob.data.materials.append(clay)
            place(fig,(k-2.5)*.341,0,90 if '--side' in sys.argv else 34)
            fig.location.z=-j*.385
    cam=aim((0,-6,1.46),(0,0,1.46),60)
    cam.data.type='ORTHO'
    cam.data.ortho_scale=2.09
    photograph(sc,sys.argv[-1])


if __name__=='__main__':check()
