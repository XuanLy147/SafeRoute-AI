package com.comeforfood.saferoute;

import com.comeforfood.saferoute.feature.map.Hazard;
import com.comeforfood.saferoute.feature.routing.Route;
import com.comeforfood.saferoute.feature.routing.RouteComparison;
import com.comeforfood.saferoute.feature.shared.MapRoutingDataSource;
import com.comeforfood.saferoute.feature.shared.Point;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Test-only route data for rendering checks. Never shipped as a selectable route. */
final class RouteFixtures {
    private RouteFixtures() {}

    static RouteComparison twoRoutes() {
        List<Point> path = Arrays.asList(new Point(10.7626, 106.6602), new Point(10.7700, 106.6700), new Point(10.7769, 106.7009));
        Hazard pothole = new Hazard("12", "Ổ gà", "", new Point(10.7700, 106.6700), Hazard.Type.D40, Hazard.Status.VERIFIED, Hazard.Severity.HIGH);
        Hazard crack = new Hazard("11", "Nứt mạng", "", new Point(10.7745, 106.6900), Hazard.Type.D20, Hazard.Status.PENDING_VERIFICATION, Hazard.Severity.MEDIUM);
        Hazard small = new Hazard("9", "Nứt ngang", "", new Point(10.7735, 106.6860), Hazard.Type.D10, Hazard.Status.VERIFIED, Hazard.Severity.LOW);
        Route fast = new Route("a", "Qua Nguyễn Văn Cừ", 1080, 5400, 1.0, 1, 0,
                "Ít nguy cơ đã ghi nhận hơn trên toàn tuyến.", path, Collections.singletonList(small), 30.0);
        Route other = new Route("b", "Qua Trần Hưng Đạo", 960, 5100, 3.5, 1, 1,
                "Có thêm một vết nứt chưa xác minh gần tuyến.", path, Arrays.asList(pothole, crack), 30.0);
        return new RouteComparison(Arrays.asList(fast, other), "a",
                "Điểm nguy cơ tính từ các báo cáo trong bán kính 30 m quanh tuyến.", "SAFETY_LOWEST_RISK");
    }

    /** Answers comparisons with {@code result}; null leaves every request waiting. */
    static MapRoutingDataSource source(RouteComparison result) {
        return new MapRoutingDataSource() {
            public Request loadReports(com.comeforfood.saferoute.feature.shared.Area area, Callback<List<Hazard>> c) { c.success(Collections.emptyList()); return () -> {}; }
            public Request compare(Point a, Point b, Callback<RouteComparison> c) {
                if (result != null) c.success(result);
                return () -> {};
            }
        };
    }
}
