package com.comeforfood.saferoute.feature.routing;

import android.content.Context;
import androidx.core.content.ContextCompat;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.feature.shared.MapsSupport;
import com.comeforfood.saferoute.feature.shared.Point;
import org.maplibre.android.camera.CameraUpdateFactory;
import org.maplibre.android.maps.MapLibreMap;
import org.maplibre.android.geometry.LatLngBounds;
import org.maplibre.android.annotations.Marker;
import org.maplibre.android.annotations.MarkerOptions;
import org.maplibre.android.annotations.Polyline;
import org.maplibre.android.annotations.PolylineOptions;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

/** Draw only coordinates supplied by the adapter. No interpolation or fallback straight line. */
public final class RoutePolylineRenderer {
    private final List<Polyline> polylines = new ArrayList<>();
    private final List<Marker> endpoints = new ArrayList<>();
    public void render(Context context, MapLibreMap map, RouteComparison comparison, String selected,
                       Point origin, Point destination, Consumer<String> selection) {
        clear();
        List<Route> order = new ArrayList<>(comparison.routes);
        order.sort(java.util.Comparator.comparing(route -> route.id.equals(selected))); // The chosen one on top.
        for (Route route : order) {
            boolean active = route.id.equals(selected);
            PolylineOptions options = new PolylineOptions().color(ContextCompat.getColor(context,
                    active ? R.color.primary : R.color.route_alternative)).width(active ? 6 : 4); // Already in dp.
            for (Point point : route.points) options.add(MapsSupport.latLng(point));
            Polyline line = map.addPolyline(options); polylines.add(line);
        }
        addEndpoint(map, origin, context.getString(R.string.origin));
        addEndpoint(map, destination, context.getString(R.string.destination));

    }
    private void addEndpoint(MapLibreMap map, Point point, String label) {
        if (point == null) return;
        Marker marker = map.addMarker(new MarkerOptions().position(MapsSupport.latLng(point)).title(label));
        if (marker != null) endpoints.add(marker);
    }
    /** Every route stays in view, so switching between them never hides one. */
    public void fit(Context context, MapLibreMap map, RouteComparison comparison) {
        LatLngBounds.Builder bounds = new LatLngBounds.Builder();
        for (Route route : comparison.routes) for (Point point : route.points) bounds.include(MapsSupport.latLng(point));
        int padding = Math.round(48 * context.getResources().getDisplayMetrics().density);
        try {
            map.animateCamera(CameraUpdateFactory.newLatLngBounds(bounds.build(), padding), 400, null);
        } catch (Exception e) {
            map.moveCamera(CameraUpdateFactory.newLatLngBounds(bounds.build(), padding));
        }
    }
    public void clear() {
        for (Polyline line : polylines) line.remove();
        for (Marker marker : endpoints) marker.remove();
        polylines.clear(); endpoints.clear();
    }
}
