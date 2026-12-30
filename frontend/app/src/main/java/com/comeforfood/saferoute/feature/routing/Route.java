package com.comeforfood.saferoute.feature.routing;

import com.comeforfood.saferoute.feature.shared.Point;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** UI model, with units explicit. No risk score is calculated on the client. */
public final class Route {
    public final String id, name, reason;
    public final int durationSeconds, distanceMeters, verifiedCount, pendingCount;
    public final Double riskScore;
    public final List<Point> points;
    public final List<com.comeforfood.saferoute.feature.map.Hazard> nearbyHazards;
    public final Double hazardRadiusMeters;
    /** From the chosen points to where the road starts and ends. */
    public final int originGapMeters, destinationGapMeters;
    public Route(String id, String name, int durationSeconds, int distanceMeters, Double riskScore,
                 int verifiedCount, int pendingCount, String reason, List<Point> points) {
        this(id,name,durationSeconds,distanceMeters,riskScore,verifiedCount,pendingCount,reason,points,null,null);
    }
    public Route(String id, String name, int durationSeconds, int distanceMeters, Double riskScore,
                 int verifiedCount, int pendingCount, String reason, List<Point> points,
                 List<com.comeforfood.saferoute.feature.map.Hazard> hazards, Double radius) {
        this(id,name,durationSeconds,distanceMeters,riskScore,verifiedCount,pendingCount,reason,points,hazards,radius,0,0);
    }
    public Route(String id, String name, int durationSeconds, int distanceMeters, Double riskScore,
                 int verifiedCount, int pendingCount, String reason, List<Point> points,
                 List<com.comeforfood.saferoute.feature.map.Hazard> hazards, Double radius,
                 int originGapMeters, int destinationGapMeters) {
        this.originGapMeters = originGapMeters; this.destinationGapMeters = destinationGapMeters;
        nearbyHazards = hazards == null ? null : Collections.unmodifiableList(new ArrayList<>(hazards));
        hazardRadiusMeters = radius;
        if (id == null || id.trim().isEmpty() || durationSeconds < 0 || distanceMeters < 0 || originGapMeters < 0 || destinationGapMeters < 0
                || verifiedCount < 0 || pendingCount < 0 || (riskScore != null
                && (!Double.isFinite(riskScore) || riskScore < 0)))
            throw new IllegalArgumentException("Invalid route metadata");
        RouteGeometry.validate(points);
        this.id = id; this.name = name == null ? "" : name;
        this.durationSeconds = durationSeconds; this.distanceMeters = distanceMeters;
        this.riskScore = riskScore; this.verifiedCount = verifiedCount; this.pendingCount = pendingCount;
        this.reason = reason == null ? "" : reason;
        this.points = Collections.unmodifiableList(new ArrayList<>(points));
    }
}
