"""Private ADC clothing trial using the same runtime as the grocer study."""
from pathlib import Path
import argparse,json,shutil
import shop_project as previous
from field_snapshot import ROOT,FIELD,digest,independent
from verge_project import copy_files,check_files

WORK=FIELD/"Kit"
COPY=WORK/"Trial"
BUILD=WORK/"Build"
SOURCE=Path("D:/Contention/work/assets-r15-soldiers-b")
NAME="SK_Soldier_adc_0"
ASSET="Content/Units/Soldiers/"+NAME+".uasset"
PAD="Content/Maps/LookDev.umap"
DEST="Content/Bench/Field/Kit"


def verify(create=False,full=False):
    if create and not (WORK/"copy.json").exists():
        previous.verify()
        from shop_check import bindings
        bindings()
        copy_files(previous.COPY,WORK,{ASSET})
        shutil.copyfile(previous.WORK/"runtime.json",independent(WORK/"runtime.json",WORK))
    if create and not (COPY/PAD).exists():
        p=independent(COPY/PAD,COPY)
        shutil.copyfile(ROOT/PAD,p)
        (WORK/"pad.json").write_text(json.dumps({PAD:digest(p)}))
    if digest(independent(COPY/PAD,COPY))!=json.loads((WORK/"pad.json").read_bytes())[PAD]:
        raise ValueError("Check the look-dev pad")
    check_files(previous.COPY,WORK,{ASSET},DEST,full,[PAD])
    p=independent(COPY/ASSET,COPY)
    stock=json.loads((WORK/"copy.json").read_bytes())[ASSET][0]
    sig=WORK/"sources.json"
    if digest(p)!=stock and (not sig.exists() or digest(p)!=json.loads(sig.read_bytes())[str(p)]):
        raise ValueError("Inspect the private uniform")
    print("PASS isolated character trial")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--copy",action="store_true")
    parser.add_argument("--full",action="store_true")
    parser.add_argument("--mode",choices=("Control","Kit","Import"))
    args=parser.parse_args()
    verify(args.copy,args.full)
    if args.mode:
        original=digest(COPY/ASSET)==json.loads((WORK/"copy.json").read_bytes())[ASSET][0]
        if (args.mode=="Control" and not original) or (args.mode=="Kit" and original):
            raise ValueError("Mismatched control or dressed model")
