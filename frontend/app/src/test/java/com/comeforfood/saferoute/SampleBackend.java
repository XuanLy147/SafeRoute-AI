package com.comeforfood.saferoute;

import com.comeforfood.saferoute.core.network.ApiClient;
import java.util.Locale;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

/**
 * Local mock of the backend with backend-shaped sample data, for UI rendering tests
 * (screenshots, accessibility audit). Nothing leaves the machine.
 */
final class SampleBackend {
    private static final String REPORT = "{\"id\":%d,\"user_id\":1,\"category_user\":\"%s\",\"status\":\"%s\","
        + "\"severity\":\"%s\",\"latitude\":%s,\"longitude\":%s,\"observed_at\":\"2026-11-28T08:%02d:00Z\","
        + "\"created_at\":\"2026-11-28T08:%02d:00Z\",\"description\":\"%s\",\"image_url\":null,"
        + "\"last_confirmed_at\":\"2026-12-20T08:00:00Z\",\"still_there_count\":3,\"fixed_count\":1,\"is_expired\":false,"
        + "\"support_votes\":%d,\"oppose_votes\":1,\"unsure_votes\":0,"
        + "\"votes\":{\"support\":%d,\"oppose\":1,\"unsure\":0,\"total\":%d}}";

    static final String NOTIFICATIONS = "{\"unread\":2,\"items\":["
        + "{\"id\":31,\"report_id\":12,\"kind\":\"RESOLVED\",\"category_user\":\"D40\",\"created_at\":\"2026-12-28T08:00:00Z\",\"read\":false},"
        + "{\"id\":30,\"report_id\":11,\"kind\":\"REJECTED\",\"category_user\":\"D20\",\"created_at\":\"2026-12-27T08:00:00Z\",\"read\":false},"
        + "{\"id\":22,\"report_id\":9,\"kind\":\"VERIFIED\",\"category_user\":\"D10\",\"created_at\":\"2026-12-20T08:00:00Z\",\"read\":true}]}";

    private SampleBackend() {}

    static String report(int id, String code, String status, String severity, int support) {
        return String.format(Locale.US, REPORT, id, code, status, severity,
            String.valueOf(10.7626 + id * 0.002), String.valueOf(106.6602 + id * 0.0015), id * 7 % 60, id * 7 % 60,
            "Ổ gà sâu sát lề phải, dễ trượt bánh khi trời mưa", support, support, support + 1);
    }

    static String list() {
        return "[" + report(12, "D40", "VERIFIED", "HIGH", 14) + "," + report(11, "D20", "PENDING_VERIFICATION", "MEDIUM", 3)
            + "," + report(9, "D10", "VERIFIED", "LOW", 6) + "," + report(7, "D00", "PENDING_VERIFICATION", "MEDIUM", 1) + "]";
    }

    /** Starts the server and points the app's API client at it. */
    static MockWebServer install(SafeRouteApp app) throws Exception { return install(app, null); }

    /** Same, but report detail requests answer with {@code detailBody} when given. */
    static MockWebServer install(SafeRouteApp app, String detailBody) throws Exception {
        MockWebServer server = new MockWebServer();
        server.setDispatcher(new Dispatcher() {
            @Override public MockResponse dispatch(RecordedRequest request) {
                String path = request.getPath() == null ? "" : request.getPath();
                String body;
                if (path.startsWith("/api/v1/auth/me")) body = "{\"id\":1,\"email\":\"an.nguyen@example.com\",\"role\":\"USER\",\"full_name\":\"Nguyễn Minh An\"}";
                else if (path.startsWith("/api/v1/notifications/read")) body = "{\"unread\":0}";
                else if (path.startsWith("/api/v1/notifications")) body = NOTIFICATIONS;
                else if (path.matches("/api/v1/reports/\\d+/votes/mine.*")) body = "{\"vote\":null}";
                else if (detailBody != null && path.matches("/api/v1/reports/\\d+")) body = detailBody;
                else if (path.matches("/api/v1/reports/\\d+.*")) body = report(12, "D40", "VERIFIED", "HIGH", 14)
                    .replace("}}", "},\"ai_detections\":[{\"class_code\":\"D40\",\"confidence\":0.87,\"bbox\":[0.2,0.4,0.6,0.8]}],"
                        + "\"model_version\":\"SafeRoute-YOLOv12s-v1.1\",\"review_logs\":[],\"audit_logs\":[],\"images\":[],\"ai_predictions\":[]}");
                else if (path.startsWith("/api/v1/reports")) body = list();
                else return new MockResponse().setResponseCode(503).setBody("{}");
                return new MockResponse().setResponseCode(200).setHeader("Content-Type", "application/json").setBody(body);
            }
        });
        server.start();
        java.lang.reflect.Field field = SafeRouteApp.class.getDeclaredField("api");
        field.setAccessible(true);
        field.set(app, new ApiClient(app, LocalServer.url(server)));
        // AndroidX keeps the first Application in a static factory; every test has its own.
        java.lang.reflect.Field factory = androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.class.getDeclaredField("_instance");
        factory.setAccessible(true);
        factory.set(null, null);
        return server;
    }
}
