package com.comeforfood.saferoute.feature.shared;

/** A west/south/east/north box in degrees, as the reports endpoint takes it. */
public final class Area {
    private static final double KM_PER_DEGREE = 111.195;
    public final double west, south, east, north;

    public Area(double west, double south, double east, double north) {
        // The map can be dragged past the edge of the world; the server knows no such place.
        this.west = Math.max(-180, west); this.south = Math.max(-90, south);
        this.east = Math.min(180, east); this.north = Math.min(90, north);
        if (!(this.west < this.east) || !(this.south < this.north)) throw new IllegalArgumentException("Empty area");
    }
    public static Area around(Point centre, double km) {
        double up = km / KM_PER_DEGREE, side = up / Math.max(0.01, Math.cos(Math.toRadians(centre.latitude)));
        return new Area(centre.longitude - side, centre.latitude - up, centre.longitude + side, centre.latitude + up);
    }
    public Point centre() { return new Point((south + north) / 2, (west + east) / 2); }
    /** Within about a metre: the camera settles with tiny differences. */
    public boolean sameAs(Area other) {
        return other != null && close(west, other.west) && close(south, other.south) && close(east, other.east) && close(north, other.north);
    }
    private static boolean close(double a, double b) { return Math.abs(a - b) < 0.00001; }
}
