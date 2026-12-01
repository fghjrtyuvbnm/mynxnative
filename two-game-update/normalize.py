"""Reconstruct build-local shader tables from authenticated prior captures."""
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
from urllib.error import HTTPError
from urllib.request import urlopen

from remap import remap

repo, legacy, metadata, dest, archive = map(Path, sys.argv[1:])
meta = json.loads(metadata.read_bytes())
state = meta["state"]
dest.mkdir()
game, title, version = (state[k] for k in ("key","title","version"))
profile = repo / "dm/games" / title
ref = {"botw":"5fc927d5ed2d4ba0c950a69bf27578ddd5714945",
       "arceus":"80f27491457d507be5bbe5a1be8da3a9fb2ddd19"}[game]
prefix = "https://raw.githubusercontent.com/seedds/nxnative/"


def prior(ref, name, required=True):
    try:
        with urlopen(f"{prefix}{ref}/dm/games/{title}/{name}", timeout=45) as result:
            return result.read()
    except HTTPError as error:
        if error.code != 404 or required:
            raise
        return None


# Upstream profiles no longer track generated tables. This captures the
# tables from the exact build baseline and leaves current handwritten
# rules and the current compressed seed manifest in place.
for name in ("shader_map.tsv", "shader_pairs.tsv", "shader_facts.tsv", "pso_pairs.tsv",
             "shader_map.tsv.conflicts.tsv", "bf_want.tsv", "geo_pairs.tsv", "mesh_pairs.tsv"):
    payload = prior(ref, name, name == "shader_map.tsv")
    if payload is not None:
        (profile / name).write_bytes(payload)
recorded_map = None
for slot in (("link","shader") if game == "botw" else ("original",)):
    with tarfile.open(legacy / (slot + ".tar.xz")) as package:
        for member in package:
            if not member.isfile():
                continue
            path = member.name.removeprefix("./")
            if path.endswith("/shader_map.tsv"):
                recorded_map = package.extractfile(member).read().decode("utf-8")
            target = None
            if "/pkg/" in path and path.endswith(".bin"):
                target = dest / "shader/pkg" / path.split("/pkg/",1)[1]
            elif path.endswith("/pso_pairs.tsv"):
                target = dest / "shader/pso_pairs.tsv"
            elif path.startswith((f"patched_{version}/",f"extract/{version}/")):
                target = dest / path
            if target is None:
                continue
            assert target.resolve().is_relative_to(dest.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            with package.extractfile(member) as src, target.open("wb") as out:
                shutil.copyfileobj(src,out)

if recorded_map is None:
    recorded_map = prior("f3e53afe42c36ccc53883dfec94d22f27cf2348c","shader_map.tsv").decode() if game == "arceus" else (profile/"shader_map.tsv").read_text()
new_map = (profile/"shader_map.tsv").read_text()
os.environ.update(GAME=title,DM_GAME=title)
sys.path[:0] = [str(repo/n) for n in ("dm/gfx/tools","dm/tools","dm/games")]
remap(dest/"shader",recorded_map,new_map)

fixups = dest / f"patched_{version}/main.fixups.tsv"
notes = fixups.read_text()
assert "# BUILD_ID\t"+state["main_build"] in notes
if game == "botw" and "# SCREEN_ASPECT\t" not in notes:
    assert state["main_build"] == "cd57b23fa4bbad65803d9788c01821ee"
    assert "screen copy into a 16:9 picture" in fixups.with_name("main.cuts.tsv").read_text()
    fixups.write_text(notes.rstrip()+"\n# SCREEN_ASPECT\t1\n")
marker, = [l.split("\t")[1] for l in (profile/"game.tsv").read_text().splitlines() if l.startswith("romfs_marker\t")]
marker_path = dest / f"extract/{version}/RomFS" / marker
assert marker_path.resolve().is_relative_to(dest.resolve())
marker_path.parent.mkdir(parents=True, exist_ok=True)
marker_path.touch(exist_ok=True)
if game == "botw":
    config = profile / "game.tsv"
    rows = config.read_text().splitlines()
    assert any(r.startswith("fps_target\t") for r in rows)
    config.write_text("\n".join("fps_target\t30" if r.startswith("fps_target\t") else r for r in rows) + "\n")
(dest/"game-assets.json").write_text(json.dumps(meta["assets"]))
(dest/"build-state.json").write_text(json.dumps(state))
with tarfile.open(archive,"w:xz",preset=1) as output:
    for child in sorted(dest.iterdir()):
        output.add(child, child.name)
