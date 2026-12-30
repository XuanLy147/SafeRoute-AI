package com.comeforfood.saferoute;

import okhttp3.mockwebserver.MockWebServer;

/**
 * Address of a mock server by IP. "localhost" is also ::1 on Linux CI: after a dropped
 * connection OkHttp moves on to that second address, where the mock server does not listen.
 */
final class LocalServer {
    private LocalServer() {}
    static String url(MockWebServer server) { return url(server, "/"); }
    static String url(MockWebServer server, String path) {
        return server.url(path).newBuilder().host("127.0.0.1").build().toString();
    }
}
