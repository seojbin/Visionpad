"""A commit's engine, outside the working tree: git helpers and the runner subprocess.

render(commit, request) extracts engine/ and game/ of `commit` (git archive, as
usertest2/tools/build_inventory.py does) into a temporary folder, copies runner.py next to them and runs
it there in a separate Python process (-I: only that snapshot is importable). The working tree, its
uncommitted changes and the game's saves play no part.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RUNNER = Path(__file__).resolve().with_name("runner.py")


def git(*args, check=True):
    result = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True)
    if check and result.returncode:
        raise ValueError(f"git {' '.join(args)}: {result.stderr.decode(errors='replace').strip()}")
    return result


def full_hash(rev):
    """The full 40-character hash of a commit (a short hash, branch or tag is resolved)."""
    result = git("rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}", check=False)
    if result.returncode:
        raise ValueError(f"no commit {rev!r} in this repository")
    return result.stdout.decode().strip()


def branch_contains(branch, commit):
    """True when `commit` is on `branch` (local or origin/)."""
    for ref in (branch, f"origin/{branch}"):
        if git("rev-parse", "--verify", "--quiet", ref, check=False).returncode == 0:
            return git("merge-base", "--is-ancestor", commit, ref, check=False).returncode == 0
    raise ValueError(f"no branch {branch!r} (local or origin)")


def render(commit, request):
    """frames.json content rendered by `commit`'s own engine for a runner request."""
    with tempfile.TemporaryDirectory(prefix="ut3-snapshot-") as folder:
        root = Path(folder) / "root"
        root.mkdir()
        archive = git("archive", commit, "engine", "game").stdout
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(root, filter="data")
        shutil.copy(RUNNER, root / "ut3_runner.py")
        request_path, out_path = Path(folder) / "request.json", Path(folder) / "frames.json"
        request_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        proc = subprocess.run([sys.executable, "-I", str(root / "ut3_runner.py"), str(root), str(request_path), str(out_path)],
                              cwd=root, env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
                              capture_output=True, text=True)
        if proc.returncode:
            raise ValueError(f"rendering at {commit[:12]} failed:\n{(proc.stderr or proc.stdout).strip()[-2000:]}")
        return json.loads(out_path.read_text(encoding="utf-8"))
