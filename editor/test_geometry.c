#include "PadEditorGeometry.h"
#include <assert.h>

int main(void) {
    DmPadEditEntry saved = {0.25, 0.75, 1.2};
    assert(dm_pad_edit_valid(saved));
    DmPadEditEntry draft = saved;
    draft.x = dm_pad_edit_axis(53, 320, 20, 1);
    assert(draft.x == 48.0 / 320 && saved.x == 0.25);
    draft.y = dm_pad_edit_axis(860, 720, 45, 0);
    assert(draft.y == 675.0 / 720);
    saved = draft;
    assert(dm_pad_edit_valid(saved));
    assert(dm_pad_edit_axis(saved.y * 240, 240, 45, 0) == 195.0 / 240);
    assert(dm_pad_edit_axis(5, 32, 45, 0) == 0.5);
    assert(!dm_pad_edit_valid((DmPadEditEntry){0.25, NAN, 1}));
    assert(!dm_pad_edit_valid((DmPadEditEntry){0.25, 0.75, 0.1}));
    return 0;
}
