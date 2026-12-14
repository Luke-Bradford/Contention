"""Keep the signed iteration and restore the starting cab inside its own private copy."""
from pathlib import Path
import shutil
from carrier_project import verify,independent,read,digest,WORK,EDIT,SOURCE,BUILD,HERE


def reopen():
    if (WORK.parent.parent/"Editor.lock").exists():raise ValueError("Wait for the editor")
    if (WORK/"review.json").exists() or (WORK/"Motion").exists():raise ValueError("Keep reviewed trial")
    verify("Current")
    home=WORK/"Current"
    target=home/"Trial"
    record=independent(home/"model.json",home)
    info=read(record)
    folder=independent(WORK/("Study-"+digest(record)[:12]),WORK)
    folder.mkdir()
    for path in [home/"Import.log",*BUILD.glob("*"),*(WORK/"Stills/Current").glob("*"),*HERE.glob("carrier*")]:
        if not path.is_file():continue
        key=path.relative_to(WORK) if path.is_relative_to(WORK) else Path("Scripts")/path.name
        dst=independent(folder/key,folder)
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,dst)
        if digest(path)!=digest(dst):raise ValueError("Check archive")
    for k in EDIT:
        src=independent(SOURCE/"Trial"/k,SOURCE/"Trial")
        dst=independent(target/k,target)
        if digest(src)!=info["original"][k] or digest(dst)!=info["files"][k]:raise ValueError(k)
        saved=independent(folder/k,folder)
        saved.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(dst,saved)
        if digest(saved)!=info["files"][k]:raise ValueError(k)
    for k in EDIT:shutil.copyfile(SOURCE/"Trial"/k,independent(target/k,target))
    record.rename(folder/"model.json")
    verify("Current",initial=True)
    print(folder)


if __name__=="__main__":reopen()
