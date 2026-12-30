package com.comeforfood.saferoute;

import com.comeforfood.saferoute.core.model.ReportDto;
import com.comeforfood.saferoute.core.network.ApiClient;
import com.comeforfood.saferoute.core.network.ApiService;
import com.comeforfood.saferoute.feature.report.ReportQueue;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.UUID;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import static org.junit.Assert.*;

/** Waiting reports are sent once, by their own account, and never lost silently. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public class ReportQueueTest {
    private static final String ME = "me@example.invalid";
    private final List<String> uploads = Collections.synchronizedList(new ArrayList<>());
    private final List<String> creates = Collections.synchronizedList(new ArrayList<>());
    private final List<String> senders = Collections.synchronizedList(new ArrayList<>());
    private volatile Runnable duringUpload = () -> {};
    private volatile int uploadCode = 200, createCode = 201;
    private SafeRouteApp app;
    private ApiService api;
    private MockWebServer server;

    @Before public void start() throws Exception {
        app = (SafeRouteApp) RuntimeEnvironment.getApplication();
        server = new MockWebServer();
        server.setDispatcher(new Dispatcher() {
            @Override public MockResponse dispatch(RecordedRequest request) {
                boolean photo = !request.getPath().equals("/api/v1/reports");
                senders.add(request.getHeader("Authorization"));
                if (photo) duringUpload.run();
                (photo ? uploads : creates).add(request.getBody().readUtf8());
                int code = photo ? uploadCode : createCode;
                String body = code >= 400 ? "{}" : photo ? "{\"image_id\":\"photo-" + uploads.size() + "\"}"
                    : SampleBackend.report(5, "D40", "PENDING_VERIFICATION", "HIGH", 0);
                return new MockResponse().setResponseCode(code).setHeader("Content-Type", "application/json").setBody(body);
            }
        });
        server.start();
        api = new ApiClient(app, LocalServer.url(server)).service;
    }

    @After public void stop() throws Exception { server.shutdown(); }

    private String add(String owner, Instant observed) throws Exception {
        ReportDto.CreateRequest report = new ReportDto.CreateRequest(null, 10.7, 106.6, "D40", "HIGH", "", new ArrayList<>());
        report.setClientRequestId(UUID.randomUUID().toString());
        report.setObservedAt(observed.toString());
        ReportQueue.add(app, owner, report, new byte[]{1, 2, 3});
        return report.getClientRequestId();
    }

    @Test public void sentReportLeavesTheQueue() throws Exception {
        String id = add(ME, Instant.now());
        assertFalse(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals(1, creates.size());
        assertTrue(creates.get(0), creates.get(0).contains(id) && creates.get(0).contains("photo-1") && creates.get(0).contains("observed_at"));
        assertTrue(ReportQueue.isEmpty(app));
    }

    @Test public void serverErrorKeepsTheReportAndItsUploadedPhoto() throws Exception {
        String id = add(ME, Instant.now());
        createCode = 503;
        assertTrue("Must be tried again", ReportQueue.send(app, api, ME, "token-me"));
        assertEquals(1, ReportQueue.items(app, ME).size());
        createCode = 201;
        assertFalse(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals("The photo is uploaded once", 1, uploads.size());
        assertEquals(2, creates.size());
        for (String body : creates) assertTrue("Same id every time", body.contains(id));
        assertTrue(ReportQueue.isEmpty(app));
    }

    @Test public void noNetworkKeepsTheReport() throws Exception {
        add(ME, Instant.now());
        server.shutdown();
        assertTrue(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals(1, ReportQueue.items(app, ME).size());
        assertNull(ReportQueue.items(app, ME).get(0).problem);
    }

    @Test public void anotherAccountsReportIsNeitherSentNorShown() throws Exception {
        add("other@example.invalid", Instant.now());
        assertFalse(ReportQueue.send(app, api, ME, "token-me"));
        assertTrue(creates.isEmpty() && uploads.isEmpty());
        assertTrue(ReportQueue.items(app, ME).isEmpty());
        assertEquals(1, ReportQueue.items(app, "other@example.invalid").size());
    }

    @Test public void refusedReportStaysWithAReasonAndDoesNotBlockTheNext() throws Exception {
        add(ME, Instant.now().minus(Duration.ofDays(9)));
        createCode = 422;
        assertFalse(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals(app.getString(R.string.queue_too_old), ReportQueue.items(app, ME).get(0).problem);
        createCode = 201;
        add(ME, Instant.now());
        assertFalse(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals("Refused one is not resent by itself", 2, creates.size());
        assertEquals(1, ReportQueue.items(app, ME).size());
    }

    @Test public void expiredSessionStopsWithoutLosingAnything() throws Exception {
        add(ME, Instant.now());
        uploadCode = 401;
        assertFalse(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals(1, ReportQueue.items(app, ME).size());
        assertNull(ReportQueue.items(app, ME).get(0).problem);
    }

    @Test public void redirectIsNotMistakenForSuccess() throws Exception {
        add(ME, Instant.now());
        createCode = 302;
        assertTrue(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals(1, ReportQueue.items(app, ME).size());
        uploadCode = 308;
        add(ME, Instant.now());
        assertTrue(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals(2, ReportQueue.items(app, ME).size());
    }

    @Test public void accountSwitchWhileSendingKeepsTheWritersIdentity() throws Exception {
        add(ME, Instant.now());
        duringUpload = () -> new com.comeforfood.saferoute.core.session.SessionManager(app)
            .saveSession("token-other", "other@example.invalid", "USER", "Other");
        assertFalse(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals(java.util.Arrays.asList("Bearer token-me", "Bearer token-me"), senders);
        new com.comeforfood.saferoute.core.session.SessionManager(app).clearSession();
    }

    @Test public void reportDeletedWhileSendingIsNotPublished() throws Exception {
        add(ME, Instant.now().minusSeconds(60));
        String second = add(ME, Instant.now());
        duringUpload = () -> ReportQueue.remove(app, second);
        assertFalse(ReportQueue.send(app, api, ME, "token-me"));
        assertEquals(1, creates.size());
        assertFalse(creates.get(0).contains(second));
    }

    @Test public void retryDoesNotReviveAReportThatWasSent() throws Exception {
        add(ME, Instant.now());
        ReportQueue.Item shown = ReportQueue.items(app, ME).get(0);
        ReportQueue.send(app, api, ME, "token-me");
        ReportQueue.retry(app, shown);
        assertTrue(ReportQueue.isEmpty(app));
    }
}
