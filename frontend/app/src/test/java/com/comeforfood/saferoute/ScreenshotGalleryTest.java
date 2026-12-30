package com.comeforfood.saferoute;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.os.Looper;
import android.view.View;
import androidx.fragment.app.Fragment;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.feature.auth.LoginFragment;
import com.comeforfood.saferoute.feature.auth.RegisterFragment;
import com.comeforfood.saferoute.feature.auth.WelcomeFragment;
import com.comeforfood.saferoute.feature.profile.ProfileFragment;
import com.comeforfood.saferoute.feature.report.ReportWizardFragment;
import com.comeforfood.saferoute.feature.reports.MyReportsFragment;
import com.comeforfood.saferoute.feature.reports.ReportDetailFragment;
import com.comeforfood.saferoute.feature.routing.RouteSearchFragment;
import java.io.File;
import java.io.FileOutputStream;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.After;
import org.junit.Assume;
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
import static org.robolectric.Shadows.shadowOf;

/**
 * Design review gallery: renders the main screens with sample data to PNG.
 * Run: gradlew :app:testDebugUnitTest -Pscreenshots --tests "*ScreenshotGalleryTest*"
 * Output: app/build/screenshots/. Skipped unless -Pscreenshots is given.
 * The map canvas itself needs OpenGL and is blank here; overlays still render.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "w393dp-h852dp-port-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@LooperMode(LooperMode.Mode.PAUSED)
public class ScreenshotGalleryTest {
    private ActivityController<MainActivity> controller;
    private MainActivity activity;
    private MockWebServer server;
    private File out;

    @Before public void launch() throws Exception {
        Assume.assumeTrue("Run with -Pscreenshots", Boolean.getBoolean("saferoute.screenshots"));
        out = new File(System.getProperty("saferoute.screenshots.dir", "build/screenshots"));
        out.mkdirs();
        SafeRouteApp app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        server = SampleBackend.install(app);
        new SessionManager(app).clearSession();
        controller = Robolectric.buildActivity(MainActivity.class).setup();
        activity = controller.get();
        settle();
    }

    @After public void finish() throws Exception {
        if (server == null) return;
        new SessionManager(activity).clearSession();
        controller.pause().stop().destroy();
        server.shutdown();
    }

    private void settle() throws InterruptedException {
        for (int i = 0; i < 30; i++) {
            shadowOf(Looper.getMainLooper()).idle();
            activity.getSupportFragmentManager().executePendingTransactions();
            Thread.sleep(15);
        }
        shadowOf(Looper.getMainLooper()).idle();
    }

    private void shot(String name) throws Exception {
        settle();
        View root = activity.getWindow().getDecorView();
        Bitmap bitmap = Bitmap.createBitmap(root.getWidth(), root.getHeight(), Bitmap.Config.ARGB_8888);
        root.draw(new Canvas(bitmap));
        try (FileOutputStream stream = new FileOutputStream(new File(out, name + ".png"))) {
            bitmap.compress(Bitmap.CompressFormat.PNG, 100, stream);
        }
    }

    private void dialogShot(android.app.Dialog dialog, String name) throws Exception {
        settle();
        View root = dialog.getWindow().getDecorView();
        Bitmap bitmap = Bitmap.createBitmap(root.getWidth(), root.getHeight(), Bitmap.Config.ARGB_8888);
        new Canvas(bitmap).drawColor(0xFF7A7F87);
        root.draw(new Canvas(bitmap));
        try (FileOutputStream stream = new FileOutputStream(new File(out, name + ".png"))) {
            bitmap.compress(Bitmap.CompressFormat.PNG, 100, stream);
        }
    }

    @Test public void accountScreens() throws Exception {
        for (int step = 0; step <= 3; step++)
            open(com.comeforfood.saferoute.feature.auth.OnboardingFragment.at(step), "12-onboarding" + step);
        open(new ProfileFragment(), "13-profile-guest");
    }

    @Test public void lifecycleScreens() throws Exception {
        open(com.comeforfood.saferoute.feature.auth.PasswordFragment.reset("an.nguyen@example.com"), "14-reset-password");
        signIn();
        com.comeforfood.saferoute.core.model.ReportDto.CreateRequest waiting = new com.comeforfood.saferoute.core.model.ReportDto.CreateRequest(
            null, 10.7626, 106.6602, "D40", "HIGH", "", new java.util.ArrayList<>());
        waiting.setClientRequestId(java.util.UUID.randomUUID().toString());
        waiting.setObservedAt(java.time.Instant.now().toString());
        com.comeforfood.saferoute.feature.report.ReportQueue.add(activity, "an.nguyen@example.com", waiting, new byte[]{1});
        open(new MyReportsFragment(), "15-waiting-report");
        activity.openFlow(com.comeforfood.saferoute.feature.shared.FlowPageFragment.Page.NOTIFICATIONS);
        shot("16-notifications");
        activity.openFlow(com.comeforfood.saferoute.feature.shared.FlowPageFragment.Page.SETTINGS);
        shot("17-settings");
        open(com.comeforfood.saferoute.feature.auth.PasswordFragment.change(), "18-change-password");
        open(ReportDetailFragment.at("12"), "19-condition");
        ((android.widget.ScrollView) ((android.view.ViewGroup) activity.findViewById(R.id.content)).getChildAt(0)).fullScroll(View.FOCUS_DOWN);
        shot("19b-condition-bottom");
    }

    @Test public void reportWizardSteps() throws Exception {
        signIn();
        com.comeforfood.saferoute.feature.report.ReportDraft draft =
            new androidx.lifecycle.ViewModelProvider(activity).get(com.comeforfood.saferoute.feature.report.ReportDraft.class);
        draft.point(new com.comeforfood.saferoute.feature.shared.Point(10.7626, 106.6602));
        for (int step = 0; step <= 5; step++) {
            draft.step(step);
            open(new ReportWizardFragment(), "11-wizard-step" + step);
        }
    }

    @Test @Config(qualifiers = "w393dp-h852dp-port-night-xxhdpi")
    public void darkMap() throws Exception {
        signIn();
        activity.openMap();
        shot("10-map-dark");
        open(new WelcomeFragment(), "10b-welcome-dark");
        open(ReportDetailFragment.at("12"), "10b-detail-dark");
        open(new MyReportsFragment(), "10c-my-reports-dark");
        open(new ProfileFragment(), "10d-profile-dark");
        SafeRouteApp app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        com.comeforfood.saferoute.feature.shared.MapRoutingViewModel model =
            new androidx.lifecycle.ViewModelProvider(activity).get(com.comeforfood.saferoute.feature.shared.MapRoutingViewModel.class);
        app.setDataSource(RouteFixtures.source(RouteFixtures.twoRoutes()));
        model.selectEndpoint(true, "Trường Đại học Sài Gòn", new com.comeforfood.saferoute.feature.shared.Point(10.7626, 106.6602));
        model.selectEndpoint(false, "Chợ Bến Thành", new com.comeforfood.saferoute.feature.shared.Point(10.7725, 106.6980));
        model.compare();
        activity.openResults();
        shot("10e-routes-dark");
    }

    @Test public void mapPages() throws Exception {
        signIn();
        activity.openMap();
        settle();
        open(com.comeforfood.saferoute.feature.map.MapFlowFragment.at("filters", null), "20-filters");
        open(com.comeforfood.saferoute.feature.map.MapFlowFragment.at("search", null), "21-search");
        shadowOf(activity.getApplication()).grantPermissions(android.Manifest.permission.ACCESS_FINE_LOCATION);
        ((SafeRouteApp) activity.getApplication()).setLocationSource((context, result) -> {
            android.location.Location here = new android.location.Location("test"); here.setLatitude(10.7800); here.setLongitude(106.6750); here.setAccuracy(12);
            result.accept(here); return new com.google.android.gms.tasks.CancellationTokenSource();
        });
        open(com.comeforfood.saferoute.feature.map.MapFlowFragment.at("nearby", null), "22-nearby");
        open(new com.comeforfood.saferoute.feature.community.CommunityFeedbackFragment(), "23-feedback");
        activity.openFlow(com.comeforfood.saferoute.feature.shared.FlowPageFragment.Page.PRIVACY);
        shot("24-privacy");
        new SessionManager(activity).saveSession("screenshot-token", "duyet@example.com", "REVIEWER", "Trần Thu Hà");
        settle();
        activity.openFlow(com.comeforfood.saferoute.feature.shared.FlowPageFragment.Page.REVIEW_HOME);
        shot("25-review-home");
    }

    @Test @Config(qualifiers = "w852dp-h393dp-land-xxhdpi")
    public void landscape() throws Exception {
        signIn();
        activity.openMap();
        shot("30-map-land");
        open(ReportDetailFragment.at("12"), "31-detail-land");
        open(new WelcomeFragment(), "37-welcome-land");
    }

    @Test public void largeText() throws Exception {
        RuntimeEnvironment.setFontScale(1.5f);
        try {
            controller.pause().stop().destroy();
            controller = Robolectric.buildActivity(MainActivity.class).setup();
            activity = controller.get();
            open(new WelcomeFragment(), "32-welcome-large");
            signIn();
            activity.openMap();
            shot("33-map-large");
            open(ReportDetailFragment.at("12"), "34-detail-large");
            open(new ProfileFragment(), "35-profile-large");
            new androidx.lifecycle.ViewModelProvider(activity).get(com.comeforfood.saferoute.feature.report.ReportDraft.class).step(5);
            open(new ReportWizardFragment(), "36-wizard-large");
        } finally { RuntimeEnvironment.setFontScale(1f); }
    }

    private void open(Fragment fragment, String name) throws Exception {
        activity.openFeatureFragment(fragment);
        shot(name);
    }

    private void signIn() throws Exception {
        new SessionManager(activity).saveSession("screenshot-token", "an.nguyen@example.com", "USER", "Nguyễn Minh An");
        settle();
    }

    @Test public void gallery() throws Exception {
        open(new WelcomeFragment(), "01-welcome");
        open(new LoginFragment(), "02-login");
        open(new RegisterFragment(), "03-register");
        signIn();
        activity.openMap();
        shot("04-map");
        android.view.ViewGroup list = activity.findViewById(R.id.report_list);
        if (list != null && list.getChildCount() > 0) {
            list.getChildAt(0).performClick();
            settle();
            android.app.Dialog dialog = org.robolectric.shadows.ShadowDialog.getLatestDialog();
            if (dialog != null) { dialogShot(dialog, "04b-hazard-preview"); dialog.dismiss(); settle(); }
        }
        open(ReportWizardFragment.forNavigation(), "05-report-wizard");
        open(new MyReportsFragment(), "06-my-reports");
        open(ReportDetailFragment.at("12"), "07-report-detail");
        activity.openRoutes(null);
        shot("08-route-search");
        SafeRouteApp app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        com.comeforfood.saferoute.feature.shared.MapRoutingViewModel model =
            new androidx.lifecycle.ViewModelProvider(activity).get(com.comeforfood.saferoute.feature.shared.MapRoutingViewModel.class);
        model.selectEndpoint(true, "Trường Đại học Sài Gòn", new com.comeforfood.saferoute.feature.shared.Point(10.7626, 106.6602));
        model.selectEndpoint(false, "Chợ Bến Thành", new com.comeforfood.saferoute.feature.shared.Point(10.7725, 106.6980));
        app.setDataSource(RouteFixtures.source(null));
        model.compare();
        activity.openResults();
        shot("08b-route-loading");
        activity.getOnBackPressedDispatcher().onBackPressed();
        settle();
        app.setDataSource(RouteFixtures.source(RouteFixtures.twoRoutes()));
        model.selectEndpoint(true, "Trường Đại học Sài Gòn", new com.comeforfood.saferoute.feature.shared.Point(10.7626, 106.6602));
        model.selectEndpoint(false, "Chợ Bến Thành", new com.comeforfood.saferoute.feature.shared.Point(10.7725, 106.6980));
        model.compare();
        activity.openResults();
        shot("08c-route-results");
        open(new ProfileFragment(), "09-profile");
    }
}
