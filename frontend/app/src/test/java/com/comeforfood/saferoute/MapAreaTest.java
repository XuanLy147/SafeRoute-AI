package com.comeforfood.saferoute;

import android.location.Location;
import android.os.Looper;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.lifecycle.ViewModelProvider;
import com.comeforfood.saferoute.core.network.ApiClient;
import com.comeforfood.saferoute.core.network.NetworkDataSource;
import com.comeforfood.saferoute.feature.map.Hazard;
import com.comeforfood.saferoute.feature.map.MapFlowFragment;
import com.comeforfood.saferoute.feature.routing.RouteComparison;
import com.comeforfood.saferoute.feature.shared.Area;
import com.comeforfood.saferoute.feature.shared.MapRoutingDataSource;
import com.comeforfood.saferoute.feature.shared.MapRoutingViewModel;
import com.comeforfood.saferoute.feature.shared.Point;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import okhttp3.HttpUrl;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

/** The map asks for what is on screen; "near me" asks for what is near the person. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "w390dp-h844dp-port")
public class MapAreaTest {
    private static final Area DISTRICT_1 = new Area(106.68, 10.76, 106.71, 10.79), CAN_THO = new Area(105.7, 10.0, 105.8, 10.1);
    private final List<Area> asked = new ArrayList<>();
    private final List<MapRoutingDataSource.Callback<List<Hazard>>> answers = new ArrayList<>();
    private SafeRouteApp app;
    private ActivityController<MainActivity> controller;
    private MainActivity activity;
    private MapRoutingViewModel model;

    @Before public void start() {
        app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        app.setDataSource(new MapRoutingDataSource() {
            public Request loadReports(Area area, Callback<List<Hazard>> c) { asked.add(area); answers.add(c); return () -> {}; }
            public Request compare(Point a, Point b, Callback<RouteComparison> c) { return () -> {}; }
        });
        controller = Robolectric.buildActivity(MainActivity.class).setup();
        activity = controller.get(); settle(); activity.openMap(); settle();
        model = new ViewModelProvider(activity).get(MapRoutingViewModel.class);
    }
    @After public void stop() { controller.pause().stop().destroy(); }
    private void settle() {
        shadowOf(Looper.getMainLooper()).idle();
        activity.getSupportFragmentManager().executePendingTransactions();
        shadowOf(Looper.getMainLooper()).idle();
    }
    private void pass(long millis) { shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(millis)); }
    private static Hazard hazard(String id, double latitude) {
        return new Hazard(id, "Ổ gà " + id, "", new Point(latitude, 106.70), Hazard.Type.D40, Hazard.Status.VERIFIED);
    }
    private String text(int id) { return ((TextView) activity.findViewById(id)).getText().toString(); }

    @Test public void requestCarriesTheAreaAndTheLimit() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        server.enqueue(new MockResponse().setHeader("Content-Type", "application/json").setBody("[]"));
        new NetworkDataSource(new ApiClient(app, LocalServer.url(server)).service).loadReports(DISTRICT_1, new MapRoutingDataSource.Callback<List<Hazard>>() {
            public void success(List<Hazard> value) {}
            public void failure(MapRoutingDataSource.Failure error) {}
        });
        HttpUrl url = server.takeRequest().getRequestUrl();
        assertEquals("106.68", url.queryParameter("west"));
        assertEquals("10.76", url.queryParameter("south"));
        assertEquals("106.71", url.queryParameter("east"));
        assertEquals("10.79", url.queryParameter("north"));
        assertEquals("500", url.queryParameter("limit"));
        server.shutdown();
    }
    @Test public void openingTheMapAsksForTheAreaAroundItsStartingPoint() {
        Area first = asked.get(asked.size() - 1);
        assertTrue(first.west < 106.6782 && 106.6782 < first.east && first.south < 10.7554 && 10.7554 < first.north);
    }
    @Test public void movingTheMapAsksOnceAfterTheHandRests() {
        int before = asked.size();
        model.look(CAN_THO, CAN_THO.centre()); pass(300);
        model.look(DISTRICT_1, DISTRICT_1.centre()); pass(399);
        assertEquals("Still moving", before, asked.size());
        pass(2);
        assertEquals(before + 1, asked.size());
        assertSame(DISTRICT_1, asked.get(before));
        model.look(new Area(106.68, 10.76, 106.71, 10.79), DISTRICT_1.centre()); pass(500);
        assertEquals("Nothing moved", before + 1, asked.size());
    }
    @Test public void lateAnswerForTheOldAreaIsDropped() {
        model.look(CAN_THO, CAN_THO.centre()); pass(401);
        int old = answers.size() - 1;
        model.look(DISTRICT_1, DISTRICT_1.centre()); pass(401);
        answers.get(old + 1).success(Collections.singletonList(hazard("new", 10.77))); settle();
        answers.get(old).success(Collections.singletonList(hazard("old", 10.05))); settle();
        assertEquals("new", model.reports().getValue().data.get(0).id);
    }
    @Test public void pointsStayOnTheMapWhileTheNextAreaLoads() {
        answers.get(answers.size() - 1).success(Collections.singletonList(hazard("1", 10.77))); settle();
        model.look(DISTRICT_1, DISTRICT_1.centre()); pass(401);
        assertTrue(model.reports().getValue().loading);
        assertEquals(1, ((LinearLayout) activity.findViewById(R.id.report_list)).getChildCount());
    }
    @Test public void fullAnswerSaysThereMayBeMore() {
        MapRoutingDataSource.Callback<List<Hazard>> answer = answers.get(answers.size() - 1);
        answer.success(Collections.nCopies(499, hazard("1", 10.77))); settle();
        assertFalse(text(R.id.status).contains("Phóng to"));
        model.refreshReports(); settle();
        answers.get(answers.size() - 1).success(Collections.nCopies(500, hazard("1", 10.77))); settle();
        assertTrue(text(R.id.status), text(R.id.status).contains("Phóng to để xem đủ các điểm trong vùng này"));
        assertEquals("50 rows and one line about the rest", 51, ((LinearLayout) activity.findViewById(R.id.report_list)).getChildCount());
    }

    private void nearby() { activity.openFeatureFragment(MapFlowFragment.at("nearby", null)); settle(); }
    @Test public void nearMeAsksForMyPositionAndListsTheClosestFirst() {
        shadowOf(app).grantPermissions(android.Manifest.permission.ACCESS_FINE_LOCATION);
        app.setLocationSource((context, result) -> {
            Location here = new Location("test"); here.setLatitude(10.0); here.setLongitude(106.70); here.setAccuracy(10);
            result.accept(here);
            return new com.google.android.gms.tasks.CancellationTokenSource();
        });
        int before = asked.size();
        nearby();
        Area area = asked.get(before);
        // 5 km to the north and south is 0.045 degree each way.
        assertEquals(9.955, area.south, 0.001);
        assertEquals(10.045, area.north, 0.001);
        answers.get(before).success(Arrays.asList(hazard("far", 10.02), hazard("near", 10.003), hazard("corner", 10.0449)));
        settle();
        LinearLayout list = activity.findViewById(R.id.flowActions);
        assertEquals("near", list.getChildAt(0).getTag());
        assertEquals("far", list.getChildAt(1).getTag());
        assertEquals("corner", list.getChildAt(2).getTag());
        assertTrue(typeLine(list, 0), typeLine(list, 0).contains("Cách 330 m"));
        assertTrue(typeLine(list, 1), typeLine(list, 1).contains("Cách 2,2 km") || typeLine(list, 1).contains("Cách 2.2 km"));
        assertTrue(text(R.id.flowBody), text(R.id.flowBody).contains("trong vòng 5 km"));
        assertEquals("The map keeps its own area", 10.7554, (asked.get(before - 1).south + asked.get(before - 1).north) / 2, 0.001);
    }
    private String typeLine(LinearLayout list, int row) { return ((TextView) list.getChildAt(row).findViewById(R.id.type)).getText().toString(); }

    @Test public void withoutPermissionNearMeUsesTheMiddleOfTheMapAndSaysSo() {
        shadowOf(app).denyPermissions(android.Manifest.permission.ACCESS_FINE_LOCATION, android.Manifest.permission.ACCESS_COARSE_LOCATION);
        // The list hides the lower part: the middle people see is north of the middle of the area.
        model.look(CAN_THO, new Point(10.07, 105.76)); pass(401);
        int before = asked.size();
        nearby();
        org.robolectric.shadows.ShadowActivity.PermissionsRequest request = shadowOf(activity).getLastRequestedPermission();
        assertNotNull(request);
        int[] denied = new int[request.requestedPermissions.length];
        Arrays.fill(denied, android.content.pm.PackageManager.PERMISSION_DENIED);
        activity.onRequestPermissionsResult(request.requestCode, request.requestedPermissions, denied);
        settle();
        Area area = asked.get(before);
        assertEquals(10.07, (area.south + area.north) / 2, 0.0001);
        assertEquals(105.76, (area.west + area.east) / 2, 0.0001);
        answers.get(before).success(Collections.emptyList()); settle();
        assertTrue(text(R.id.flowBody), text(R.id.flowBody).contains(activity.getString(R.string.nearby_from_map)));
        assertEquals(View.VISIBLE, activity.findViewById(R.id.flowBody).getVisibility());
    }
    @Test public void emptyAreaIsNotBlamedOnAFilterNobodySet() {
        answers.get(answers.size() - 1).success(Collections.emptyList()); settle();
        assertEquals("Chưa ai ghi nhận hư hỏng ở khu vực này. Thu nhỏ bản đồ để xem nơi khác.", text(R.id.status));
        ((android.widget.CompoundButton) activity.findViewById(R.id.verified)).setChecked(true); settle();
        assertEquals(activity.getString(R.string.reports_empty), text(R.id.status));
    }
}
