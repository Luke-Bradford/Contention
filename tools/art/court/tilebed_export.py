"""Same barn, shell, age chart and addresses. Replace only the clay primitive."""
from pathlib import Path
import json
from tilebed_project import HERE,WORK,BUILD,REFERENCE,STATES,digest,read,previous
from tilebed_courses import detailed,roof,bake
from pantile_export import replace,sites,ruin_kit
from pantile_kit import pieces
from pantile_uv import charts


def build():
    prior=previous()
    plans=REFERENCE/"Build"
    baseline=read(plans/"report.json")
    files=bake(BUILD)+[Path(ruin_kit.__file__),plans/"report.json",REFERENCE/"packages.json"]
    files.extend(HERE/(key+".py") for key in ("tilebed_courses","tilebed_export","tilebed_project",
                 "pantile_kit","pantile_export","pantile_weather","pantile_uv"))
    items={(p.side,p.row,p.i):p for p in pieces()}
    states={k:dict(changed=sites(items.values(),k),levels=[]) for k in STATES}
    for lod in range(3):
        src=plans/f"Laid{lod}.glb"
        files.append(src)
        ref=baseline["states"]["Laid"]["levels"][lod]
        if prior["states"]["Laid"]["levels"][lod]["triangles"]!=ref["triangles"]:
            raise ValueError("Source mismatch")
        for state in STATES:
            arrays,repairs=roof(items,lod,state)
            data,meta=replace(src.read_bytes(),arrays)
            before=baseline["states"][state]
            if (meta["unchanged"]!=ref["unchanged"] or meta["slots"]!=ref["slots"]
                    or states[state]["changed"]!=before["changed"]):
                raise ValueError("Slot, site or other surface drift")
            file=BUILD/f"{state}{lod}.glb"
            file.write_bytes(data)
            files.append(file)
            audit=charts(file)["ClayTile"]
            if any(audit["TEXCOORD_"+k][p] for k in ("0","1") for p in ("full","half")):
                raise ValueError("Recheck thin edges")
            meta.update(uv=audit,remapped=repairs,individual=sum(detailed(t,lod,state) for t in items.values()))
            states[state]["levels"].append(meta)
            print(lod,state,meta["triangles"],meta["clay"],meta["individual"],repairs,flush=True)
    result=dict(sources={str(f.resolve()):digest(f) for f in files},states=states,tiles=len(items))
    (BUILD/"report.json").write_text(json.dumps(result,indent=1))


if __name__=="__main__":
    build()
