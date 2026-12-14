"""Stage a separate Battle project for a load test. Never update the source project."""
from vale_plan import MAP,ID,OUT,REPO
from verge_project import copy_files,independent,digest
from gallery import update
import subprocess,io,zipfile

COMMIT='cd8099d15252c1c59be41b6bf36205b726bdb184'

source=OUT.parent/'Bracken/Edge/Trial'
run=OUT/'Battle'
trial=run/'Trial'
if __name__=='__main__':
    run.mkdir(exist_ok=True)
    if not (run/'copy.json').is_file():
        copy_files(source,run,{'tools/unreal/ContentionCapture.ps1','Binaries/Win64/UnrealEditor-Contention.dll'})
    # Extract the merged project source and matching data only here. UBT owns
    # the trial binaries, which may have a different engine build from Bracken.
    raw=subprocess.check_output(['git','-C',str(REPO),'archive','--format=zip',COMMIT,
        'Contention.uproject','Source','Config','simcore/src','simcore/include','data','tools/unreal/ContentionCapture.ps1'])
    with zipfile.ZipFile(io.BytesIO(raw)) as arc:
        for name in arc.namelist():
            if name.endswith('/'):continue
            path=independent(trial/name,trial)
            path.parent.mkdir(parents=True,exist_ok=True)
            blob=arc.read(name)
            if name=='tools/unreal/ContentionCapture.ps1':
                # Keep the offscreen settings and hide the launcher's transient window.
                if blob.count(b'Start-Process -PassThru')!=1:raise ValueError('Verify launcher flags')
                blob=blob.replace(b'Start-Process -PassThru',b'Start-Process -WindowStyle Hidden -PassThru')
            if not path.exists() or path.read_bytes()!=blob:update(path,blob)
    # The Bracken trial predates the new road material and tree fade.
    env=REPO/'Content/Environment'
    for src in [*sorted((env/'Ground').glob('*.uasset')),env/'Dressing/M_CrownFade.uasset']:
        path=independent(trial/src.relative_to(REPO),trial)
        if not path.exists() or digest(src)!=digest(path):update(path,src.read_bytes())
    (run/'source.txt').write_text(COMMIT+'\n')
    dest=trial/'data/maps'/ID
    dest.mkdir(exist_ok=True)
    for k in ('map','dressing','scenario_valley'):
        path=independent(dest/(k+'.json'),trial)
        update(path,(MAP/path.name).read_bytes())
    print(trial)
