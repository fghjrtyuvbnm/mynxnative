#pragma once
#include <math.h>

typedef struct { double x, y, scale; } DmPadEditEntry;

static inline double dm_pad_edit_clamp(double value, double low, double high) {
    return fmin(fmax(value, low), high);
}

// Use the same factor for every control, even when one is already near a limit.
static inline double dm_pad_edit_group_factor(double requested, double smallest, double largest) {
    return dm_pad_edit_clamp(requested, 0.5 / smallest, 1.8 / largest);
}

static inline int dm_pad_edit_valid(DmPadEditEntry entry) {
    return isfinite(entry.x) && isfinite(entry.y) && isfinite(entry.scale) &&
           entry.x >= 0 && entry.x <= 1 && entry.y >= 0 && entry.y <= 1 &&
           entry.scale >= 0.5 && entry.scale <= 1.8;
}

static inline double dm_pad_edit_axis(double value, double length, double margin, int snap) {
    if (length <= 0) return 0.5;
    margin = fmin(margin, length / 2.0);
    if (snap) value = round(value / 16.0) * 16.0;
    return dm_pad_edit_clamp(value, margin, length - margin) / length;
}
