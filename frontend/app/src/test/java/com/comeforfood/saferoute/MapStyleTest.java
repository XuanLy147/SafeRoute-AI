package com.comeforfood.saferoute;

import com.comeforfood.saferoute.feature.shared.MapsSupport;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import static org.junit.Assert.assertEquals;

/** The map follows night mode with OpenFreeMap's free styles (no key, zero cost). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public class MapStyleTest {
    @Test public void dayUsesLibertyStyle() {
        assertEquals("https://tiles.openfreemap.org/styles/liberty", MapsSupport.styleUrl(RuntimeEnvironment.getApplication()));
    }

    @Test @Config(qualifiers = "night") public void nightUsesDarkStyle() {
        assertEquals("https://tiles.openfreemap.org/styles/dark", MapsSupport.styleUrl(RuntimeEnvironment.getApplication()));
    }
}
