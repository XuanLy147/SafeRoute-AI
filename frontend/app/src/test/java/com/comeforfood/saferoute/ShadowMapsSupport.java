package com.comeforfood.saferoute;
import android.content.Context;
import org.robolectric.annotation.Implementation;
import org.robolectric.annotation.Implements;
import com.comeforfood.saferoute.feature.shared.MapsSupport;
/** JVM cannot load Android OpenGL native binaries. Device tests cover map rendering. */
@Implements(MapsSupport.class)
public class ShadowMapsSupport {
 @Implementation public static boolean configured(Context context) { return false; }
}
