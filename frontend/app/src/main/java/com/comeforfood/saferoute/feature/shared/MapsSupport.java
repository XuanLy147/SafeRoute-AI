package com.comeforfood.saferoute.feature.shared;

import android.content.Context;
import android.view.View;
import androidx.fragment.app.Fragment;
import org.maplibre.android.MapLibre;
import org.maplibre.android.geometry.LatLng;
import org.maplibre.android.maps.MapLibreMap;
import org.maplibre.android.maps.SupportMapFragment;
import java.util.function.Consumer;

/** Shared, key-free map initialization. The fragment owns the native map lifecycle. */
public final class MapsSupport {
    private static final String STYLE_URL = "https://tiles.openfreemap.org/styles/liberty";

    private MapsSupport() {}

    public static LatLng latLng(Point point) {
        return new LatLng(point.latitude, point.longitude);
    }

    public static boolean configured(Context context) {
        return true; // No Maps API key required. JVM UI tests shadow this boundary.
    }

    public static void attach(Fragment owner, int id, Consumer<MapLibreMap> ready) {
        MapLibre.getInstance(owner.requireContext());
        Fragment old = owner.getChildFragmentManager().findFragmentById(id);
        SupportMapFragment fragment = old instanceof SupportMapFragment
                ? (SupportMapFragment) old : SupportMapFragment.newInstance();
        if (!(old instanceof SupportMapFragment)) {
            owner.getChildFragmentManager().beginTransaction().replace(id, fragment).commitNow();
        }
        View view = owner.requireView();
        fragment.getMapAsync(map -> map.setStyle(STYLE_URL, style -> {
            // Ignore callbacks from a view that was destroyed/replaced during download.
            if (owner.getView() == view) {
                configureMapUi(map);
                ready.accept(map);
            }
        }));
    }

    public static void configureMapUi(MapLibreMap map) {
        map.getUiSettings().setCompassEnabled(true);
        map.getUiSettings().setAttributionEnabled(true);
    }
}
