package com.comeforfood.saferoute.feature.map;

import android.content.Context;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.feature.shared.MapsSupport;
import org.maplibre.android.annotations.Icon;
import org.maplibre.android.annotations.IconFactory;
import org.maplibre.android.annotations.Marker;
import org.maplibre.android.annotations.MarkerOptions;
import org.maplibre.android.maps.MapLibreMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class HazardMarkerRenderer {
    // Annotation IDs are only unique inside one map. Never share this lookup globally.
    private final Map<Marker, Hazard> hazards = new HashMap<>();
    private final Map<String, Icon> icons = new HashMap<>();

    public Hazard hazard(Marker marker) {
        return hazards.get(marker);
    }

    public void render(Context context, MapLibreMap map, List<Hazard> reports) {
        clear();
        for (Hazard report : reports) {
            if (report.status == Hazard.Status.REJECTED) continue;
            Marker marker = map.addMarker(new MarkerOptions()
                    .position(MapsSupport.latLng(report.point))
                    .icon(icon(context, report))
                    .title(report.title)
                    .snippet(context.getString(report.status == Hazard.Status.VERIFIED
                            ? R.string.verified : R.string.pending)));
            if (marker != null) hazards.put(marker, report);
        }
    }

    private Icon icon(Context context, Hazard report) {
        String key = report.severity.name() + ":" + HazardStyle.verified(report);
        Icon cached = icons.get(key);
        if (cached == null) {
            cached = IconFactory.getInstance(context).fromBitmap(HazardStyle.marker(context, report));
            icons.put(key, cached);
        }
        return cached;
    }

    public void clear() {
        for (Marker marker : hazards.keySet()) marker.remove();
        hazards.clear();
    }
}
