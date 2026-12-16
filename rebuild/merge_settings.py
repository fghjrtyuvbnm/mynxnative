from pathlib import Path
import sys

root=Path(sys.argv[1])
settings=Path("dm/games/settings.tsv")
text=settings.read_text()
names={line.partition("\t")[0] for line in text.splitlines()}
extras={"DM_PAD_SWAP_FACE","DM_PICTURE_FIT","DM_SCREEN_ASPECT","DM_PHONE_MOTION"}
rows=[line for line in (root/"retained-settings.tsv").read_text().splitlines()
      if line.partition("\t")[0] in extras-names]
with settings.open("a",encoding="utf-8") as out:
 for row in rows:out.write(row+"\n")
