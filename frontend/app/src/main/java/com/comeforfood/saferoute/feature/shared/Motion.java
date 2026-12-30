package com.comeforfood.saferoute.feature.shared;

import android.animation.ValueAnimator;
import android.os.Build;
import androidx.fragment.app.FragmentTransaction;
import com.comeforfood.saferoute.R;

/**
 * Screen motion. Short and quiet: a 16dp rise with a fade for pushed screens, a plain
 * cross-fade between tabs. Honours the system "remove animations" setting, and stays
 * off in JVM tests, where the clock never advances and an exit would never finish.
 */
public final class Motion {
    private Motion() {}

    public static boolean enabled() {
        return ValueAnimator.areAnimatorsEnabled() && !"robolectric".equals(Build.FINGERPRINT);
    }

    /** A screen opened on top of the current one; back reverses it. */
    public static FragmentTransaction push(FragmentTransaction t) {
        return enabled() ? t.setCustomAnimations(R.animator.screen_enter, R.animator.screen_exit,
                R.animator.screen_pop_enter, R.animator.screen_pop_exit) : t;
    }

    /** Switching between top-level tabs. */
    public static FragmentTransaction fade(FragmentTransaction t) {
        return enabled() ? t.setCustomAnimations(R.animator.fade_in, R.animator.fade_out) : t;
    }
}
