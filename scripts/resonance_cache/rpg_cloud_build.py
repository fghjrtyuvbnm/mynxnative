"""Compile a build-matched external-data IPA on the hosted Apple Silicon Mac."""
import concurrent.futures
import hashlib
import urllib.parse
import urllib.request
import importlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tarfile
import re
import zipfile

def restore_original(work):
    reference=json.loads((work/'reference.json').read_bytes())
    original=work/'reference.tar.gz'
    with original.open('xb') as combined:
        for part in reference['parts']:
            url=part['url']
            parsed=urllib.parse.urlsplit(url)
            assert parsed.scheme=='https' and parsed.hostname.endswith('.githubusercontent.com')
            try:
                with urllib.request.urlopen(url,timeout=45) as response:
                    data=response.read(part['bytes']+1)
            except Exception:
                raise RuntimeError('Temporary private shader input could not be retrieved') from None
            assert len(data)==part['bytes'] and hashlib.sha256(data).hexdigest()==part['sha256']
            combined.write(data)
    assert hashlib.sha256(original.read_bytes()).hexdigest()==reference['archive_sha256']
    with tarfile.open(original) as tar:
        members=[row for row in tar if row.name.startswith(('extract/v1/','aoc/'))]
        tar.extractall(work,members=members,filter='data')
    (work/'extract/v1').rename(work/'extract/v65536')
    original.unlink()
    (work/'reference.json').unlink()


