"""Apply the same upstream stub verified against this exact guest module."""
import hashlib
import json
from pathlib import Path
import sys

def patch_model(patched_dir, recipe_path):
    recipe=json.loads(recipe_path.read_bytes())
    patched=patched_dir/'main.patched.bin'
    cuts=patched_dir/'main.cuts.tsv'
    assert '# BUILD_ID\t'+recipe['build'] in (patched_dir/'main.fixups.tsv').read_text()
    result=bytearray(patched.read_bytes())
    offset=recipe['offset']
    old=bytes.fromhex(recipe['old'])
    branch=bytes.fromhex(recipe['new'])
    stub=bytes.fromhex(recipe['stub'])
    assert hashlib.sha256(result).hexdigest()==recipe['preimage']
    assert result[offset:offset+len(old)]==old and len(branch)==len(old)==4
    assert len(result)==recipe['stub_at'] and len(stub)==60
    result[offset:offset+4]=branch
    result.extend(stub)
    assert hashlib.sha256(result).hexdigest()==recipe['postimage']
    patched.write_bytes(result)
    with cuts.open('a',encoding='utf-8') as stream:
        stream.write(f"{offset:#x}\t{recipe['old']}\t{recipe['new']}\t{recipe['description']}\n")

if __name__=='__main__':
    patch_model(*map(Path,sys.argv[1:]))
