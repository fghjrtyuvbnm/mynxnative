// DmGamepad's editor uses the same point and radius as normal rendering and input.
- (BOOL)canEditPad {
    return !_tap && !_padOff;
}

- (NSString *)editorKey {
    return !_editSaved[@"DmPadEdit.1.3D"] && _editSaved[@"DmPadEdit.1.2D"] ? @"DmPadEdit.1.2D" : @"DmPadEdit.1.3D";
}

- (DmPadEditEntry)editEntry:(int)control {
    NSString *key = [@(control) stringValue];
    NSDictionary *saved = _editBar ? _editDraft : _editSaved[self.editorKey];
    id value = saved[key];
    if (![value isKindOfClass:NSArray.class] || [value count] != 3) return (DmPadEditEntry){0, 0, 0};
    for (id item in value) if (![item isKindOfClass:NSNumber.class]) return (DmPadEditEntry){0, 0, 0};
    NSArray <NSNumber *> *numbers = value;
    DmPadEditEntry entry = {numbers[0].doubleValue, numbers[1].doubleValue, numbers[2].doubleValue};
    return dm_pad_edit_valid(entry) ? entry : (DmPadEditEntry){0, 0, 0};
}

- (CGFloat)controlScale:(int)control {
    if (_tap) return 1;
    double scale = [self editEntry:control].scale;
    return scale > 0 ? scale : 1;
}

- (CGPoint)editableCenter:(int)control fallback:(CGPoint)fallback margin:(CGFloat)margin {
    if (_tap) return fallback;
    DmPadEditEntry entry = [self editEntry:control];
    CGRect s = self.safe;
    if (entry.scale <= 0 || CGRectIsEmpty(s)) return fallback;
    double m = margin * entry.scale;
    double x = dm_pad_edit_axis(entry.x * s.size.width, s.size.width, m, 0);
    double y = dm_pad_edit_axis(entry.y * s.size.height, s.size.height, m, 0);
    return CGPointMake(CGRectGetMinX(s) + x * s.size.width, CGRectGetMinY(s) + y * s.size.height);
}

- (BOOL)showsRightStick {
    return !_tap && self.rightStickOn && (_editBar || [self editEntry:E_RIGHT].scale > 0);
}

- (CGPoint)rightStickHome {
    CGRect s = self.safe;
    CGPoint base = CGPointMake(CGRectGetMaxX(s) - 195 * self.u, CGRectGetMaxY(s) - 192 * self.u);
    return [self editableCenter:E_RIGHT fallback:base margin:K_RSTICK_R * self.u];
}

- (CGFloat)editorBaseRadius:(int)control {
    if (control == E_LEFT) return K_STICK_R * self.u;
    if (control == E_RIGHT) return K_RSTICK_R * self.u;
    if (control == E_DPAD) return K_DPAD_R * self.u;
    if (control <= B_Y) return self.faceR;
    if (isDrop(control)) return [self dropR:control] * K_DROP_TIP;
    if (isClick(control)) return self.clickR;
    return K_PILL_W * self.u / 2;
}

- (CGPoint)editorCenter:(int)control {
    if (control == E_LEFT) return [self stickCentre:0];
    if (control == E_RIGHT) return self.rightStickHome;
    if (control == E_DPAD) return self.dpadCenter;
    if (control <= B_Y) return [self facePos:control];
    if (isDrop(control)) return [self dropCenter:control];
    if (isClick(control)) return [self clickCenter:control];
    CGRect r = [self pillRect:control];
    return CGPointMake(CGRectGetMidX(r), CGRectGetMidY(r));
}

- (BOOL)canEditControl:(int)control {
    if (control >= B_LEFT && control < B_N) return NO; // D-pad arms move together
    if (control == E_LEFT) return self.leftStickOn;
    if (control == E_DPAD) return self.dpadOn;
    if (control == E_RIGHT) return self.rightStickOn;
    if (control == B_LS || control == B_RS) return self.stickClicksOn;
    return YES;
}

