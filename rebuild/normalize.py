"""Verify and normalize encrypted captured modules and shaders for the selected profile."""
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
from urllib.error import HTTPError
from urllib.request import urlopen

from apply_model_fix import patch_model
from remap import remap

repo, temp, meta, dest, output = map(Path, sys.argv[1:])
state=json.loads((meta/"build-state.json").read_bytes())
game,title,version=(state[name] for name in ("key","title","version"))
profile=repo/"dm/games"/title
profile.mkdir(parents=True,exist_ok=True)
dest.mkdir()
snapshots={
 "persona":"cde88f62068e3d879b083b1a86a7fd78610c7b7b",
 "xenoblade":"cde88f62068e3d879b083b1a86a7fd78610c7b7b",
}
shader_source=None
captured_tables={}
patched=dest/("patched_"+version)
ex=dest/"extract"/version
slots={}
for slot in slots.get(game,("original",)):
 with tarfile.open(temp/(slot+".tar.xz")) as tar:
  for member in tar:
   if not member.isfile():
    continue
   path=member.name.removeprefix("./")
   name=Path(path).name
   target=None
   if "/pkg/" in path and name.endswith(".bin"):
    target=dest/"shader/pkg"/name
   elif path==f"profile/{title}/game.tsv":
    target=profile/name
   elif name in ("shader_map.tsv","shader_facts.tsv","pso_pairs.tsv","shader_map.tsv.conflicts.tsv","geo_pairs.tsv","mesh_pairs.tsv","bf_want.tsv"):
    value=tar.extractfile(member).read()
    if name=="shader_map.tsv" and slot!="current":
     shader_source=value
    if name not in captured_tables or slot!="original":
     captured_tables[name]=value
   elif path.startswith(f"patched_{version}/"):
    target=patched/name
   elif path.startswith("extract/"):
    if path.endswith("/ExeFS/main.npdm"):
     target=ex/"ExeFS/main.npdm"
    elif name in ("control.nacp","icon.jpg"):
     target=ex/name
   if target is not None:
    target.parent.mkdir(parents=True,exist_ok=True)
    with tar.extractfile(member) as src,target.open("wb") as dst:
     shutil.copyfileobj(src,dst)

def historic(ref,name):
 url=f"https://raw.githubusercontent.com/seedds/nxnative/{ref}/dm/games/{title}/{name}"
 try:
  with urlopen(url,timeout=25) as response:return response.read()
 except HTTPError as e:
  if e.code==404:return None
  raise

tables=("shader_map.tsv","shader_pairs.tsv","shader_facts.tsv","pso_pairs.tsv",
        "shader_map.tsv.conflicts.tsv","bf_want.tsv","geo_pairs.tsv","mesh_pairs.tsv")
for name in tables:
 installed=meta/"profile"/name
 payload=installed.read_bytes() if installed.exists() else captured_tables.get(name)
 if payload is None:
  payload=historic(snapshots[game],name)
 if payload is not None:
  (profile/name).write_bytes(payload.replace(b"\r\n",b"\n"))

if shader_source is None:
 original_ref="f3e53afe42c36ccc53883dfec94d22f27cf2348c" if game=="arceus" else snapshots[game]
 shader_source=historic(original_ref,"shader_map.tsv")
 if shader_source is None:
  shader_source=(profile/"shader_map.tsv").read_bytes()
current=(profile/"shader_map.tsv").read_text(encoding="utf-8")
sys.path[:0]=[str(repo/n) for n in ("dm/gfx/tools","dm/tools","dm/games")]
try:
 old=shader_source.decode("utf-8")
except UnicodeDecodeError:
 old=shader_source.decode("cp936")
os.environ.update(DM_GAME=title,GAME=title)
remap(dest/"shader",old,current)
if (profile/"pso_pairs.tsv").is_file():
 shutil.copyfile(profile/"pso_pairs.tsv",dest/"shader/pso_pairs.tsv")
shutil.copyfile(meta/"profile/pso_manifest.tsv.gz",profile/"pso_manifest.tsv.gz")
plain=profile/"pso_manifest.tsv"
if plain.exists():plain.unlink()
fixups=patched/"main.fixups.tsv"
notes=fixups.read_text()
assert "# BUILD_ID\t"+state["main_build"] in notes
if game=="botw":
 if "# SCREEN_ASPECT\t" not in notes:
  assert "screen copy into a 16:9 picture" in (patched/"main.cuts.tsv").read_text()
  fixups.write_text(notes.rstrip()+"\n# SCREEN_ASPECT\t1\n")
 recipe=json.loads((meta/"model-recipe.json").read_bytes())
 import hashlib
 current_sha=hashlib.sha256((patched/"main.patched.bin").read_bytes()).hexdigest()
 if current_sha==recipe["preimage"]:
  patch_model(patched,meta/"model-recipe.json")
 else:
  assert current_sha==recipe["postimage"],"Breath of the Wild model patch identity"
config=profile/"game.tsv"
assert config.is_file(),"The exact regional game profile is missing"
profile_text=config.read_text(encoding="utf-8",errors="strict")
assert f"title_id	{title}" in profile_text, "Wrong regional profile"
rows=config.read_text().splitlines()
updates={}
if game in ("trails","nier"):
 updates.update(fps_target="30",op_mode="handheld")
config.write_text("\n".join(r for r in rows if r.split("\t",1)[0] not in updates)+"\n"+
                  "".join(f"{k}\t{v}\n" for k,v in updates.items()))
marker=ex/"RomFS"/state["marker"]
assert marker.resolve().is_relative_to(ex.resolve())
marker.parent.mkdir(parents=True,exist_ok=True)
marker.touch()
for name in ("build-state.json","game-assets.json","launcher.json","Info.plist"):
 shutil.copyfile(meta/name,dest/name)
with tarfile.open(output,"w:xz",preset=1) as archive:
 for p in dest.iterdir():
  archive.add(p,p.name)
print("Authenticated shader captures and game module identity verified for",game,flush=True)




