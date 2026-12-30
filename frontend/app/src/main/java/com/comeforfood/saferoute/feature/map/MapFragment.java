package com.comeforfood.saferoute.feature.map;

import android.annotation.SuppressLint;

import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.lifecycle.ViewModelProvider;
import com.comeforfood.saferoute.MainActivity;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.databinding.FragmentMapBinding;
import com.comeforfood.saferoute.databinding.ItemHazardBinding;
import com.comeforfood.saferoute.feature.shared.LocationAwareFragment;
import com.comeforfood.saferoute.feature.shared.MapsSupport;
import com.comeforfood.saferoute.feature.shared.Point;
import com.comeforfood.saferoute.feature.shared.MapRoutingDataSource;
import com.comeforfood.saferoute.feature.shared.MapRoutingViewModel;
import org.maplibre.android.camera.CameraUpdateFactory;
import org.maplibre.android.maps.MapLibreMap;
import org.maplibre.android.geometry.LatLng;
import java.util.Collections;
import java.util.List;

public class MapFragment extends LocationAwareFragment {
    private FragmentMapBinding binding;
    private MapRoutingViewModel model;
    private com.comeforfood.saferoute.feature.reports.ReportThumbs thumbs;
    private MapLibreMap map;
    private org.maplibre.android.annotations.Marker me;
    private final HazardMarkerRenderer markers = new HazardMarkerRenderer();
    private List<Hazard> visibleReports = Collections.emptyList();
    private boolean panelExpanded = true, panelInPortrait = true;
    private float panelTouchY;
    /** Every point is on the map; building hundreds of rows would only make it stutter. */
    private static final int LISTED = 50;
    private static final String PANEL_EXPANDED = "map.hazardPanelExpanded";