- (int)editorHit:(CGPoint)point {
    int result = -1;
    CGFloat best = CGFLOAT_MAX;
    for (int i = 0; i <= E_RIGHT; i++) {
        if (![self canEditControl:i]) continue;
        CGFloat d = dist(point, [self editorCenter:i]);
        CGFloat r = [self editorBaseRadius:i] * [self controlScale:i];
        if (d <= MAX(22, r) && d < best) { best = d; result = i; }
    }
    return result;
}

- (void)editPlace:(CGPoint)point control:(int)control scale:(CGFloat)scale snap:(BOOL)snap {
    CGRect s = self.safe;
    if (control < 0 || CGRectIsEmpty(s)) return;
    scale = dm_pad_edit_clamp(scale, 0.5, 1.8);
    CGFloat margin = [self editorBaseRadius:control] * scale;
    double x = dm_pad_edit_axis(point.x - CGRectGetMinX(s), s.size.width, margin, snap);
    double y = dm_pad_edit_axis(point.y - CGRectGetMinY(s), s.size.height, margin, snap);
    _editDraft[[@(control) stringValue]] = @[@(x), @(y), @(scale)];
    [self setNeedsLayout];
}

- (void)editResize:(CGFloat)scale {
    if (_editSelected >= 0) [self editPlace:[self editorCenter:_editSelected] control:_editSelected scale:scale snap:NO];
}

- (void)editResizeAll:(CGFloat)factor {
    CGFloat smallest = CGFLOAT_MAX, largest = 0;
    for (int i = 0; i <= E_RIGHT; i++) {
        if (![self canEditControl:i]) continue;
        CGFloat scale = [self controlScale:i];
        smallest = MIN(smallest, scale);
        largest = MAX(largest, scale);
    }
    factor = dm_pad_edit_group_factor(factor, smallest, largest);
    if (factor == 1) return;
    for (int i = 0; i <= E_RIGHT; i++) {
        if (![self canEditControl:i]) continue;
        [self editPlace:[self editorCenter:i] control:i scale:[self controlScale:i] * factor snap:NO];
    }
}

- (void)editPinched:(UIPinchGestureRecognizer *)pinch {
    if ((pinch.state == UIGestureRecognizerStateEnded || pinch.state == UIGestureRecognizerStateCancelled) &&
        _editFinger && _editSelected >= 0) {
        CGPoint point = [_editFinger locationInView:self];
        CGPoint center = [self editorCenter:_editSelected];
        _editOffset = CGPointMake(center.x - point.x, center.y - point.y);
    }
    if (pinch.state == UIGestureRecognizerStateBegan && _editSelected < 0)
        _editSelected = [self editorHit:[pinch locationInView:self]];
    if (pinch.state != UIGestureRecognizerStateBegan && pinch.state != UIGestureRecognizerStateChanged) return;
    if (_editSelected >= 0) [self editResize:[self controlScale:_editSelected] * pinch.scale];
    pinch.scale = 1;
}

- (void)finishPadEdit:(BOOL)save {
    if (!_editBar) return;
    if (save) {
        NSUserDefaults *prefs = NSUserDefaults.standardUserDefaults;
        NSString *key = self.editorKey;
        NSDictionary *saved = [_editDraft copy];
        _editSaved[key] = saved;
        [prefs setObject:saved forKey:key];
        [prefs setBool:_editSnap forKey:@"DmPadEdit.1.Snap"];
    }
    [self removeGestureRecognizer:_editPinch];
    _editPinch = nil;
    [_editBar removeFromSuperview];
    _editBar = nil;
    _editDraft = nil;
    _editFinger = nil;
    _menu.hidden = NO;
    [self reset];
    [self setNeedsLayout];
}

