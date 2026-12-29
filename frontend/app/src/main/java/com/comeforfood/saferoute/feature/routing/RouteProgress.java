package com.comeforfood.saferoute.feature.routing;

import com.comeforfood.saferoute.feature.shared.Point;
import java.util.List;

/** Position of a place along a returned route. For drawing only: it never feeds a score or a count. */
public final class RouteProgress {
    private RouteProgress() {}

    /** 0 at the start, 1 at the end, measured by distance to the closest spot of the route. */
    public static double along(List<Point> route, Point place) {
        double scale = Math.cos(Math.toRadians(place.latitude)); // Degrees of longitude are shorter than of latitude.
        double total = 0, best = Double.MAX_VALUE, position = 0;
        for (int i = 1; i < route.size(); i++) {
            Point a = route.get(i - 1), b = route.get(i);
            double dx = (b.longitude - a.longitude) * scale, dy = b.latitude - a.latitude;
            double px = (place.longitude - a.longitude) * scale, py = place.latitude - a.latitude;
            double length = Math.hypot(dx, dy);
            double t = length == 0 ? 0 : Math.max(0, Math.min(1, (px * dx + py * dy) / (length * length)));
            double distance = Math.hypot(px - t * dx, py - t * dy);
            if (distance < best) { best = distance; position = total + t * length; }
            total += length;
        }
        return total == 0 ? 0 : position / total;
    }
}
