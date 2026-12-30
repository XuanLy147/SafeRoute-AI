package com.comeforfood.saferoute;

import com.comeforfood.saferoute.feature.routing.RouteProgress;
import com.comeforfood.saferoute.feature.shared.Point;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import org.junit.Test;
import static org.junit.Assert.assertEquals;

/** Where a recorded hazard sits along a route, drawn on the road strip of a route card. */
public class RouteProgressTest {
    // 1 km east, then 3 km north (one degree of latitude is about 111 km).
    private static final double KM_LAT = 1 / 111.195, KM_LON = KM_LAT / Math.cos(Math.toRadians(10.75));
    private static final List<Point> ROUTE = Arrays.asList(new Point(10.75, 106.66),
        new Point(10.75, 106.66 + KM_LON), new Point(10.75 + 3 * KM_LAT, 106.66 + KM_LON));

    private static double at(double northKm, double eastKm) {
        return RouteProgress.along(ROUTE, new Point(10.75 + northKm * KM_LAT, 106.66 + eastKm * KM_LON));
    }

    @Test public void distanceAlongTheRoadCountsNotTheNumberOfPoints() {
        assertEquals(0.125, at(0, 0.5), 0.002);
        assertEquals(0.25, at(0, 1), 0.002);
        assertEquals(0.625, at(1.5, 1), 0.002);
    }

    @Test public void aHazardBesideTheRoadIsPlacedAtTheNearestSpot() {
        assertEquals(0.125, at(-0.03, 0.5), 0.002);
        assertEquals(0.625, at(1.5, 1.03), 0.002);
    }

    @Test public void hazardsBeyondTheEndsStayOnTheStrip() {
        assertEquals(0, at(0, -2), 0);
        assertEquals(1, at(9, 1), 0);
    }

    @Test public void repeatedPointsAndMissingGeometryDoNotBreakIt() {
        Point a = new Point(10.75, 106.66), b = new Point(10.75, 106.67);
        assertEquals(0.5, RouteProgress.along(Arrays.asList(a, a, b, b), new Point(10.75, 106.665)), 0.002);
        assertEquals(0, RouteProgress.along(Arrays.asList(a, a), b), 0);
        assertEquals(0, RouteProgress.along(Collections.emptyList(), b), 0);
    }
}
