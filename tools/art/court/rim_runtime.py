"""Retain the complete 824 runtime and its data in the art area for a matched comparison."""
from pathlib import Path
import hashlib,json,shutil
from verge_project import PIN
from nose_project import WORK as PARENT,independent,read,digest

WORK=PARENT.parent/"Rim"
SNAPSHOT=WORK/"Runtime824"
COMMIT="ef6f226584e8c656a4e7dfdebdfa96551ea29cfa"
SCENARIO="Battle started on greybox_01, scenario slice (seed 1, data hash b497d74c34d627d5)"
EXPECTED="1fc2e09850e4520a9204a88d88791d34be3db489713b5623724aeda51e2cfce4"


def evidence():
    values={p.relative_to(SNAPSHOT).as_posix():digest(independent(p,SNAPSHOT))
            for p in SNAPSHOT.rglob("*") if p.is_file()}
    if hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()!=EXPECTED:
        raise ValueError("Check private 824 runtime")
    return dict(source=str(SNAPSHOT),commit=COMMIT,build=read(SNAPSHOT/PIN[3])["BuildId"],
                signatures={k:values[k] for k in PIN},
                data={k:v for k,v in values.items() if k not in PIN and not k.startswith("data/maps/proof_court/")})


def validate(home,pin):
    trial=home/"Trial"
    record=home/"runtime.json"
    if not record.is_file() and not pin: return set()
    doc=evidence()
    values={**doc["data"],**doc["signatures"]}
    old=read(home/"copy.json")
    if any(k not in old for k in values):raise ValueError("Different project layout")
    if pin:
        if record.exists():raise ValueError("Already on a retained build")
        for k,sha in values.items():
            if digest(independent(trial/k,trial)) not in (sha,old[k][0]):
                raise ValueError("Unknown runtime "+k)
        for k,sha in values.items():
            if digest(trial/k)!=sha:shutil.copyfile(SNAPSHOT/k,independent(trial/k,trial))
        independent(record,home).write_text(json.dumps(doc,indent=1))
    if read(record)!=doc:raise ValueError("Runtime summary")
    for k,sha in values.items():
        if digest(independent(trial/k,trial))!=sha:raise ValueError("Runtime "+k)
    actual={p.relative_to(trial).as_posix() for p in (trial/"data").rglob("*") if p.is_file()}
    if actual!={k for k in values if k.startswith("data/")}:raise ValueError("Scenario files")
    return set(doc["data"])
