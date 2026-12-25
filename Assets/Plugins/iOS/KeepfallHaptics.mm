#import <UIKit/UIKit.h>

static UIImpactFeedbackGenerator *impacts[3];
static UINotificationFeedbackGenerator *notice;

extern "C" void KeepfallHapticsPrepare()
{
    if (notice != nil) return;
    impacts[0] = [[UIImpactFeedbackGenerator alloc] initWithStyle:UIImpactFeedbackStyleLight];
    impacts[1] = [[UIImpactFeedbackGenerator alloc] initWithStyle:UIImpactFeedbackStyleMedium];
    impacts[2] = [[UIImpactFeedbackGenerator alloc] initWithStyle:UIImpactFeedbackStyleHeavy];
    notice = [[UINotificationFeedbackGenerator alloc] init];
}

// 0 light, 1 medium, 2 heavy, 3 success
extern "C" void KeepfallHaptic(int kind)
{
    KeepfallHapticsPrepare();
    if (kind == 3) { [notice notificationOccurred:UINotificationFeedbackTypeSuccess]; [notice prepare]; }
    else if (kind >= 0 && kind < 3) { [impacts[kind] impactOccurred]; [impacts[kind] prepare]; }
}
