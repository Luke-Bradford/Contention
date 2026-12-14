"""Count degenerate texture triangles in each source chart and a simulated float16 conversion."""
import numpy as np
from pantile_export import unpack,ranges
from pantile_project import BUILD,STATES


def collapsed(chart):
    a=chart[:,1]-chart[:,0]
    b=chart[:,2]-chart[:,0]
    return int(np.count_nonzero(a[:,0]*b[:,1]==a[:,1]*b[:,0]))


def charts(file):
    doc,data=unpack(file.read_bytes())
    slices=ranges(doc)
    def values(idx,components):
        acc=doc["accessors"][idx]
        view=doc["bufferViews"][acc["bufferView"]]
        if (acc.get("byteOffset",0) or view.get("byteStride",4*components)!=4*components or
                acc["componentType"]!=(5126 if components==2 else 5125)):
            raise ValueError("Recheck storage")
        raw=data[slices[acc["bufferView"]]]
        return np.frombuffer(raw,"<f4" if components==2 else "<u4").reshape(-1,components)
    result={}
    for p in doc["meshes"][0]["primitives"]:
        ids=values(p["indices"],3)
        stats={"triangles":len(ids)}
        for channel in (0,1):
            key="TEXCOORD_"+str(channel)
            chart=values(p["attributes"][key],2)[ids]
            stats[key]=dict(full=collapsed(chart),half=collapsed(chart.astype("<f2").astype("<f4")))
        result[doc["materials"][p["material"]]["name"]]=stats
    return result


def survey():
    report={}
    for state in STATES:
        report[state]=[charts(BUILD/(state+str(lod)+".glb")) for lod in range(3)]
        for lod,data in enumerate(report[state]):
            if any(data["ClayTile"]["TEXCOORD_"+k]["full"] for k in ("0","1")):
                raise ValueError(("Collapsed clay texture triangle",state,lod))
    return report


if __name__=="__main__":
    for state,levels in survey().items():
        for lod,slots in enumerate(levels):
            print(state,lod,slots["ClayTile"])
