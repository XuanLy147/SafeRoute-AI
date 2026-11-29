package com.comeforfood.saferoute.feature.shared;

import android.animation.ObjectAnimator;
import android.animation.ValueAnimator;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import androidx.annotation.LayoutRes;
import com.comeforfood.saferoute.R;

/**
 * Placeholder shapes shown while content loads, so the layout does not jump when data
 * arrives. A slow opacity pulse instead of a shimmer sweep: calmer, and cheap to draw.
 */
public final class Skeleton {
    private Skeleton() {}

    /** Fills {@code host} with {@code count} copies of {@code layout} and starts the pulse. */
    public static void show(LinearLayout host, @LayoutRes int layout, int count) {
        hide(host);
        LayoutInflater inflater = LayoutInflater.from(host.getContext());
        for (int i = 0; i < count; i++) host.addView(inflater.inflate(layout, host, false));
        host.setContentDescription(host.getContext().getString(R.string.loading_content));
        host.setVisibility(View.VISIBLE);
        if (!Motion.enabled()) return;
        ObjectAnimator pulse = ObjectAnimator.ofFloat(host, View.ALPHA, 1f, 0.45f);
        pulse.setDuration(900);
        pulse.setRepeatMode(ValueAnimator.REVERSE);
        pulse.setRepeatCount(ValueAnimator.INFINITE);
        host.setTag(R.id.skeleton_pulse, pulse);
        pulse.start();
    }

    public static void hide(ViewGroup host) {
        Object pulse = host.getTag(R.id.skeleton_pulse);
        if (pulse instanceof ValueAnimator) ((ValueAnimator) pulse).cancel();
        host.setTag(R.id.skeleton_pulse, null);
        host.setAlpha(1f);
        host.removeAllViews();
        host.setVisibility(View.GONE);
    }
}