- (void)beginPadEdit {
    if (_editBar || ![self canEditPad]) return;
    [self reset];
    _editSelected = -1;
    _editDraft = [_editSaved[self.editorKey] mutableCopy] ?: [NSMutableDictionary dictionary];
    _editSnap = [NSUserDefaults.standardUserDefaults boolForKey:@"DmPadEdit.1.Snap"];
    _editBar = [[UIStackView alloc] initWithFrame:CGRectZero];
    _editBar.axis = UILayoutConstraintAxisHorizontal;
    _editBar.distribution = UIStackViewDistributionFillEqually;
    _editBar.spacing = 2;
    _editBar.backgroundColor = [UIColor colorWithWhite:0.12 alpha:0.94];
    _editBar.layer.cornerRadius = 10;
    NSArray <NSString *> *titles = @[@"−", @"+", @"Grid", @"Reset", @"Cancel", @"Save"];
    __weak DmGamepad *weakSelf = self;
    for (NSUInteger i = 0; i < titles.count; i++) {
        UIButton *button = [UIButton buttonWithType:UIButtonTypeSystem];
        [button setTitle:titles[i] forState:UIControlStateNormal];
        button.accessibilityLabel = i == 0 ? @"Shrink controls" : i == 1 ? @"Enlarge controls" : titles[i];
        if (i == 2) button.accessibilityValue = _editSnap ? @"On" : @"Off";
        __weak UIButton *weakButton = button;
        [button addAction:[UIAction actionWithHandler:^(UIAction *action) {
            (void)action;
            DmGamepad *view = weakSelf;
            if (view) [view editButton:i sender:weakButton];
        }] forControlEvents:UIControlEventTouchUpInside];
        [_editBar addArrangedSubview:button];
    }
    [self addSubview:_editBar];
    _editPinch = [[UIPinchGestureRecognizer alloc] initWithTarget:self action:@selector(editPinched:)];
    _editPinch.cancelsTouchesInView = NO;
    [self addGestureRecognizer:_editPinch];
    _menu.hidden = YES;
    [self setNeedsLayout];
}

- (void)layoutEditGuide {
    if (!_editBar) { _editGuide.hidden = YES; return; }
    CGRect s = self.safe;
    CGFloat width = MIN(480, MAX(0, s.size.width - 12));
    // Keep the original Plus and Minus controls above the editor buttons.
    _editBar.frame = CGRectMake(CGRectGetMidX(s) - width / 2, CGRectGetMinY(s) + MIN(56, s.size.height / 4), width, 44);
    if (!_editGuide) {
        _editGuide = [CAShapeLayer layer];
        _editGuide.fillColor = nil;
        _editGuide.strokeColor = [UIColor.systemTealColor colorWithAlphaComponent:0.5].CGColor;
        _editGuide.lineWidth = 1;
        [_controls addSublayer:_editGuide];
    }
    _editGuide.hidden = NO;
    _editGuide.frame = self.bounds;
    CGMutablePathRef path = CGPathCreateMutable();
    if (_editSnap && !CGRectIsEmpty(s)) {
        for (CGFloat x = CGRectGetMinX(s) + 16; x < CGRectGetMaxX(s); x += 16) {
            CGPathMoveToPoint(path, NULL, x, CGRectGetMinY(s));
            CGPathAddLineToPoint(path, NULL, x, CGRectGetMaxY(s));
        }
        for (CGFloat y = CGRectGetMinY(s) + 16; y < CGRectGetMaxY(s); y += 16) {
            CGPathMoveToPoint(path, NULL, CGRectGetMinX(s), y);
            CGPathAddLineToPoint(path, NULL, CGRectGetMaxX(s), y);
        }
    }
    if (_editSelected >= 0) {
        CGPoint c = [self editorCenter:_editSelected];
        CGFloat r = [self editorBaseRadius:_editSelected] * [self controlScale:_editSelected] + 5;
        CGPathAddEllipseInRect(path, NULL, CGRectMake(c.x-r, c.y-r, 2*r, 2*r));
    }
    _editGuide.path = path;
    CGPathRelease(path);
}

- (void)editButton:(NSUInteger)button sender:(UIButton *)sender {
    if (button <= 1) {
        CGFloat factor = button == 0 ? 0.9 : 1.1;
        if (_editSelected >= 0) [self editResize:[self controlScale:_editSelected] * factor];
        else [self editResizeAll:factor];
    } else if (button == 2) {
        _editSnap = !_editSnap;
        sender.accessibilityValue = _editSnap ? @"On" : @"Off";
        [self setNeedsLayout];
    } else if (button == 3) {
        [_editDraft removeAllObjects];
        _editSelected = -1;
        [self setNeedsLayout];
    } else {
        [self finishPadEdit:button == 5];
    }
}

