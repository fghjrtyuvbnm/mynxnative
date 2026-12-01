"""Check that editor input stays out of the guest and uses the live geometry."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
pad = (root / "DmGamepad.m").read_text(encoding="utf-8")
menu = (root / "GameMenu.swift").read_text(encoding="utf-8")
assert "dm_pad_edit_begin()" in menu, "The in-game menu must open the layout editor"
begin = pad.split("- (void)touchesBegan:", 1)[1].split("- (void)touchesMoved:", 1)[0]
assert begin.index("if (_editBar)") < begin.index("[self gameBegin:t]")
assert "[self editableCenter:" in pad and "[self controlScale:" in pad
assert "DmPadEdit.1." in pad
assert "didConnect" not in menu
editor = (root / "PadEditorMethods.inc").read_text(encoding="utf-8")
handler = editor.split("- (void)editButton:", 1)[1]
assert "else [self editResizeAll:factor];" in handler, "With no selection, the zoom buttons must resize the whole layout"
print("Editor menu, touch isolation and shared geometry are wired")
