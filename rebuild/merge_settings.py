from pathlib import Path
import sys

root=Path(sys.argv[1])
settings=Path("dm/games/settings.tsv")
text=settings.read_text()
names={line.partition("\t")[0] for line in text.splitlines()}
extras={"DM_PAD_SWAP_FACE","DM_PICTURE_FIT","DM_PHONE_MOTION"}
rows=[line for line in (root/"retained-settings.tsv").read_text().splitlines()
      if line.partition("\t")[0] in extras-names]
with settings.open("a",encoding="utf-8") as out:
 for row in rows:out.write(row+"\n")
from pathlib import Path

pad=Path("dm/host/pad_apple.h")
text=pad.read_text()
marker="    if (!dm_pad_labelled(g.controller) && !dm_pad_letters())"
assert text.count(marker)==1
text=text.replace('#include <stdint.h>','#include <stdint.h>\n#include <stdlib.h>\n#include <TargetConditionals.h>',1)
text=text.replace(marker,"""    int swap = 0;
#if TARGET_OS_IOS
    const char *value = getenv("DM_PAD_SWAP_FACE");
    swap = value && value[0] == '1' && value[1] == '\\0';
#endif
    if ((!dm_pad_labelled(g.controller) && !dm_pad_letters()) != swap)""",1)
pad.write_text(text)
