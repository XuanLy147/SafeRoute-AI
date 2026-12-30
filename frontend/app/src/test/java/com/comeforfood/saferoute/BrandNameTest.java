package com.comeforfood.saferoute;

import android.content.res.Resources;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

/** The app is shown as Saro; SafeRoute stays only in code, packages and the API. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public class BrandNameTest {
    private final Resources resources = RuntimeEnvironment.getApplication().getResources();

    @Test public void launcherAndWelcomeShareTheNameAndSlogan() {
        assertEquals("Saro", resources.getString(R.string.app_name));
        assertEquals("Saro", resources.getString(R.string.brand_wordmark));
        assertEquals("Cùng bạn đi đường an toàn", resources.getString(R.string.slogan_text));
    }

    @Test public void noTextShownToPeopleKeepsTheOldName() throws Exception {
        List<String> old = new ArrayList<>();
        for (Field field : R.string.class.getFields())
            if (resources.getText(field.getInt(null)).toString().contains("SafeRoute")) old.add(field.getName());
        assertTrue("Old name still shown in: " + old, old.isEmpty());
    }
}
