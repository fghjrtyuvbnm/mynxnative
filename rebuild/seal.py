from pathlib import Path
import os
import sys
import tarfile

sys.path.insert(0,"build-config/scripts")
from ipa_crypto import transform

temp=Path(sys.argv[1])
key=bytes.fromhex(os.environ["BUILD_CIPHER_KEY"])
sealed=temp/"sealed"
sealed.mkdir(exist_ok=True)
output=temp/"output"
ipa=output/"game.ipa"
for name in ("game-data.json","shaders.pack","game.ipa"):
 source=output/name
 if source.is_file() and ipa.is_file():
  transform(source,sealed/(name+".enc"),key)
logs=temp/"game/logs"
if logs.is_dir():
 archive=temp/"diagnostics.tar"
 with tarfile.open(archive,"w") as tar:tar.add(logs,"logs")
 transform(archive,sealed/"diagnostics.enc",key)
