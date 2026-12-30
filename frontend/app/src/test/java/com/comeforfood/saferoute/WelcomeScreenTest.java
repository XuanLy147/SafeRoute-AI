package com.comeforfood.saferoute;

import android.graphics.Rect;
import android.os.Looper;
import android.view.View;
import com.comeforfood.saferoute.feature.auth.WelcomeFragment;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

/** The scene gives way on short screens, so the only button is always visible without scrolling. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
public class WelcomeScreenTest {
    @Test @Config(qualifiers = "w360dp-h640dp-port-xhdpi")
    public void startButtonFitsOnASmallPhone() { assertStartVisible(); }

    @Test @Config(qualifiers = "w852dp-h393dp-land-xxhdpi")
    public void startButtonFitsInLandscape() { assertStartVisible(); }

    private void assertStartVisible() {
        ActivityController<MainActivity> controller = Robolectric.buildActivity(MainActivity.class).setup();
        MainActivity activity = controller.get();
        activity.openFeatureFragment(new WelcomeFragment());
        shadowOf(Looper.getMainLooper()).idle();
        activity.getSupportFragmentManager().executePendingTransactions();
        shadowOf(Looper.getMainLooper()).idle();
        View start = activity.findViewById(R.id.btnStart);
        Rect visible = new Rect();
        assertTrue("Start button is off screen", start.getGlobalVisibleRect(visible));
        assertEquals("Start button is cut off", start.getHeight(), visible.height());
        controller.pause().stop().destroy();
    }
}
