"""Publish a complete, non-empty MG asset directory on the same filesystem."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def release(out):
    def require_new():
        if out.exists() or out.is_symlink():
            raise FileExistsError(out)

    require_new()
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as scratch:
        ready = Path(scratch)/'ready'
        ready.mkdir()
        yield ready
        # Another bake may have won while we worked. Rename also refuses to
        # replace a non-empty directory if two completed bakes reach it at once.
        require_new()
        ready.rename(out)
