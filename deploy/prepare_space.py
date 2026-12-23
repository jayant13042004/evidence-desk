"""Prepare a minimal, disposable private demo from the current frontend build."""
from pathlib import Path
from shutil import copy2
from tempfile import mkdtemp

root = Path(__file__).resolve().parents[1]
dist = root / "frontend/dist"
if not (dist / "index.html").exists():
    raise SystemExit("Run npm run build --prefix frontend first.")
cache = root / ".cache"
cache.mkdir(exist_ok=True)
out = Path(mkdtemp(prefix="space-", dir=cache))


def include(source, name):
    target = out / name
    target.parent.mkdir(parents=True, exist_ok=True)
    copy2(source, target)


for path in (root / "backend/app").glob("*.py"):
    include(path, path.relative_to(root))
for path in (root / "data/sample").glob("*.txt"):
    include(path, path.relative_to(root))
for name in ("requirements.txt", "data/v1.jsonl"):
    include(root / name, name)
include(dist / "index.html", "static/index.html")
for path in (dist / "assets").glob("*"):
    if path.suffix in (".js", ".css"):
        include(path, Path("static/assets") / path.name)
for name in ("Dockerfile", "server.py", "README.md"):
    include(root / "deploy" / name, name)
print(out)
