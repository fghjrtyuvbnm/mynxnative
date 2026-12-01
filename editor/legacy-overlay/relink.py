"""Build a controller-edited executable from the original pinned game capture."""
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tarfile

repo, original, metadata, work, output = [Path(v).resolve() for v in sys.argv[1:]]
config_root=Path(__file__).resolve().parent
key=os.environ["BUILD_GAME"]
with tarfile.open(original) as package:
    package.extractall(work,filter="data")
link=work/"link"
with tarfile.open(metadata) as package:
    package.extractall(link,filter="data")
cfg=json.loads((link/"config.json").read_bytes())
old=plistlib.loads((link/"Info.plist").read_bytes())
title=cfg["title"]
def run(*args,**kwargs):
    subprocess.run([str(x) for x in args],check=True,**kwargs)
assert subprocess.check_output(["git","-C",repo,"rev-parse","HEAD"],text=True).strip()==cfg["source"]
env=dict(os.environ,GAME=title,DM_GAME=title,DM_ROOT=str(work),WORK=str(work/"tmp"),
         FONT_PY=sys.executable,DM_PYTHON=sys.executable,DM_PSO_GPUS="none",DM_ENTITLEMENTS="",
         GFXAPI=cfg["gfx"],DM_COPY_ROMFS="NO",AOC="")
(work/"tmp").mkdir()
profile=work/"profile"/title
if (profile/"game.tsv").is_file():
    env.update(DM_GAMES_DIR=str(profile.parent),DM_GAMES_FIRST="1")
else:
    profile=repo/"dm/games"/title
if key=="resonance":
    sys.path.insert(0,str(config_root.parent/"scripts/resonance_cache"))
    from apply_profile import apply as apply_profile
    from restore_reference import restore
    from build_cache_launcher import set_defaults
    apply_profile(repo)
    grant=config_root.parents[1]/"games/resonance/grant.enc"
    sys.path.insert(0,str(config_root.parents[1]/"scripts"))
    from ipa_crypto import transform
    current=work/"reference-transfer.json"
    previous=json.loads(current.read_bytes())
    replacement=work/"new-transfer.json"
    transform(grant,replacement,bytes.fromhex(os.environ["BUILD_CIPHER_KEY"]),True)
    manifest=json.loads(replacement.read_bytes())
    assert manifest["files"]==previous["files"]
    for old_part,new_part in zip(previous["parts"],manifest["parts"],strict=True):
        assert {k:v for k,v in old_part.items() if k!="url"}=={k:v for k,v in new_part.items() if k!="url"}
    replacement.replace(current)
    restore(work)
    profile=repo/"dm/games"/title
    set_defaults(profile)
    run(sys.executable,repo/"dm/gfx/tools/dmsh_chain.py","--header",env=env)
assert (profile/"game.tsv").is_file(),profile
for table in (*profile.glob("*.tsv"),*profile.glob("*.py")):
    data=table.read_bytes()
    try:data.decode("utf-8")
    except UnicodeDecodeError:table.write_bytes(data.decode("cp936").encode("utf-8"))
for table in ("c1_full.tsv","cb_extent.tsv"):
    if (link/table).is_file():
        shutil.copyfile(link/table,profile/table)
old_tables=link/"previous-tables"
for table in old_tables.glob("*.tsv") if key=="astlibra" else ():
    current=profile/table.name
    raw=table.read_bytes()
    if current.is_file() and current.read_bytes().splitlines()==raw.splitlines():
        continue
    current.write_bytes(raw)
conflicts=profile/"shader_map.tsv.conflicts.tsv"
if not conflicts.exists() and key=="trails":
    conflicts.write_text("# kind: evidence  control-section key conflict rulings: empty\ndm_ctl_sha16\tchosen_pc\tclass\tcandidates\trecords\n")
patch=work/("patched_"+cfg["version"])
if not patch.is_dir():
    patch,=[x.parent for x in work.rglob("main.fixups.tsv") if x.parent.name.startswith("patched")]
assert "# BUILD_ID\t"+cfg["main_build"] in (patch/"main.fixups.tsv").read_text()
extract=work/"extract"/cfg["version"]
icon=extract/"icon.jpg"
if not icon.is_file():
    icons=[x for x in (work/"extract").rglob("icon.jpg")]
    icon=icons[0] if icons else icon
    if icons:extract=icon.parent
marker_name=cfg["marker"] or next(line.split("\t")[1] for line in (profile/"game.tsv").read_text().splitlines() if line.startswith("romfs_marker\t"))
marker=extract/"RomFS"/marker_name
assert marker.resolve().is_relative_to(extract.resolve())
marker.parent.mkdir(parents=True,exist_ok=True)
marker.touch(exist_ok=True)
sources=repo/"dm/ios/Sources"
if cfg["runtime"]=="legacy":
    sys.path.insert(0,str(config_root.parent/"scripts/resonance_cache"))
    from apply_runtime import apply
    apply(repo,source=cfg["source"])
    if key=="resonance":
        settings=repo/"dm/games/settings.tsv"
        rows=settings.read_text().splitlines()
        # The generated table is replaced by the installed launcher JSON below.
        # The old parser cannot read the two new build-time setting definitions.
        rows=[line for line in rows if line.split(chr(9),1)[0] not in {"DM_PHONE_MOTION","DM_PAD_SWAP_FACE"}]
        settings.write_text(chr(10).join(rows)+chr(10))
    sys.path[:0]=[str(repo/d) for d in ("dm/games","dm/tools","scripts")]
    import game, profile_guess, build_ipa_from_nsp
    os.environ.update(env)
    if old.get("DMTouchOnly"):
        import touch_build
        build_ipa_from_nsp.pg=profile_guess
        touch_build.configure_profile(build_ipa_from_nsp,game.load(title))

    if key=="torneko":
        run("git","apply","--include=dm/host/*",config_root/"torneko-cache.patch",cwd=repo)
        build_ipa_from_nsp.pg=profile_guess
        build_ipa_from_nsp.set_keys(game.load(title),{
            "mem_reserve":("0x140000000","iOS guest address space"),
            "mem_alias":("0x118000000","iOS Unreal alias space"),
        },"iOS address space")
    if cfg["refine"]:
        build_ipa_from_nsp.pg=profile_guess
        g=game.load(title)
        if g.int("sys_resource")==0:
            build_ipa_from_nsp.refine_after_rewrite(g,extract,patch)
