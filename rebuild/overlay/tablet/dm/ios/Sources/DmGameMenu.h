// The in-game menu: GameMenu.swift builds it, the gamepad's menu button at the top centre opens it (DmGamepad.m). It holds the controller layout and the launcher
// settings the running game takes at once (front_ios.m dm_setting_live); the other settings stay on the settings screen before the game starts.
#pragma once
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif
void *dm_game_menu(void);   // GameMenu.swift: a retained UIMenu, rebuilt each time it opens
int dm_pad_layout(void);   // DmGamepad.m: 0 = 2D, 1 = 3D, 2 = Tap (DM_GAME_PAD_LAYOUT's numbers)
bool dm_pad_layout_offered(int layout);   // Tap only in handheld mode
bool dm_pad_has_botw_layouts(void);
bool dm_pad_edit_available(void);
void dm_pad_edit_begin(void);
void dm_pad_layout_set(int layout);   // releases every touch first, and is saved for the next start
void dm_gamepad_touch_feedback(bool on);   // DM_TOUCH_HAPTICS
void front_ios_quit(void);
bool dm_setting_live(const char *env, const char *value);   // front_ios.m: value NULL asks whether the running game takes env at once; otherwise applies it
#ifdef __cplusplus
}
#endif

#ifdef __OBJC__
#import <UIKit/UIKit.h>
UIView * _Nonnull dm_tablet_pad_preview(void);
void dm_tablet_pad_preview_update(UIView * _Nonnull view, double size, double lift);
#endif
