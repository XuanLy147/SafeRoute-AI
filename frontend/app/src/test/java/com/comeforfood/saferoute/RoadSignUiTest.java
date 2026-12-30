package com.comeforfood.saferoute;

import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.TextView;
import androidx.lifecycle.ViewModelProvider;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.feature.map.HazardSign;
import com.comeforfood.saferoute.feature.routing.Route;
import com.comeforfood.saferoute.feature.routing.RouteComparison;
import com.comeforfood.saferoute.feature.shared.MapRoutingViewModel;
import com.comeforfood.saferoute.feature.shared.Point;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.annotation.LooperMode;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

/** Rules behind the road-sign interface: who fetches photos, and when a route may be called better. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "w393dp-h852dp-port-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
public class RoadSignUiTest {
    private ActivityController<MainActivity> controller;
    private MainActivity activity;
    private MockWebServer server;
    private SafeRouteApp app;

    @Before public void launch() throws Exception {
        app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        server = SampleBackend.install(app);
        new SessionManager(app).clearSession();
        controller = Robolectric.buildActivity(MainActivity.class).setup();
        activity = controller.get();
        settle();
    }

    @After public void finish() throws Exception {
        new SessionManager(activity).clearSession();
        controller.pause().stop().destroy();
        server.shutdown();
    }

    private void settle() throws InterruptedException {
        for (int i = 0; i < 25; i++) {
            shadowOf(Looper.getMainLooper()).idle();
            activity.getSupportFragmentManager().executePendingTransactions();
            Thread.sleep(10);
        }
        shadowOf(Looper.getMainLooper()).idle();
    }

    private int photoRequests() throws InterruptedException {
        int count = 0;
        for (RecordedRequest r; (r = server.takeRequest(1, TimeUnit.MILLISECONDS)) != null; )
            if (r.getPath().startsWith("/api/v1/images/")) count++;
        return count;
    }

    private ImageView thumb(int row) {
        return ((ViewGroup) activity.findViewById(R.id.report_list)).getChildAt(row).findViewById(R.id.thumb);
    }

    @Test public void guestsSeeTheSignAndNoPhotoIsRequested() throws Exception {
        activity.openMap();
        settle();
        assertTrue(thumb(0).getDrawable() instanceof HazardSign);
        assertEquals(0, photoRequests());
    }

    @Test public void signedInUsersSeePhotosAndTheSignWhereThereIsNone() throws Exception {
        new SessionManager(activity).saveSession("test-token", "an.nguyen@example.com", "USER", "An");
        settle();
        activity.openMap();
        settle();
        assertFalse(thumb(0).getDrawable() instanceof HazardSign);
        assertTrue("report 9 has no photo", thumb(2).getDrawable() instanceof HazardSign);
        assertTrue(photoRequests() > 0);
    }

    /** The sheet is a window of its own: with the list folded away, nothing fetched its photo. */
    @Test public void previewShowsThePhotoEvenWhenTheListIsFolded() throws Exception {
        new SessionManager(activity).saveSession("test-token", "an.nguyen@example.com", "USER", "An");
        settle();
        activity.openMap();
        activity.getSupportFragmentManager().executePendingTransactions();
        activity.findViewById(R.id.hazardPanelToggle).performClick();
        settle();
        assertEquals("Folded rows fetch nothing", 0, photoRequests());
        ((ViewGroup) activity.findViewById(R.id.report_list)).getChildAt(0).performClick();
        settle();
        ImageView photo = org.robolectric.shadows.ShadowDialog.getLatestDialog().findViewById(R.id.previewPhoto);
        assertFalse(photo.getDrawable() instanceof HazardSign);
    }

    private String tag(double recommendedRisk, double otherRisk) throws Exception {
        List<Point> path = Arrays.asList(new Point(10.76, 106.66), new Point(10.77, 106.70));
        app.setDataSource(RouteFixtures.source(new RouteComparison(Arrays.asList(
            new Route("a", "A", 600, 4000, recommendedRisk, 0, 0, "", path),
            new Route("b", "B", 500, 3900, otherRisk, 0, 0, "", path)), "a", "", "SAFETY_LOWEST_RISK")));
        activity.openMap();
        MapRoutingViewModel model = new ViewModelProvider(activity).get(MapRoutingViewModel.class);
        model.selectEndpoint(true, "A", path.get(0));
        model.selectEndpoint(false, "B", path.get(1));
        model.compare();
        activity.openResults();
        settle();
        View card = ((ViewGroup) activity.findViewById(R.id.route_list)).getChildAt(0);
        return ((TextView) card.findViewById(R.id.recommended)).getText().toString();
    }

    @Test public void fewerHazardsIsOnlySaidWhenItIsTrue() throws Exception {
        assertEquals(activity.getString(R.string.route_recommended_least), tag(1, 2));
        assertEquals(activity.getString(R.string.route_recommended_risk), tag(1, 1));
    }
}