def main(repo, archive, work, out):
    repo,archive,work,out=map(lambda p:Path(p).resolve(),(repo,archive,work,out))
    work.mkdir(); out.mkdir()
    with tarfile.open(archive) as tar: tar.extractall(work,filter='data')
    state=json.loads((work/'build-state.json').read_bytes())
    title,version,chain=state['title'],state['version'],state['chain']
    restore_original(work)
    assert subprocess.check_output(['git','-C',repo,'rev-parse','HEAD'],text=True).strip()==state['source_commit']
    profile=repo/'dm/games'/title
    settings=profile/'game.tsv'
    text=settings.read_text()
    assert text.count('fps_target\t60')==1 and not any(l.startswith('op_mode\t') for l in text.splitlines())
    settings.write_text(text.replace('fps_target\t60','fps_target\t30').rstrip()+'\nop_mode\thandheld\n')
    # Derived profiles with no conflict rulings still need the required table header.
    conflicts=profile/'shader_map.tsv.conflicts.tsv'
    if not conflicts.exists():
        conflicts.write_text('# kind: evidence  control-section key conflict rulings: empty\ndm_ctl_sha16\tchosen_pc\tclass\tcandidates\trecords\n')
    os.environ.update(GAME=title,DM_GAME=title)
    sys.path[:0]=[str(repo/p) for p in ('scripts','dm/tools','dm/games','dm/gfx/tools')]
    build=importlib.import_module('build_ipa_from_nsp')
    g=importlib.import_module('game').load(title)
    assert build.chain_of(repo)==chain
    build.PROG.mode='lines'; build.PROG.plan(5)
    logs=work/'logs'; logs.mkdir()
    (work/'tmp').mkdir()
    env=dict(os.environ,J='6',WORK=str(work/'tmp'),DM_ROOT=str(work))
    patched=work/('patched_'+version)
    patched.mkdir()
    ex=work/'extract'/version
    assert not build.build_mismatch(ex,version,g)
    def rewrite(name):
        with (logs/f'rewrite_{name}.log').open('wb') as log:
            subprocess.run([sys.executable,repo/'dm/tools/patch_nso.py',ex/'ExeFS'/name,patched,name],
                           cwd=repo,env=dict(env,DM_REWRITE_J='1'),stdout=log,stderr=subprocess.STDOUT,check=True)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        list(pool.map(rewrite,g.words('modules')))
    assert state['main_build'] in (patched/'main.fixups.tsv').read_text()
    xlate=repo/'dm/gfx/tools/dmsh_xlate_bin/dmsh_xlate'
    build.check_prereqs(env,xlate)
    build.decode_ue_shaders(repo,{version:ex},version,patched,work,env,logs,g)
    shader=work/'shader'
    pkey=build.split_shaders(sys.executable,repo,[ex/'RomFS'],[ex/'ExeFS/main'],shader/'pkg',env,logs,g,
                            dlc_roms=list((work/'aoc').glob('*')),write_tables=True)
    ios=build.build_shaders(Path(sys.executable),repo,shader,xlate,env,logs,g,pkey,pull=True)
    build_log=(logs/'dmsh_build.log').read_text(errors='replace')
    count=re.search(r'shaders (\d+): ok (\d+)',build_log)
    assert count and int(count[1])>=73496 and int(count[1])-int(count[2])<=11, count
    print('Verified shader count:',count.group(0),flush=True)
    lib=build.shader_lib.view(ios/('b-'+chain))
    stamp=dict(l.split(chr(9),1) for l in (lib/'inputs.tsv').read_text().splitlines() if l and not l.startswith('#'))
    manifest=dict(format_version=1,identity=dict(title_id=title,main_build=state['main_build'],shader_chain=chain,shader_inputs=stamp['inputs']),files=json.loads((work/'game-assets.json').read_bytes()))
    with (out/'shaders.pack').open('xb') as stream:
        stream.write(b'FFRSMSL1')
        files=sorted((p for p in lib.iterdir() if p.suffix in ('.json','.metallib','.tsv')),key=lambda p:p.name)
        assert any(p.suffix=='.metallib' for p in files)
        for p in files:
            raw=p.read_bytes(); stream.write(raw)
            manifest['files'].append(dict(path='msl/b-'+chain+'/'+p.name,size=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    raw=json.dumps(manifest,separators=(',',':')).encode()
    (out/'game-data.json').write_bytes(raw)
    ex=work/'extract'/version; derived=work/'xcode-dd'
    display='FINAL FANTASY RESONANCE'
    bundle='org.nxnative.'+title.lower()
    # Bundle versions accept only three numeric fields; the game release stays in build-state.
    app_version='1.0.1'
    env.update(W=str(work/'ipa'),PATCHED=str(patched),ROMFS=str(ex/'RomFS'),MSL_IOS=str(ios),
               GFXAPI='nvn',FONT_PY=sys.executable,DM_DISPLAY_NAME=display,DM_BUNDLE_ID=bundle,DM_APP_VERSION=app_version,
               DM_LANG='zh-Hans',DM_SHOW_FPS='1',DM_PSO_GPUS='none',DM_ENTITLEMENTS='',DM_ICON=str(ex/'icon.jpg'),AOC='',
               DM_COPY_ROMFS='NO',DM_XCODE_DERIVED_DATA=str(derived))
    def run(*args): subprocess.run(list(map(str,args)),env=env,check=True)
    run('bash',repo/'dm/ios/tools/build_ipa.sh','--prepare-xcode')
    project=work/'ipa/xcode'; plist=project/'Gen/Info.plist'
    info=plistlib.loads(plist.read_bytes())
    info.update(DMExternalGameData=True,DMExternalDataVersion=1,DMLocalDataManagement=True,
                DMExternalDataIdentity=manifest['identity'],DMExternalRomFSMarker=state['marker'],
                DMShaderCacheManifest=hashlib.sha256(raw).hexdigest(),LSSupportsOpeningDocumentsInPlace=True,UIFileSharingEnabled=True)
    plist.write_bytes(plistlib.dumps(info))
    # Retain the installed regional language choices and other existing defaults.
    config,=project.rglob('launcher.json')
    prior=json.loads((work/'launcher-defaults.json').read_bytes())
    launcher=json.loads(config.read_bytes())
    by_env={r['env']:r for r in prior['settings']}
    for row in launcher['settings']:
        old=by_env.get(row['env'])
        if old and row['kind']==old['kind']:
            row['default']=old['default']
            if row['env']=='DM_LANG':
                row['options']=old['options']
    config.write_text(json.dumps(launcher,ensure_ascii=False))
    run('xcodebuild','-project',project/'DmIOS.xcodeproj','-scheme',display+' ('+title+')',
        '-configuration','Release','-destination','generic/platform=iOS','-derivedDataPath',derived,
        'CODE_SIGNING_ALLOWED=NO','CODE_SIGNING_REQUIRED=NO','CODE_SIGN_IDENTITY=','DM_COPY_GAME_RESOURCES=NO',
        'DM_XCODE_OUTPUT_ROOT='+str(derived),'SYMROOT='+str(derived/'Build/Products'),
        'OBJROOT='+str(derived/'Build/Intermediates.noindex'),'build')
    app='Payload/DmIOS.app/'
    skip=[x for n in ('_CodeSignature','embedded.mobileprovision','romfs','romfs.img','msl','aoc') for x in ('--skip',app+n)]
    run(sys.executable,repo/'dm/ios/tools/pack_ipa.py',out/'game.ipa',*skip,app.rstrip('/')+'='+str(derived/'Build/Products/Release-iphoneos/DmIOS.app'))
    with zipfile.ZipFile(out/'game.ipa') as z:
        info=plistlib.loads(z.read(app+'Info.plist'))
        assert z.testzip() is None and info['DTSDKName']=='iphoneos27.2' and info['CFBundleIdentifier']==bundle
        assert info['DMExternalDataIdentity']==manifest['identity']
    # No build intermediates are needed after the unsigned app and compact pack exist.
    # Large shader caches plus a second plaintext tar exhausted the hosted disk before.
    for temporary in (work/'shader',derived):
        assert temporary.is_relative_to(work) and temporary != work
        shutil.rmtree(temporary)
    print('Output sizes:',{p.name:p.stat().st_size for p in out.iterdir() if p.is_file()},flush=True)
    print('Free disk after build cleanup:',shutil.disk_usage(work).free,flush=True)
    build.PROG.close()

if __name__=='__main__': main(*sys.argv[1:])