else:
    shutil.copytree(config_root.parents[1]/"runtime"/key,repo,dirs_exist_ok=True)
if cfg["gpu_cleanup"]:
    run("git","apply","--include=dm/gfx/nvn/nvn_mtl.m",config_root/("gpuarchiver-cleanup-ffr.patch" if key=="resonance" else "gpuarchiver-cleanup.patch"),cwd=repo)
    main=sources/"main.m"
    text=main.read_text()
    pos=text.index("static char *g_argv")
    text=text[:pos]+"void dm_ios_gpuarchiver_cleanup(NSString *documents);\n\n"+text[pos:]
    phrase='if (freopen(log.fileSystemRepresentation, "w", stderr)) setvbuf(stderr, NULL, _IOLBF, 0);'
    assert text.count(phrase)==1
    text=text.replace(phrase,phrase+"\n    dm_ios_gpuarchiver_cleanup(doc);",1)
    main.write_text(text)
for directory in (config_root/"sources"/cfg["editor"],):
    for file in directory.iterdir():
        shutil.copyfile(file,sources/file.name)
if key=="trails" and profile.is_relative_to(work):
    # The original Trails build overlaid its captured files on the registered profile.
    registered=repo/"dm/games"/title
    shutil.copytree(profile,registered,dirs_exist_ok=True)
    profile=registered
    for name in ("DM_GAMES_DIR","DM_GAMES_FIRST"):env.pop(name,None)
if key=="disco":
    sys.path[:0]=[str(repo/d) for d in ("dm/games","dm/tools","scripts")]
    env.pop("DM_GAMES_FIRST",None)
    env["DM_GAMES_DIR"]=str(work/"profile")
    os.environ.update(env)
    import game, profile_guess, build_ipa_from_nsp
    build_ipa_from_nsp.pg=profile_guess
    g=game.load(title)
    logs=work/"logs"
    logs.mkdir(exist_ok=True)
    build_ipa_from_nsp.provisional_prep(Path(sys.executable),repo,env,logs,g)
    build_ipa_from_nsp.heap_check(repo,extract,patch,work,env,logs,g)
derived=work/"derived"
stage=work/"ipa"
env.update(W=str(stage),PATCHED=str(patch),ROMFS=str(extract/"RomFS"),
           MSL_IOS=str(link/"msl"),DM_XCODE_DERIVED_DATA=str(derived),DM_BUNDLE_ID=old["CFBundleIdentifier"],
           DM_DISPLAY_NAME=old["CFBundleDisplayName"],DM_LANG=old.get("DMLanguage","en-GB"),
           DM_APP_VERSION=old["CFBundleShortVersionString"],DM_ICON=str(icon) if icon.is_file() else "")
run("bash",repo/"dm/ios/tools/build_ipa.sh","--prepare-xcode",env=env)
project=stage/"xcode"
plist=project/"Gen/Info.plist"
info=plistlib.loads(plist.read_bytes())
info.update({k:v for k,v in old.items() if k.startswith("DM") or k in ("UIFileSharingEnabled","LSSupportsOpeningDocumentsInPlace")})
plist.write_bytes(plistlib.dumps(info))
shutil.copyfile(link/"launcher.json",project/"Gen/dm/launcher.json")
scheme,=[p.stem for p in (project/"DmIOS.xcodeproj/xcshareddata/xcschemes").glob("*.xcscheme") if p.stem.endswith(f"({title})")]
run("xcodebuild","-project",project/"DmIOS.xcodeproj","-scheme",scheme,"-configuration","Release",
    "-destination","generic/platform=iOS","-derivedDataPath",derived,"CODE_SIGNING_ALLOWED=NO",
    "CODE_SIGNING_REQUIRED=NO","DM_COPY_GAME_RESOURCES=NO","DM_XCODE_OUTPUT_ROOT="+str(derived),
    "SYMROOT="+str(derived/"Build/Products"),"OBJROOT="+str(derived/"Build/Intermediates.noindex"),"build",env=env)
app=derived/"Build/Products/Release-iphoneos/DmIOS.app"
exe=app/old["CFBundleExecutable"]
binary=exe.read_bytes()
assert b"DmPadEdit.1.2D" in binary and b"DmPadEdit.1.3D" in binary and b"editResizeAll:" in binary
if cfg["gpu_cleanup"]:assert b"com.apple.gpuarchiver" in binary
assert plistlib.loads((app/"Info.plist").read_bytes())["DTSDKName"]=="iphoneos27.2"
shutil.copyfile(exe,output)

