package com.comeforfood.saferoute.feature.routing;

import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.core.content.ContextCompat;
import androidx.fragment.app.Fragment;
import androidx.lifecycle.ViewModelProvider;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.databinding.FragmentRouteResultBinding;
import com.comeforfood.saferoute.databinding.ItemRouteBinding;
import com.comeforfood.saferoute.feature.shared.MapsSupport;
import com.comeforfood.saferoute.feature.shared.Point;
import com.comeforfood.saferoute.feature.shared.MapRoutingDataSource;
import com.comeforfood.saferoute.feature.shared.MapRoutingViewModel;
import org.maplibre.android.maps.MapLibreMap;

public class RouteResultFragment extends Fragment {
    private static final int GAP_WORTH_SAYING = 300;
    private FragmentRouteResultBinding binding;
    private MapRoutingViewModel model;
    private MapLibreMap map;
    private final RoutePolylineRenderer renderer = new RoutePolylineRenderer();
    private final com.comeforfood.saferoute.feature.map.HazardMarkerRenderer hazardMarkers = new com.comeforfood.saferoute.feature.map.HazardMarkerRenderer();
    private RouteComparison comparison;
    private Route selected;
    private boolean mapAttached;
    @Nullable @Override public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup parent, @Nullable Bundle saved) {
        binding = FragmentRouteResultBinding.inflate(inflater, parent, false); return binding.getRoot();
    }
    @Override public void onViewCreated(@NonNull View view, @Nullable Bundle saved) {
        model = new ViewModelProvider(requireActivity()).get(MapRoutingViewModel.class);
        binding.resultsBack.setOnClickListener(v -> requireActivity().getOnBackPressedDispatcher().onBackPressed());
        binding.edit.setOnClickListener(v -> requireActivity().getOnBackPressedDispatcher().onBackPressed());
        binding.retry.setOnClickListener(v -> {
            try { model.compare(); }
            catch (IllegalArgumentException error) { requireActivity().getOnBackPressedDispatcher().onBackPressed(); }
        });
        binding.endpoints.setText(model.originText());
        binding.endpointsTo.setText(model.destinationText());
        model.routes().observe(getViewLifecycleOwner(), this::render);
    }
    private void render(MapRoutingViewModel.State<RouteComparison> state) {
        if (binding == null) return;
        renderer.clear(); hazardMarkers.clear();
        selected = null;
        binding.retry.setText(R.string.retry);
        binding.routeList.removeAllViews();
        if (state.loading) com.comeforfood.saferoute.feature.shared.Skeleton.show(binding.loading, R.layout.skeleton_route, 2);
        else com.comeforfood.saferoute.feature.shared.Skeleton.hide(binding.loading);
        binding.retry.setVisibility(state.loading ? View.GONE : View.VISIBLE);
        binding.mapContainer.setVisibility(View.GONE); binding.mapStatus.setVisibility(View.GONE);
        binding.scoreDescription.setVisibility(View.GONE);
        comparison = state.data;
        if (state.loading) { binding.status.setText(R.string.route_loading); return; }
        if (state.requiresRefresh) {
            binding.status.setText(R.string.route_reports_changed);
            binding.retry.setText(R.string.refresh);
            return;
        }
        if (state.error != null) { binding.status.setText(errorText(state.error)); return; }
        if (comparison == null) { binding.status.setText(R.string.route_restore); return; }
        if (comparison.routes.isEmpty()) { binding.status.setText(R.string.route_empty); return; }
        binding.retry.setVisibility(View.GONE); // Reports changing marks results stale and brings it back.
        binding.scoreDescription.setVisibility(View.VISIBLE);
        binding.scoreDescription.setText(comparison.scoreDescription.isEmpty() ? getString(R.string.risk_scale_missing) : comparison.scoreDescription);
        // The same explanation for every card, so it is said once.
        for (Route route : comparison.routes) if (route.nearbyHazards != null) {
            binding.scoreDescription.append("\n\n" + getString(R.string.route_nearby_scope, route.hazardRadiusMeters));
            break;
        }
        selected = comparison.initialSelection();
        for (Route route : comparison.routes) if (route.id.equals(model.selectedRoute())) selected = route;
        model.selectRoute(selected.id);
        renderCards();
        binding.mapStatus.setVisibility(View.VISIBLE);
        if (MapsSupport.configured(requireContext())) {
            binding.mapContainer.setVisibility(View.VISIBLE);
            binding.mapStatus.setText(R.string.map_connecting);
            if (!mapAttached) {
                mapAttached = true;
                MapsSupport.attach(this, R.id.map, ready -> {
                    map = ready;
                    map.setOnInfoWindowClickListener(marker -> {
                        if (hazardMarkers.hazard(marker) instanceof com.comeforfood.saferoute.feature.map.Hazard) {
                            com.comeforfood.saferoute.feature.map.Hazard h = (com.comeforfood.saferoute.feature.map.Hazard) hazardMarkers.hazard(marker);
                            ((com.comeforfood.saferoute.MainActivity)requireActivity()).openFeatureFragment(
                                com.comeforfood.saferoute.feature.reports.ReportDetailFragment.at(h.id));
                        }
                        return true;
                    });
                    if (binding != null) binding.mapStatus.setVisibility(View.GONE);
                    drawRoute();
                });
            } else drawRoute();
        }
    }
    /** A route can only follow roads: say so when it stops well short of a chosen point. */
    private String statusText() {
        String text = comparison.routes.size() == 1 ? getString(R.string.single_route)
                : getString(R.string.multiple_routes, comparison.routes.size());
        if (selected.originGapMeters > GAP_WORTH_SAYING)
            text += "\n" + getString(R.string.route_gap_origin, com.comeforfood.saferoute.feature.shared.DisplayText.distance(requireContext(), selected.originGapMeters));
        if (selected.destinationGapMeters > GAP_WORTH_SAYING)
            text += "\n" + getString(R.string.route_gap_destination, com.comeforfood.saferoute.feature.shared.DisplayText.distance(requireContext(), selected.destinationGapMeters));
        return text;
    }
    private void renderCards() {
        binding.status.setText(statusText());
        binding.routeList.removeAllViews();
        int index = 0;
        for (Route route : comparison.routes) {
            ItemRouteBinding item = ItemRouteBinding.inflate(getLayoutInflater(), binding.routeList, false);
            index++;
            item.name.setText(route.name.isEmpty() ? getString(R.string.route_name, index) : route.name);
            item.recommended.setVisibility(route.id.equals(comparison.recommendedId) ? View.VISIBLE : View.GONE);
            item.recommended.setText("DURATION_ETA_ONLY".equals(comparison.recommendationBasis) ? R.string.route_recommended_time
                : "SAFETY_LOWEST_RISK".equals(comparison.recommendationBasis)
                    ? (strictlyLowestRisk(route) ? R.string.route_recommended_least : R.string.route_recommended_risk)
                : "SINGLE_ROUTE".equals(comparison.recommendationBasis) ? R.string.route_only_option : R.string.recommended);
            item.duration.setText(getString(R.string.route_duration, (int) Math.ceil(route.durationSeconds / 60.0)));
            item.metrics.setText(getString(R.string.route_distance, route.distanceMeters / 1000.0));
            item.risk.setText(route.riskScore == null ? getString(R.string.route_score_pending) : getString(R.string.risk_value, route.riskScore));
            item.hazards.setText(route.riskScore == null ? getString(R.string.risk_missing) : route.verifiedCount + route.pendingCount == 0 ? getString(R.string.no_hazards)
                    : getString(R.string.hazard_counts, route.verifiedCount, route.pendingCount));
            item.hazards.setVisibility(route.riskScore != null && route.nearbyHazards == null ? View.VISIBLE : View.GONE);
            item.nearby.setText(nearbyText(route));
            item.reason.setVisibility(route.riskScore != null ? View.VISIBLE : View.GONE);
            item.reason.setText(route.reason.isEmpty() ? getString(R.string.no_reason) : route.reason);
            boolean active = route.id.equals(selected.id);
            item.getRoot().setSelected(active);
            if (route.id.equals(comparison.recommendedId)) item.duration.setTextColor(ContextCompat.getColor(requireContext(), R.color.primary));
            item.strip.show(route);
            item.strip.setVisibility(route.nearbyHazards == null ? View.GONE : View.VISIBLE);
            item.select.setText(active ? R.string.selected : R.string.view_route);
            item.select.setEnabled(!active);
            item.select.setOnClickListener(v -> select(route.id));
            item.getRoot().setOnClickListener(v -> { if (!route.id.equals(selected.id)) select(route.id); });
            binding.routeList.addView(item.getRoot());
        }
    }
    /** "Fewer recorded hazards" is only said when the score is really below every other route's. */
    private boolean strictlyLowestRisk(Route route) {
        for (Route other : comparison.routes)
            if (other != route && (route.riskScore == null || other.riskScore == null || other.riskScore <= route.riskScore)) return false;
        return comparison.routes.size() > 1;
    }
    private String nearbyText(Route route) {
        if (route.nearbyHazards == null) return getString(R.string.route_hazards_unavailable);
        int verified = 0;
        java.util.Map<String,Integer> types = new java.util.LinkedHashMap<>();
        for (com.comeforfood.saferoute.feature.map.Hazard h : route.nearbyHazards) {
            if (h.status == com.comeforfood.saferoute.feature.map.Hazard.Status.VERIFIED) verified++;
            types.put(h.title,types.getOrDefault(h.title,0)+1);
        }
        StringBuilder text = new StringBuilder(route.nearbyHazards.isEmpty() ? getString(R.string.no_hazards)
            : getString(R.string.hazard_counts,verified,route.nearbyHazards.size()-verified));
        for (java.util.Map.Entry<String,Integer> entry : types.entrySet())
            text.append("\n").append(entry.getKey()).append(": ").append(entry.getValue());
        return text.toString();
    }
    private void select(String id) {
        for (Route route : comparison.routes) if (route.id.equals(id)) { selected = route; model.selectRoute(id); break; }
        renderCards(); drawRoute();
    }
    private void drawRoute() {
        if (binding == null || map == null || comparison == null || comparison.routes.isEmpty()) return;
        Point a = null, b = null;
        try { a = Point.parse(model.origin()); b = Point.parse(model.destination()); } catch (IllegalArgumentException ignored) {}
        renderer.render(requireContext(), map, comparison, selected.id, a, b, this::select);
        hazardMarkers.render(requireContext(),map,selected.nearbyHazards == null
            ? java.util.Collections.emptyList() : selected.nearbyHazards);
        View mapView = binding.mapContainer;
        mapView.post(() -> {
            if (binding != null && binding.mapContainer == mapView && map != null && selected != null
                    && mapView.getWidth() > 0 && mapView.getHeight() > 0)
                renderer.fit(requireContext(), map, comparison);
        });
    }
    private int errorText(MapRoutingDataSource.Failure error) {
        switch (error) {
            case NOT_CONNECTED: return R.string.route_disconnected;
            case NETWORK: return R.string.route_network;
            case UNAUTHORIZED: return R.string.route_auth;
            case FORBIDDEN: return R.string.route_forbidden;
            case RATE_LIMITED: return R.string.route_limit;
            case INVALID_DATA: return R.string.route_invalid;
            default: return R.string.route_server;
        }
    }
    @Override public void onDestroyView() {
        if(model!=null&&!requireActivity().isChangingConfigurations())model.cancelRouteRequest();
        renderer.clear(); hazardMarkers.clear(); map = null; selected = null; comparison = null; mapAttached = false;
        binding = null; super.onDestroyView();
    }
}
