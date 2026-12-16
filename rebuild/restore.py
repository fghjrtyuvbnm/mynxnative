from pathlib import Path
import os
import shutil
import sys
import tarfile

sys.path.insert(0,"build-config/scripts")
from ipa_crypto import transform

game=os.environ["BUILD_GAME"]
key=bytes.fromhex(os.environ["BUILD_CIPHER_KEY"])
temp=Path(sys.argv[1])
base=Path("build-config/encrypted-input")/game
for slot in {"botw":("link","shader"),"octopath":("original","current")}.get(game,("original",)):
 parts=sorted((base/slot).rglob("part-*"))
 assert parts,(game,slot)
 cipher=temp/(slot+".enc")
 with cipher.open("wb") as out:
  for p in parts:
   with p.open("rb") as stream:shutil.copyfileobj(stream,out)
 transform(cipher,temp/(slot+".tar.xz"),key,True)
 cipher.unlink()
archive=temp/"meta.tar.xz"
transform(Path("build-config/rebuild/meta")/(game+".enc"),archive,key,True)
with tarfile.open(archive) as tar:tar.extractall(temp/"meta",filter="data")
