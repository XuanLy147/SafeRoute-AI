package com.comeforfood.saferoute;

import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import androidx.appcompat.app.AlertDialog;
import com.comeforfood.saferoute.core.model.ReportDto;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.feature.auth.PasswordFragment;
import com.comeforfood.saferoute.feature.report.ReportQueue;
import com.comeforfood.saferoute.feature.reports.MyReportsFragment;
import com.comeforfood.saferoute.feature.shared.FlowPageFragment;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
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
import org.robolectric.annotation.LooperMode;
import org.robolectric.shadows.ShadowDialog;
import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

/** Notifications, passwords, account deletion and waiting reports, through the real screens. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "w390dp-h844dp-port")
@LooperMode(LooperMode.Mode.PAUSED)
public class AccountLifecycleTest {
    private static final String EMAIL = "an.nguyen@example.com";
    private final List<RecordedRequest> seen = new ArrayList<>();
    private volatile String inbox = SampleBackend.NOTIFICATIONS;
    private volatile int writeCode = 200;
    private ActivityController<MainActivity> controller;
    private MainActivity activity;
    private MockWebServer server;

    @Before public void start() throws Exception {
        SafeRouteApp app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        server = SampleBackend.install(app);
        Dispatcher sample = (Dispatcher) server.getDispatcher();
        server.setDispatcher(new Dispatcher() {
            @Override public MockResponse dispatch(RecordedRequest request) throws InterruptedException {
                String path = request.getPath();
                MockResponse json = new MockResponse().setHeader("Content-Type", "application/json");
                if (path.startsWith("/api/v1/notifications?")) return json.setBody(inbox);
                if (path.endsWith("-password")) return json.setResponseCode(writeCode)
                    .setBody("{\"access_token\":\"token-after\",\"token_type\":\"bearer\",\"role\":\"USER\",\"email\":\"" + EMAIL + "\",\"full_name\":\"An\"}");
                if (path.endsWith("/delete-account")) return json.setResponseCode(writeCode).setBody("{\"deleted\":true}");
                return sample.dispatch(request);
            }
        });
        new SessionManager(app).clearSession();
        controller = Robolectric.buildActivity(MainActivity.class).setup();
        activity = controller.get();
        until(() -> true);
    }

    @After public void stop() throws Exception {
        new SessionManager(activity).clearSession();
        controller.pause().stop().destroy();
        server.shutdown();
    }

    private void until(BooleanSupplier done) throws Exception {
        for (int i = 0; i < 200; i++) {
            shadowOf(Looper.getMainLooper()).idle();
            activity.getSupportFragmentManager().executePendingTransactions();
            for (RecordedRequest r; (r = server.takeRequest(0, TimeUnit.MILLISECONDS)) != null; ) seen.add(r);
            if (i > 5 && done.getAsBoolean()) return;
            Thread.sleep(10);
        }
        StringBuilder state = new StringBuilder();
        for (RecordedRequest r : seen) state.append(r.getMethod()).append(' ').append(r.getPath()).append('\n');
        android.widget.TextView message = activity.findViewById(R.id.passwordMessage);
        fail("Timed out" + (message == null ? "" : ": " + message.getText()) + "\n" + state);
    }

    private RecordedRequest sent(String path) {
        for (RecordedRequest r : seen) if (r.getPath().startsWith(path)) return r;
        return null;
    }
    private void signIn() { new SessionManager(activity).saveSession("token-before", EMAIL, "USER", "Nguyễn Minh An"); }
    private void type(int id, String text) { ((EditText) activity.findViewById(id)).setText(text); }
    private String token() { return new SessionManager(activity).getToken(); }

    @Test public void openingNotificationsMarksWhatWasShownAsRead() throws Exception {
        signIn();
        activity.openFlow(FlowPageFragment.Page.NOTIFICATIONS);
        until(() -> sent("/api/v1/notifications/read") != null);
        assertEquals(3, ((ViewGroup) activity.findViewById(R.id.flowActions)).getChildCount());
        assertEquals("/api/v1/notifications/read?up_to=31", sent("/api/v1/notifications/read").getPath());
    }

    @Test public void bellDotOnlyMeansRealUnreadNotifications() throws Exception {
        signIn();
        activity.openMap();
        until(() -> activity.findViewById(R.id.badgeNotification).getVisibility() == View.VISIBLE);
        inbox = "{\"unread\":0,\"items\":[]}";
        seen.clear();
        activity.openMap();
        until(() -> sent("/api/v1/notifications?") != null);
        until(() -> true);
        assertEquals(View.GONE, activity.findViewById(R.id.badgeNotification).getVisibility());
    }

    @Test public void changingThePasswordKeepsThisDeviceSignedIn() throws Exception {
        signIn();
        activity.openFeatureFragment(PasswordFragment.change());
        until(() -> true);
        type(R.id.passwordCurrent, "old-secret");
        type(R.id.passwordNew, "short");
        type(R.id.passwordConfirm, "short");
        activity.findViewById(R.id.passwordSubmit).performClick();
        until(() -> true);
        assertNull("Under 8 characters is not sent", sent("/api/v1/auth/change-password"));
        type(R.id.passwordNew, "new-secret-1");
        type(R.id.passwordConfirm, "new-secret-1");
        activity.findViewById(R.id.passwordSubmit).performClick();
        until(() -> "token-after".equals(token()));
        assertEquals("Bearer token-before", sent("/api/v1/auth/change-password").getHeader("Authorization"));
    }

    @Test public void aResetCodeSignsInWithoutSendingAnOldToken() throws Exception {
        activity.openFeatureFragment(PasswordFragment.reset(EMAIL));
        until(() -> true);
        type(R.id.resetCode, "AB2CD-EF3GH");
        type(R.id.passwordNew, "new-secret-1");
        type(R.id.passwordConfirm, "new-secret-1");
        writeCode = 400;
        activity.findViewById(R.id.passwordSubmit).performClick();
        until(() -> activity.findViewById(R.id.passwordMessage).getVisibility() == View.VISIBLE);
        assertNull(token());
        writeCode = 200;
        activity.findViewById(R.id.passwordSubmit).performClick();
        until(() -> "token-after".equals(token()));
        assertNull(sent("/api/v1/auth/reset-password").getHeader("Authorization"));
    }

    @Test public void aRotatedScreenStillFinishesTheDeletion() throws Exception {
        signIn();
        enqueue();
        AlertDialog dialog = askToDelete();
        ((EditText) dialog.findViewById(R.id.deletePassword)).setText("right-password");
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        controller.recreate();
        activity = controller.get();
        until(() -> token() == null);
        assertTrue(ReportQueue.isEmpty(activity));
    }

    @Test public void lostDeletionAnswerIsSettledByTheNextOne() throws Exception {
        signIn();
        enqueue();
        android.content.SharedPreferences pending = activity.getSharedPreferences("saferoute_account_deletion", 0);
        pending.edit().putString("email", EMAIL).apply();
        com.comeforfood.saferoute.feature.auth.AccountDeletion.settle(activity, true);
        assertFalse("A working session means the account still exists", ReportQueue.isEmpty(activity));
        pending.edit().putString("email", EMAIL).apply();
        com.comeforfood.saferoute.feature.auth.AccountDeletion.settle(activity, false);
        assertTrue(ReportQueue.isEmpty(activity));
    }

    private AlertDialog askToDelete() throws Exception {
        activity.openFlow(FlowPageFragment.Page.SETTINGS);
        until(() -> true);
        ArrayList<View> found = new ArrayList<>();
        activity.findViewById(R.id.flowActions).findViewsWithText(found, activity.getString(R.string.account_delete), View.FIND_VIEWS_WITH_TEXT);
        found.get(0).performClick();
        until(() -> ShadowDialog.getLatestDialog() != null && ShadowDialog.getLatestDialog().isShowing());
        return (AlertDialog) ShadowDialog.getLatestDialog();
    }

    @Test public void deletingTheAccountNeedsThePasswordAndClearsThisPhone() throws Exception {
        signIn();
        enqueue();
        AlertDialog dialog = askToDelete();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        until(() -> true);
        assertNull("Nothing is sent without a password", sent("/api/v1/auth/delete-account"));
        ((EditText) dialog.findViewById(R.id.deletePassword)).setText("wrong");
        writeCode = 403;
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        until(() -> ((EditText) dialog.findViewById(R.id.deletePassword)).getError() != null
            && dialog.getButton(AlertDialog.BUTTON_POSITIVE).isEnabled());
        assertNotNull("Still signed in after a wrong password", token());
        assertFalse(ReportQueue.isEmpty(activity));
        writeCode = 200;
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick();
        until(() -> token() == null);
        assertTrue(ReportQueue.isEmpty(activity));
    }

    private void enqueue() throws Exception {
        ReportDto.CreateRequest report = new ReportDto.CreateRequest(null, 10.7, 106.6, "D40", "HIGH", "", new ArrayList<>());
        report.setClientRequestId(java.util.UUID.randomUUID().toString());
        report.setObservedAt(java.time.Instant.now().toString());
        ReportQueue.add(activity, EMAIL, report, new byte[]{1});
    }

    @Test public void waitingReportIsListedApartFromServerReports() throws Exception {
        signIn();
        enqueue();
        activity.openFeatureFragment(new MyReportsFragment());
        until(() -> ((ViewGroup) activity.findViewById(R.id.reportRows)).getChildCount() == 4);
        assertEquals(1, ((ViewGroup) activity.findViewById(R.id.queuedRows)).getChildCount());
    }
}
