package com.comeforfood.saferoute;

import android.os.Looper;
import android.text.TextUtils;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.TextView;
import androidx.fragment.app.Fragment;
import androidx.lifecycle.ViewModelProvider;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.feature.auth.LoginFragment;
import com.comeforfood.saferoute.feature.auth.OnboardingFragment;
import com.comeforfood.saferoute.feature.auth.RegisterFragment;
import com.comeforfood.saferoute.feature.auth.WelcomeFragment;
import com.comeforfood.saferoute.feature.profile.ProfileFragment;
import com.comeforfood.saferoute.feature.reports.MyReportsFragment;
import com.comeforfood.saferoute.feature.reports.ReportDetailFragment;
import com.comeforfood.saferoute.feature.shared.MapRoutingViewModel;
import java.util.ArrayList;
import java.util.List;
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
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.annotation.LooperMode;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

/**
 * Walks the rendered view tree of each main screen and fails on what TalkBack and
 * touch users would trip over: targets under 48dp, controls without a spoken label,
 * and images that are neither labelled nor marked decorative.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "w393dp-h852dp-port-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE) // real text measurement
@LooperMode(LooperMode.Mode.PAUSED)
public class AccessibilityAuditTest {
    private static final int MIN_TARGET_DP = 48;
    private ActivityController<MainActivity> controller;
    private MainActivity activity;
    private MockWebServer server;
    private final List<String> problems = new ArrayList<>();

    @Before public void launch() throws Exception {
        SafeRouteApp app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        server = SampleBackend.install(app);
        app.setDataSource(RouteFixtures.source(RouteFixtures.twoRoutes()));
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
        for (int i = 0; i < 20; i++) {
            shadowOf(Looper.getMainLooper()).idle();
            activity.getSupportFragmentManager().executePendingTransactions();
            Thread.sleep(10);
        }
        shadowOf(Looper.getMainLooper()).idle();
    }

    @Test public void signedOutScreens() throws Exception {
        screen("welcome", new WelcomeFragment());
        for (int step = 0; step <= 3; step++) screen("onboarding " + step, OnboardingFragment.at(step));
        screen("login", new LoginFragment());
        screen("register", new RegisterFragment());
        screen("reset password", com.comeforfood.saferoute.feature.auth.PasswordFragment.reset(""));
        screen("profile (guest)", new ProfileFragment());
        report();
    }

    @Test public void signedInScreens() throws Exception {
        new SessionManager(activity).saveSession("audit-token", "an.nguyen@example.com", "USER", "Nguyễn Minh An");
        settle();
        activity.openMap();
        audit("map");
        screen("my reports", new MyReportsFragment());
        screen("report detail", ReportDetailFragment.at("12"));
        screen("profile", new ProfileFragment());
        screen("change password", com.comeforfood.saferoute.feature.auth.PasswordFragment.change());
        activity.openFlow(com.comeforfood.saferoute.feature.shared.FlowPageFragment.Page.NOTIFICATIONS);
        audit("notifications");
        activity.openFlow(com.comeforfood.saferoute.feature.shared.FlowPageFragment.Page.SETTINGS);
        audit("settings");
        activity.openRoutes(null);
        audit("route search");
        MapRoutingViewModel model = new ViewModelProvider(activity).get(MapRoutingViewModel.class);
        model.input("10.7626, 106.6602", "10.7769, 106.7009");
        model.compare();
        activity.openResults();
        audit("route results");
        report();
    }

    private void screen(String name, Fragment fragment) throws Exception {
        activity.openFeatureFragment(fragment);
        audit(name);
    }

    private void audit(String name) throws Exception {
        settle();
        walk(name, activity.getWindow().getDecorView(), false, false);
    }

    private void report() {
        assertTrue("Accessibility problems:\n" + String.join("\n", problems), problems.isEmpty());
    }

    private void walk(String screen, View view, boolean hidden, boolean labelledControl) {
        if (view.getVisibility() != View.VISIBLE) return;
        int mode = view.getImportantForAccessibility();
        if (mode == View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS) hidden = true;
        if (!hidden && view.isClickable() && view.isEnabled() && view.getWidth() > 0) {
            float density = view.getResources().getDisplayMetrics().density;
            int min = Math.round(MIN_TARGET_DP * density) - 1;
            if (view.getWidth() < min || view.getHeight() < min)
                problems.add(screen + ": " + describe(view) + " is " + Math.round(view.getWidth() / density) + "x"
                        + Math.round(view.getHeight() / density) + "dp, below " + MIN_TARGET_DP + "dp");
            if (TextUtils.isEmpty(label(view)))
                problems.add(screen + ": " + describe(view) + " has no spoken label");
        }
        boolean control = !hidden && view.isClickable() && !TextUtils.isEmpty(label(view));
        // An icon inside a labelled control is read as part of that control.
        if (!hidden && !labelledControl && view instanceof ImageView && !view.isClickable()
                && mode != View.IMPORTANT_FOR_ACCESSIBILITY_NO && TextUtils.isEmpty(view.getContentDescription()))
            problems.add(screen + ": image " + describe(view) + " is neither labelled nor marked decorative");
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) walk(screen, group.getChildAt(i), hidden, labelledControl || control);
        }
    }

    /** What TalkBack would read: own description or text, otherwise the children's. */
    private static CharSequence label(View view) {
        if (!TextUtils.isEmpty(view.getContentDescription())) return view.getContentDescription();
        if (view instanceof EditText && !TextUtils.isEmpty(((EditText) view).getHint())) return ((EditText) view).getHint();
        if (view instanceof TextView && !TextUtils.isEmpty(((TextView) view).getText())) return ((TextView) view).getText();
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            StringBuilder out = new StringBuilder();
            for (int i = 0; i < group.getChildCount(); i++) {
                View child = group.getChildAt(i);
                if (child.getVisibility() == View.VISIBLE) out.append(label(child));
            }
            return out;
        }
        return "";
    }

    private static String describe(View view) {
        String id;
        try { id = view.getId() == View.NO_ID ? "(no id)" : view.getResources().getResourceEntryName(view.getId()); }
        catch (android.content.res.Resources.NotFoundException e) { id = "(generated id)"; }
        return view.getClass().getSimpleName() + " " + id;
    }
}
