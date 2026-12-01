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
patch = work / ("patched_"+config["version"])
assert "# BUILD_ID\t"+identity["main_build"] in (patch/"main.fixups.tsv").read_text()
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
    GFXAPI="nvn", DM_ENTITLEMENTS="", DM_PSO_GPUS="none", DM_COPY_ROMFS="NO", AOC="",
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
          "DMShaderCacheManifest","DMLocalDataManagement","UIFileSharingEnabled","LSSupportsOpeningDocumentsInPlace"):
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
