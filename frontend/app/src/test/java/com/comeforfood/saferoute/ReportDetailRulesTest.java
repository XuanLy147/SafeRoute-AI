package com.comeforfood.saferoute;

import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.feature.reports.ReportDetailFragment;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.After;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.LooperMode;
import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

/** The detail screen mirrors the server rules: no self-vote, no self-review, no votes once decided. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
@LooperMode(LooperMode.Mode.PAUSED)
public class ReportDetailRulesTest {
    private ActivityController<MainActivity> controller;
    private MainActivity activity;
    private MockWebServer server;
    private String photo;

    private void open(String status, boolean mine, String role) throws Exception {
        String detail = SampleBackend.report(12, "D40", status, "HIGH", 2)
            .replace("{\"id\":12,", "{\"id\":12,\"is_mine\":" + mine + ",");
        if (photo != null) detail = detail.replaceFirst("\"image_url\":(null|\"[^\"]*\")", "\"image_url\":\"" + photo + "\"");
        SafeRouteApp app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        server = SampleBackend.install(app, detail);
        new SessionManager(app).clearSession();
        controller = Robolectric.buildActivity(MainActivity.class).setup();
        activity = controller.get();
        new SessionManager(activity).saveSession("rules-token", "an.nguyen@example.com", role, "Nguyễn Minh An");
        activity.openFeatureFragment(ReportDetailFragment.at("12"));
        for (int i = 0; i < 30; i++) {
            shadowOf(Looper.getMainLooper()).idle();
            activity.getSupportFragmentManager().executePendingTransactions();
            Thread.sleep(10);
        }
    }

    @After public void close() throws Exception {
        if (controller != null) controller.pause().stop().destroy();
        if (server != null) server.shutdown();
    }

    private String voteText() {
        StringBuilder out = new StringBuilder();
        collect(activity.findViewById(R.id.voteArea), out);
        return out.toString();
    }

    private static void collect(View view, StringBuilder out) {
        if (view instanceof TextView) out.append(((TextView) view).getText()).append('\n');
        if (view instanceof ViewGroup)
            for (int i = 0; i < ((ViewGroup) view).getChildCount(); i++) collect(((ViewGroup) view).getChildAt(i), out);
    }

    @Test public void ownPendingReportOffersNoVoteAndNoReview() throws Exception {
        open("PENDING_VERIFICATION", true, "REVIEWER");
        assertNull(activity.findViewById(R.id.voteSupport));
        assertTrue(voteText().contains(activity.getString(R.string.detail_vote_own)));
        assertEquals(View.GONE, activity.findViewById(R.id.reviewArea).getVisibility());
    }

    @Test public void decidedReportTakesNoMoreVotes() throws Exception {
        open("VERIFIED", false, "USER");
        assertNull(activity.findViewById(R.id.voteSupport));
        assertTrue(voteText().contains(activity.getString(R.string.detail_vote_closed)));
    }

    @Test public void reportWithoutAnyAiFindingShowsNoTechnicalCode() throws Exception {
        String detail = SampleBackend.report(12, "D40", "PENDING_VERIFICATION", "HIGH", 2)
            .replace("}}", "},\"model_version\":\"USER_CONFIRMED\",\"server_detections\":[]}");
        SafeRouteApp app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        server = SampleBackend.install(app, detail);
        controller = Robolectric.buildActivity(MainActivity.class).setup();
        activity = controller.get();
        activity.openFeatureFragment(ReportDetailFragment.at("12"));
        for (int i = 0; i < 30; i++) {
            shadowOf(Looper.getMainLooper()).idle();
            activity.getSupportFragmentManager().executePendingTransactions();
            Thread.sleep(10);
        }
        StringBuilder facts = new StringBuilder();
        collect(activity.findViewById(R.id.detailFacts), facts);
        assertFalse(facts.toString(), facts.toString().contains("USER_CONFIRMED"));
        assertTrue(facts.toString(), facts.toString().contains(activity.getString(R.string.detail_fact_server_ai_none)));
    }

    @Test public void serverAiCheckIsShownBesideTheSubmittersLabel() throws Exception {
        String detail = SampleBackend.report(12, "D40", "PENDING_VERIFICATION", "HIGH", 2)
            .replace("}}", "},\"server_detections\":[{\"class_code\":\"D20\",\"confidence\":0.61,"
                + "\"bbox\":[0.1,0.1,0.5,0.5]}],\"server_model_version\":\"SafeRoute-YOLOv12s-v1.1\"}");
        SafeRouteApp app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        server = SampleBackend.install(app, detail);
        controller = Robolectric.buildActivity(MainActivity.class).setup();
        activity = controller.get();
        activity.openFeatureFragment(ReportDetailFragment.at("12"));
        for (int i = 0; i < 30; i++) {
            shadowOf(Looper.getMainLooper()).idle();
            activity.getSupportFragmentManager().executePendingTransactions();
            Thread.sleep(10);
        }
        StringBuilder facts = new StringBuilder();
        collect(activity.findViewById(R.id.detailFacts), facts);
        assertTrue(facts.toString(), facts.toString().contains(activity.getString(R.string.detail_fact_server_ai)));
        assertTrue(facts.toString(), facts.toString().contains("61%"));
    }

    private int visible(int id) { return activity.findViewById(id).getVisibility(); }

    @Test public void voterIsShownThePhotoBeforeVoting() throws Exception {
        photo = "/api/v1/images/0123456789abcdef0123456789abcdef";
        open("PENDING_VERIFICATION", false, "USER");
        boolean asked = false;
        for (okhttp3.mockwebserver.RecordedRequest r; (r = server.takeRequest(50, java.util.concurrent.TimeUnit.MILLISECONDS)) != null; )
            asked |= photo.equals(r.getPath());
        assertTrue(asked);
        assertNotNull(activity.findViewById(R.id.voteSupport));
    }

    @Test public void verifiedReportAsksEveryoneIfItIsStillThere() throws Exception {
        open("VERIFIED", false, "USER");
        assertNotNull(activity.findViewById(R.id.conditionStill));
        assertNotNull(activity.findViewById(R.id.conditionFixed));
        assertEquals(View.GONE, visible(R.id.reviewArea));
        activity.findViewById(R.id.conditionFixed).performClick();
        String sent = null;
        for (int i = 0; i < 40 && sent == null; i++) {
            shadowOf(Looper.getMainLooper()).idle();
            okhttp3.mockwebserver.RecordedRequest r = server.takeRequest(50, java.util.concurrent.TimeUnit.MILLISECONDS);
            if (r != null && "PUT".equals(r.getMethod())) sent = r.getPath() + " " + r.getBody().readUtf8();
        }
        assertNotNull(sent);
        assertTrue(sent, sent.startsWith("/api/v1/reports/12/condition ") && sent.contains("\"state\":\"FIXED\""));
    }

    @Test public void senderMaySayFixedButNotConfirmTheirOwnReport() throws Exception {
        open("VERIFIED", true, "REVIEWER");
        assertNull(activity.findViewById(R.id.conditionStill));
        assertNotNull(activity.findViewById(R.id.conditionFixed));
        assertEquals("No self-review", View.GONE, visible(R.id.reviewArea));
    }

    @Test public void reviewerCanOnlyMarkAVerifiedReportAsRepaired() throws Exception {
        open("VERIFIED", false, "REVIEWER");
        assertEquals(View.VISIBLE, visible(R.id.reviewResolve));
        assertEquals(View.GONE, visible(R.id.reviewDecision));
    }

    @Test public void repairedReportIsClosed() throws Exception {
        open("RESOLVED", false, "REVIEWER");
        assertEquals(View.GONE, visible(R.id.conditionArea));
        assertEquals(View.GONE, visible(R.id.reviewArea));
        assertEquals(activity.getString(R.string.status_resolved),
            ((TextView) activity.findViewById(R.id.detailStatus)).getText().toString());
    }

    @Test public void someoneElsesPendingReportCanBeVotedAndReviewed() throws Exception {
        open("PENDING_VERIFICATION", false, "REVIEWER");
        assertNotNull(activity.findViewById(R.id.voteSupport));
        assertEquals(View.VISIBLE, activity.findViewById(R.id.reviewArea).getVisibility());
    }
}