    @Nullable @Override public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup parent, @Nullable Bundle saved) {
        binding = FragmentMapBinding.inflate(inflater, parent, false); return binding.getRoot();
    }
    @Override public void onViewCreated(@NonNull View view, @Nullable Bundle saved) {
        if (saved != null) panelInPortrait = saved.getBoolean(PANEL_EXPANDED, true);
        // A phone on its side has no room for the open list: it would cover the search bar.
        panelExpanded = panelInPortrait && !landscape();
        configureHazardPanel();
        thumbs = new com.comeforfood.saferoute.feature.reports.ReportThumbs(this);
        model = new ViewModelProvider(requireActivity()).get(MapRoutingViewModel.class);
        boolean chosen = getArguments() != null && getArguments().containsKey("center.lat");
        Point start = chosen ? new Point(getArguments().getDouble("center.lat"), getArguments().getDouble("center.lon")) : new Point(10.7554, 106.6782);
        model.openAt(start);
        binding.verified.setChecked(model.verifiedOnly());
        binding.verified.setOnCheckedChangeListener((button, checked) -> updateFilters());
        binding.refresh.setOnClickListener(v -> model.refreshReports());
        binding.badgeNotification.setVisibility(View.GONE);
        binding.btnNotification.setOnClickListener(v -> ((MainActivity) requireActivity())
                .openFlow(com.comeforfood.saferoute.feature.shared.FlowPageFragment.Page.NOTIFICATIONS));
        loadUnread();
        binding.routes.setOnClickListener(v -> ((MainActivity) requireActivity()).openRoutes(null));
        binding.location.setOnClickListener(v -> useLocation(location -> {
            Point point = new Point(location.getLatitude(), location.getLongitude());
            model.selectEndpoint(true, getString(R.string.my_location), point);
            if (map == null) {
                binding.mapStatus.setVisibility(View.VISIBLE);
                binding.mapStatus.setText(getString(R.string.location_origin_saved, point.format()));
            }
            if (map != null) {
                map.animateCamera(CameraUpdateFactory.newLatLngZoom(new LatLng(location.getLatitude(), location.getLongitude()), 15f));
                showMe(point);
            }
        }));
        binding.searchArea.setOnClickListener(v -> ((MainActivity)requireActivity()).openFeatureFragment(MapFlowFragment.at("search",null)));
        binding.openFilters.setOnClickListener(v -> ((MainActivity)requireActivity()).openFeatureFragment(MapFlowFragment.at("filters",null)));
        binding.openNearby.setOnClickListener(v -> ((MainActivity)requireActivity()).openFeatureFragment(MapFlowFragment.at("nearby",null)));
        model.reports().observe(getViewLifecycleOwner(), this::render);
        binding.mapOverlay.addOnLayoutChangeListener((v, l, t, r, bottom, ol, ot, or, ob) -> { if (t != ot || bottom != ob) v.post(this::fitVisibleArea); });
        if (MapsSupport.configured(requireContext())) {
            binding.mapPlaceholder.setVisibility(View.GONE);
            MapsSupport.attach(this, R.id.map, ready -> {
                map = ready;
                fitVisibleArea();
                map.moveCamera(CameraUpdateFactory.newLatLngZoom(MapsSupport.latLng(start), chosen ? 16f : 13f));
                map.addOnCameraIdleListener(this::lookAtMap);
                lookAtMap();
                if (binding != null) binding.mapStatus.setText(R.string.map_ready);
                map.setOnMarkerClickListener(marker -> {
                    if (markers.hazard(marker) instanceof Hazard) {
                        map.animateCamera(CameraUpdateFactory.newLatLng(marker.getPosition()), 300, null);
                        preview((Hazard) markers.hazard(marker));
                        return true;
                    }
                    return false;
                });
                markers.render(requireContext(), map, visibleReports);
            });
        }
    }
    /** A dot where the phone was found, so an empty area still says where you are. */
    private void showMe(Point point) {
        if (me != null) me.remove();
        float density = getResources().getDisplayMetrics().density;
        int size = Math.round(26 * density);
        android.graphics.Bitmap dot = android.graphics.Bitmap.createBitmap(size, size, android.graphics.Bitmap.Config.ARGB_8888);
        android.graphics.Canvas canvas = new android.graphics.Canvas(dot);
        android.graphics.Paint paint = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
        float middle = size / 2f;
        paint.setColor(0x33000000); canvas.drawCircle(middle, middle, middle, paint);
        paint.setColor(0xFFFFFFFF); canvas.drawCircle(middle, middle, middle - density, paint);
        paint.setColor(requireContext().getColor(R.color.primary)); canvas.drawCircle(middle, middle, middle - 4 * density, paint);
        me = map.addMarker(new org.maplibre.android.annotations.MarkerOptions().position(MapsSupport.latLng(point)).title(getString(R.string.my_location))
                .icon(org.maplibre.android.annotations.IconFactory.getInstance(requireContext()).fromBitmap(dot)));
    }
    private void lookAtMap() {
        if (map == null || binding == null || binding.getRoot().getHeight() == 0) return;
        org.maplibre.android.geometry.LatLngBounds seen = map.getProjection().getVisibleRegion().latLngBounds;
        LatLng middle = map.getCameraPosition().target;
        if (middle == null) return;
        try { model.look(new com.comeforfood.saferoute.feature.shared.Area(seen.getLonWest(), seen.getLatSouth(), seen.getLonEast(), seen.getLatNorth()), new Point(middle.getLatitude(), middle.getLongitude())); }
        catch (IllegalArgumentException outsideTheWorld) { /* Nothing to ask for. */ }
    }
    /** The dot means real unread decisions; it stays hidden when that is unknown. */
    private void loadUnread() {
        if (!new com.comeforfood.saferoute.core.session.SessionManager(requireContext()).isVerified()) return;
        com.comeforfood.saferoute.core.network.ApiCalls.enqueue(getViewLifecycleOwner(),
                ((com.comeforfood.saferoute.SafeRouteApp) requireActivity().getApplication()).api().service.notifications(1), inbox -> {
            if (binding == null || inbox.unread <= 0) return;
            binding.badgeNotification.setVisibility(View.VISIBLE);
            binding.btnNotification.setContentDescription(getResources().getQuantityString(R.plurals.notifications_unread, inbox.unread, inbox.unread));
        }, error -> {});
    }
    /** The centre of the map is the centre of what is not covered by the search bar and the panel. */
    private void fitVisibleArea() {
        if (map == null || binding == null || binding.mapOverlay.getHeight() == 0) return;
        float density = getResources().getDisplayMetrics().density;
        int top = Math.round(130 * density), covered = binding.mapOverlay.getHeight();
        // Landscape or a small screen: keep a usable strip instead of an impossible padding.
        int bottom = Math.min(covered, Math.max(0, binding.getRoot().getHeight() - top - Math.round(80 * density)));
        if (java.util.Arrays.equals(map.getPadding(), new int[]{0, top, 0, bottom})) return;
        LatLng looking = map.getCameraPosition().target;
        map.setPadding(0, top, 0, bottom);
        // The padding alone does not move the picture: what was in the middle would slide under the panel.
        if (looking != null) map.moveCamera(CameraUpdateFactory.newLatLng(looking));
        map.getUiSettings().setAttributionMargins(8, 0, 0, bottom + Math.round(8 * density));
    }
    @SuppressLint("ClickableViewAccessibility")
    private void configureHazardPanel() {
        binding.hazardPanelToggle.setOnClickListener(v -> setPanelExpanded(!panelExpanded));
        binding.hazardPanelToggle.setOnTouchListener((v, event) -> {
            switch (event.getActionMasked()) {
                case android.view.MotionEvent.ACTION_DOWN:
                    panelTouchY = event.getRawY();
                    v.getParent().requestDisallowInterceptTouchEvent(true);
                    return true;
                case android.view.MotionEvent.ACTION_MOVE:
                    return true;
                case android.view.MotionEvent.ACTION_UP:
                    float delta = event.getRawY() - panelTouchY;
                    float threshold = android.view.ViewConfiguration.get(v.getContext()).getScaledTouchSlop();
                    if (Math.abs(delta) > threshold) setPanelExpanded(delta < 0);
                    else v.performClick();
                    v.getParent().requestDisallowInterceptTouchEvent(false);
                    return true;
                case android.view.MotionEvent.ACTION_CANCEL:
                    v.getParent().requestDisallowInterceptTouchEvent(false);
                    return true;
                default: return false;
            }
        });
        setPanelExpanded(panelExpanded);
    }
    private boolean landscape() {
        return getResources().getConfiguration().orientation == android.content.res.Configuration.ORIENTATION_LANDSCAPE;
    }
    private void setPanelExpanded(boolean expanded) {
        panelExpanded = expanded;
        if (!landscape()) panelInPortrait = expanded;
        binding.hazardPanelContent.setVisibility(expanded ? View.VISIBLE : View.GONE);
        binding.hazardPanelToggle.setRotation(expanded ? 0f : 180f);
        binding.hazardPanelToggle.setContentDescription(getString(expanded
                ? R.string.hazard_panel_collapse : R.string.hazard_panel_expand));
    }
    @Override public void onSaveInstanceState(@NonNull Bundle out) {
        super.onSaveInstanceState(out);
        out.putBoolean(PANEL_EXPANDED, panelInPortrait);
    }
    @Override public void onResume() { super.onResume(); model.refreshReports(); }
    private void updateFilters() {
        model.filters(model.category(), binding.verified.isChecked());
        render(model.reports().getValue());
    }
    private void render(MapRoutingViewModel.State<List<Hazard>> state) {
        if (binding == null || state == null) return;
        binding.loading.setVisibility(state.loading ? View.VISIBLE : View.GONE);
        binding.refresh.setEnabled(!state.loading);
        List<Hazard> before = visibleReports;
        visibleReports = state.data == null ? Collections.emptyList() : HazardFilter.apply(state.data, model.category(), model.verifiedOnly());
        if (state.loading) binding.status.setText(R.string.reports_loading);
        else if (state.error != null) binding.status.setText(state.error == MapRoutingDataSource.Failure.NOT_CONNECTED ? R.string.reports_disconnected : R.string.reports_error);
        else binding.status.setText(visibleReports.isEmpty() ? getString(model.filtered() ? R.string.reports_empty : R.string.reports_empty_area) : getString(R.string.reports_count, visibleReports.size()));
        if (!state.loading && state.data != null && state.data.size() >= MapRoutingDataSource.REPORT_LIMIT)
            binding.status.append("\n" + getString(R.string.reports_zoom_in));
        if (!visibleReports.isEmpty() && visibleReports.equals(before) && binding.reportList.getChildCount() > 0) return; // Same points, still loading.
        binding.reportList.removeAllViews();
        thumbs.clear();
        binding.reportScroll.setVisibility(visibleReports.isEmpty() ? View.GONE : View.VISIBLE);
        for (Hazard report : visibleReports.subList(0, Math.min(LISTED, visibleReports.size()))) {
            ItemHazardBinding item = ItemHazardBinding.inflate(getLayoutInflater(), binding.reportList, false);
            item.title.setText(report.title.isEmpty() ? report.type.label : report.title);
            String detail = getString(HazardStyle.severityLabel(report.severity));
            if (!report.description.trim().isEmpty()) detail += "\n" + report.description.trim();
            item.type.setText(detail);
            thumbs.show(item.thumb, report.imageUrl, report.severity, HazardStyle.verified(report));
            item.status.setText(HazardStyle.verified(report) ? R.string.verified : R.string.pending);
            item.status.setTextColor(HazardStyle.statusText(requireContext(), report));
            item.status.setBackgroundTintList(android.content.res.ColorStateList.valueOf(
                    HazardStyle.statusContainer(requireContext(), report)));
            item.getRoot().setOnClickListener(v -> preview(report));
            binding.reportList.addView(item.getRoot());
        }
        if (visibleReports.size() > LISTED) {
            android.widget.TextView rest = new android.widget.TextView(requireContext());
            rest.setText(getString(R.string.reports_listed, LISTED));
            rest.setTextAppearance(R.style.TextAppearance_SafeRoute_BodyMedium);
            rest.setTextColor(requireContext().getColor(R.color.muted));
            int side = Math.round(20 * getResources().getDisplayMetrics().density);
            rest.setPadding(side, side / 2, side, side);
            binding.reportList.addView(rest);
        }
        if (map != null) markers.render(requireContext(), map, visibleReports);
    }
    private void preview(Hazard hazard) {
        com.google.android.material.bottomsheet.BottomSheetDialog sheet =
                new com.google.android.material.bottomsheet.BottomSheetDialog(requireContext());
        com.comeforfood.saferoute.databinding.SheetHazardPreviewBinding view =
                com.comeforfood.saferoute.databinding.SheetHazardPreviewBinding.inflate(getLayoutInflater());
        boolean verified = HazardStyle.verified(hazard);
        view.previewTitle.setText(hazard.title.isEmpty() ? hazard.type.label : hazard.title);
        view.previewSeverity.setText(HazardStyle.severityLabel(hazard.severity));
        thumbs.show(view.previewPhoto, hazard.imageUrl, hazard.severity, verified);
        view.previewStatus.setText(verified ? R.string.verified : R.string.pending);
        view.previewStatus.setTextColor(HazardStyle.statusText(requireContext(), hazard));
        view.previewStatus.setBackgroundTintList(android.content.res.ColorStateList.valueOf(
                HazardStyle.statusContainer(requireContext(), hazard)));
        String description = hazard.description.trim();
        view.previewDescription.setVisibility(description.isEmpty() ? View.GONE : View.VISIBLE);
        view.previewDescription.setText(description);
        view.previewNote.setText(verified ? R.string.verified_note : R.string.pending_note);
        view.previewRoute.setOnClickListener(v -> { sheet.dismiss(); ((MainActivity) requireActivity()).openRoutes(hazard.point); });
        view.previewDetail.setOnClickListener(v -> {
            sheet.dismiss();
            ((MainActivity) requireActivity()).openFeatureFragment(
                    com.comeforfood.saferoute.feature.reports.ReportDetailFragment.at(hazard.id));
        });
        sheet.setContentView(view.getRoot());
        sheet.show();
    }
    @Override protected void onLocating(boolean loading) {
        if (binding != null) { binding.location.setEnabled(!loading); binding.location.setText(loading ? R.string.locating : R.string.my_location); }
    }
    @Override public void onDestroyView() {
        markers.clear(); me = null; map = null; binding = null; super.onDestroyView();
    }
}
