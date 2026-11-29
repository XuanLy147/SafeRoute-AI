package com.comeforfood.saferoute.feature.shared;

import android.os.Build;
import android.view.HapticFeedbackConstants;
import android.view.View;

/** Feedback for completed or refused actions only; never on ordinary taps. */
public final class Haptics {
    private Haptics() {}

    public static void confirm(View view) {
        if (view == null) return;
        view.performHapticFeedback(Build.VERSION.SDK_INT >= 30
                ? HapticFeedbackConstants.CONFIRM : HapticFeedbackConstants.CONTEXT_CLICK);
    }

    public static void reject(View view) {
        if (view == null) return;
        view.performHapticFeedback(Build.VERSION.SDK_INT >= 30
                ? HapticFeedbackConstants.REJECT : HapticFeedbackConstants.LONG_PRESS);
    }
}
