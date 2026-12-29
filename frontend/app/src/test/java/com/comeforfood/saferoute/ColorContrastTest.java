package com.comeforfood.saferoute;

import android.content.Context;
import androidx.core.graphics.ColorUtils;
import java.util.ArrayList;
import java.util.List;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import static org.junit.Assert.assertTrue;

/**
 * WCAG 2.1 contrast for the colour pairs the layouts actually use, in light and dark.
 * Text needs 4.5:1; status dots, markers and outlines that carry meaning need 3:1.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public class ColorContrastTest {
    private static final int[][] TEXT = {
        {R.color.ink, R.color.surface}, {R.color.ink, R.color.surface_dim}, {R.color.ink, R.color.input_surface},
        {R.color.muted, R.color.surface}, {R.color.muted, R.color.surface_dim}, {R.color.muted, R.color.input_surface},
        {R.color.primary, R.color.surface}, {R.color.primary, R.color.input_surface},
        {R.color.on_primary, R.color.primary},
        {R.color.on_primary_container, R.color.primary_container},
        {R.color.on_accent_container, R.color.accent_container},
        {R.color.on_info, R.color.info},
        {R.color.verified, R.color.verified_container}, {R.color.verified, R.color.surface},
        {R.color.warning, R.color.pending_container},
        {R.color.error, R.color.rejected_container}, {R.color.error, R.color.surface},
        {R.color.ink, R.color.background}, {R.color.muted, R.color.background}, {R.color.primary, R.color.background},
        {R.color.on_sign, R.color.sign}, {R.color.on_sign_muted, R.color.sign}, {R.color.on_sign, R.color.road_on_sign},
        {R.color.on_sign_yellow, R.color.sign_yellow},
    };
    private static final int[][] GRAPHIC = {
        {R.color.severity_low, R.color.surface}, {R.color.severity_medium, R.color.surface},
        {R.color.severity_high, R.color.surface}, {R.color.accent, R.color.surface},
        {R.color.primary, R.color.primary_container},
        // The red border carries the warning sign on the page, on cards and on tiles.
        {R.color.sign_red, R.color.on_sign}, {R.color.on_sign, R.color.road},
    };

    @Test public void lightTheme() { check(); }

    @Test @Config(qualifiers = "night") public void darkTheme() { check(); }

    private void check() {
        Context context = RuntimeEnvironment.getApplication();
        List<String> failures = new ArrayList<>();
        verify(context, TEXT, 4.5, failures);
        verify(context, GRAPHIC, 3.0, failures);
        assertTrue("Low contrast:\n" + String.join("\n", failures), failures.isEmpty());
    }

    private static void verify(Context context, int[][] pairs, double minimum, List<String> failures) {
        for (int[] pair : pairs) {
            int fg = context.getColor(pair[0]), bg = context.getColor(pair[1]);
            double ratio = ColorUtils.calculateContrast(fg, bg);
            if (ratio < minimum)
                failures.add(String.format(java.util.Locale.US, "%s on %s = %.2f (needs %.1f)",
                        context.getResources().getResourceEntryName(pair[0]),
                        context.getResources().getResourceEntryName(pair[1]), ratio, minimum));
        }
    }
}
