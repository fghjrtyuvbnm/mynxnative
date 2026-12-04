"""Relink the iOS host with the installed game's shader identity."""
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tarfile
import zipfile
from urllib.error import HTTPError
from urllib.request import urlopen

APP = "Payload/DmIOS.app/"
repo, original, metadata, work, output = [Path(v).resolve() for v in sys.argv[1:]]
work.mkdir()
with tarfile.open(original) as archive:
    archive.extractall(work, filter="data")
with tarfile.open(metadata) as archive:
    archive.extractall(work / "link", filter="data")
link = work / "link"
config = json.loads((link/"config.json").read_bytes())
old = plistlib.loads((link / "Info.plist").read_bytes())
identity = old["DMExternalDataIdentity"]
title = identity["title_id"]
chain = identity["shader_chain"]
assert title == config["title"] and chain == config["chain"]
assert subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip() == config["source"]
profile = repo / "dm/games" / title
ref = {"01007EF00011E000":"5fc927d5ed2d4ba0c950a69bf27578ddd5714945", "01001F5010DFA000":"80f27491457d507be5bbe5a1be8da3a9fb2ddd19"}[title]
for name in ("shader_map.tsv", "shader_pairs.tsv", "shader_facts.tsv", "pso_pairs.tsv",
             "shader_map.tsv.conflicts.tsv", "bf_want.tsv", "geo_pairs.tsv", "mesh_pairs.tsv"):
    url = f"https://raw.githubusercontent.com/seedds/nxnative/{ref}/dm/games/{title}/{name}"
    try:
        with urlopen(url, timeout=30) as response:
            (profile/name).write_bytes(response.read())
    except HTTPError as error:
        if error.code != 404 or name == "shader_map.tsv":
            raise
if title == "01007EF00011E000":
    config_file=profile/"game.tsv"
    config_file.write_text("\n".join("fps_target\t30" if l.startswith("fps_target\t") else l for l in config_file.read_text().splitlines())+"\n")
patch = work / ("patched_"+config["version"])
fixups=patch/"main.fixups.tsv"
notes=fixups.read_text()
if title == "01001F5010DFA000":
    import hashlib
    recipe = json.loads((work.parent / "arceus-delta.json").read_bytes())
    guest = patch / "main.patched.bin"
    executable = bytearray(guest.read_bytes())
    assert hashlib.sha256(executable).hexdigest() == recipe["original"]
    assert [r[0] for r in recipe["edits"]] == [0x1a5aea4, 0x1e916b8]
    for offset, before, after in recipe["edits"]:
        assert executable[offset:offset+16] == bytes.fromhex(before)
        executable[offset:offset+16] = bytes.fromhex(after)
    assert hashlib.sha256(executable).hexdigest() == recipe["expected"]
    guest.write_bytes(executable)
assert "# BUILD_ID\t"+identity["main_build"] in notes
if title == "01007EF00011E000" and "# SCREEN_ASPECT\t" not in notes:
    assert identity["main_build"] == "cd57b23fa4bbad65803d9788c01821ee"
    assert "screen copy into a 16:9 picture" in fixups.with_name("main.cuts.tsv").read_text()
    fixups.write_text(notes.rstrip()+"\n# SCREEN_ASPECT\t1\n")
extract = next((p.parent for p in work.rglob("icon.jpg") if p.parent.is_relative_to(work/"extract")), work/"extract"/config["version"])
marker = next(row.split("\t")[1] for row in (profile/"game.tsv").read_text().splitlines() if row.startswith("romfs_marker\t"))
stub = extract/"RomFS"/marker
assert stub.resolve().is_relative_to(extract.resolve())
stub.parent.mkdir(parents=True,exist_ok=True)
stub.touch(exist_ok=True)
for name in ("c1_full.tsv","cb_extent.tsv"):
    shutil.copyfile(link/name,profile/name)
stage = work / "ipa"
derived = work / "derived"
env = dict(os.environ, GAME=title, DM_GAME=title, DM_ROOT=str(work), W=str(stage), PATCHED=str(patch),
    ROMFS=str(extract/"RomFS"), MSL_IOS=str(link/"msl"), FONT_PY=sys.executable,
    DM_PYTHON=sys.executable,GFXAPI="nvn", DM_ENTITLEMENTS="", DM_PSO_GPUS="none", DM_COPY_ROMFS="NO", AOC="",
    DM_APP_VERSION=old["CFBundleShortVersionString"], DM_BUNDLE_ID=old["CFBundleIdentifier"],
    DM_DISPLAY_NAME=old["CFBundleDisplayName"], DM_LANG=old["DMLanguage"], DM_ICON=str(extract/"icon.jpg"),
    DM_XCODE_DERIVED_DATA=str(derived))

def run(*args):
    subprocess.run([str(x) for x in args], env=env, check=True)

run("bash",repo/"dm/ios/tools/build_ipa.sh","--prepare-xcode")
project = stage/"xcode"
plist = project/"Gen/Info.plist"
info = plistlib.loads(plist.read_bytes())
for k in ("DMExternalGameData","DMExternalRomFSMarker","DMExternalDataVersion","DMExternalDataIdentity",
          "DMShaderCacheManifest","DMTabletPad","DMLocalDataManagement","UIFileSharingEnabled","LSSupportsOpeningDocumentsInPlace"):
    if k in old: info[k] = old[k]
plist.write_bytes(plistlib.dumps(info))
shutil.copyfile(link/"launcher.json",project/"Gen/dm/launcher.json")
schemes = list((project/"DmIOS.xcodeproj/xcshareddata/xcschemes").glob("*.xcscheme"))
scheme, = [p.stem for p in schemes if p.stem.endswith(f"({title})")]
run("xcodebuild","-project",project/"DmIOS.xcodeproj","-scheme",scheme,"-configuration","Release",
    "-destination","generic/platform=iOS","-derivedDataPath",derived,"CODE_SIGNING_ALLOWED=NO","CODE_SIGNING_REQUIRED=NO",
    "DM_COPY_GAME_RESOURCES=NO","DM_XCODE_OUTPUT_ROOT="+str(derived),"SYMROOT="+str(derived/"Build/Products"),
    "OBJROOT="+str(derived/"Build/Intermediates.noindex"),"build")
app = derived/"Build/Products/Release-iphoneos/DmIOS.app"
skip = [v for n in ("_CodeSignature","embedded.mobileprovision","romfs","romfs.img","aoc","msl") for v in ("--skip",APP+n)]
run(sys.executable,repo/"dm/ios/tools/pack_ipa.py",output,*skip,APP.rstrip("/")+"="+str(app))
with zipfile.ZipFile(output) as package:
    assert package.testzip() is None
    result = plistlib.loads(package.read(APP+"Info.plist"))
    assert result["DTSDKName"] == "iphoneos27.2"
    assert result["DMExternalDataIdentity"] == identity
    assert result["DMShaderCacheManifest"] == old["DMShaderCacheManifest"]
    assert b"DmPadEdit.1.2D" in package.read(APP+result["CFBundleExecutable"])
    assert not any(n.startswith((APP+"romfs",APP+"msl/",APP+"aoc/")) for n in package.namelist())
