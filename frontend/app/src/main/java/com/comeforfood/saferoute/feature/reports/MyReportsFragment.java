package com.comeforfood.saferoute.feature.reports;

import android.content.res.ColorStateList;
import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.fragment.app.Fragment;
import com.comeforfood.saferoute.MainActivity;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.SafeRouteApp;
import com.comeforfood.saferoute.core.model.HazardLabel;
import com.comeforfood.saferoute.core.model.ReportDto;
import com.comeforfood.saferoute.core.network.ApiCalls;
import com.comeforfood.saferoute.databinding.FragmentMyReportsBinding;
import com.comeforfood.saferoute.databinding.ItemMyReportBinding;
import com.comeforfood.saferoute.feature.map.Hazard;
import com.comeforfood.saferoute.feature.map.HazardStyle;
import com.comeforfood.saferoute.feature.shared.AppNavigation;
import com.comeforfood.saferoute.feature.shared.DisplayText;
import java.util.ArrayList;
import java.util.List;

/** The signed-in user's own reports. Shows only server data; never sample cards. */
public class MyReportsFragment extends Fragment {
    private FragmentMyReportsBinding binding;
    private List<ReportDto.ReportResponse> reports = new ArrayList<>();

    @Nullable @Override
    public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup container, @Nullable Bundle saved) {
        binding = FragmentMyReportsBinding.inflate(inflater, container, false);
        return binding.getRoot();
    }

    @Override public void onViewCreated(@NonNull View view, @Nullable Bundle saved) {
        binding.btnBack.setOnClickListener(v -> AppNavigation.back(this));
        binding.myReportsRetry.setOnClickListener(v -> load());
        binding.btnStartFirstReport.setOnClickListener(v ->
                ((com.google.android.material.bottomnavigation.BottomNavigationView)
                        requireActivity().findViewById(R.id.navigation)).setSelectedItemId(R.id.nav_report));
        binding.chipGroupFilter.setOnCheckedStateChangeListener((group, ids) -> renderList());
        load();
    }

    private void load() {
        binding.myReportsRetry.setVisibility(View.GONE);
        binding.emptyState.setVisibility(View.GONE);
        binding.reportRows.removeAllViews();
        binding.reportsUnavailable.setText(R.string.my_reports_loading);
        com.comeforfood.saferoute.feature.shared.Skeleton.show(binding.reportSkeleton, R.layout.skeleton_row, 4);
        ApiCalls.enqueue(getViewLifecycleOwner(), ((SafeRouteApp) requireActivity().getApplication()).api().service.mine(), result -> {
            com.comeforfood.saferoute.feature.shared.Skeleton.hide(binding.reportSkeleton);
            reports = result;
            int verified = 0;
            for (ReportDto.ReportResponse r : result) if (ReportDto.STATUS_VERIFIED.equals(r.getStatus())) verified++;
            binding.reportsUnavailable.setText(getString(R.string.my_reports_summary, result.size(), verified));
            binding.reportsUnavailable.setVisibility(result.isEmpty() ? View.GONE : View.VISIBLE);
            binding.chipGroupFilter.setVisibility(result.isEmpty() ? View.GONE : View.VISIBLE);
            binding.emptyState.setVisibility(result.isEmpty() ? View.VISIBLE : View.GONE);
            renderList();
        }, error -> {
            com.comeforfood.saferoute.feature.shared.Skeleton.hide(binding.reportSkeleton);
            binding.reportsUnavailable.setText(error);
            binding.myReportsRetry.setVisibility(View.VISIBLE);
        });
    }

    private String selectedStatus() {
        int id = binding.chipGroupFilter.getCheckedChipId();
        if (id == R.id.chipFilterPending) return ReportDto.STATUS_PENDING;
        if (id == R.id.chipFilterVerified) return ReportDto.STATUS_VERIFIED;
        if (id == R.id.chipFilterRejected) return ReportDto.STATUS_REJECTED;
        return null;
    }

    private void renderList() {
        if (binding == null) return;
        binding.reportRows.removeAllViews();
        String status = selectedStatus();
        for (ReportDto.ReportResponse r : reports) {
            if (status != null && !status.equals(r.getStatus())) continue;
            ItemMyReportBinding row = ItemMyReportBinding.inflate(getLayoutInflater(), binding.reportRows, false);
            row.rowTitle.setText(HazardLabel.display(r.getCategoryUser()));
            StatusStyle.apply(row.rowStatus, r.getStatus());
            row.rowDot.setBackgroundTintList(ColorStateList.valueOf(
                    HazardStyle.severityColor(requireContext(), Hazard.Severity.parse(r.getSeverity()))));
            row.rowMeta.setText(getString(R.string.my_reports_meta, DisplayText.time(r.getCreatedAt()), r.getId()));
            String description = r.getDescription().trim();
            row.rowDescription.setVisibility(description.isEmpty() ? View.GONE : View.VISIBLE);
            row.rowDescription.setText(description);
            row.getRoot().setOnClickListener(v ->
                    ((MainActivity) requireActivity()).openFeatureFragment(ReportDetailFragment.at(r.getId())));
            binding.reportRows.addView(row.getRoot());
        }
        if (!reports.isEmpty() && binding.reportRows.getChildCount() == 0) {
            android.widget.TextView none = new android.widget.TextView(requireContext());
            none.setText(R.string.my_reports_filter_empty);
            none.setTextAppearance(R.style.TextAppearance_SafeRoute_BodyMedium);
            none.setTextColor(requireContext().getColor(R.color.muted));
            none.setPadding(0, dp(24), 0, 0);
            binding.reportRows.addView(none);
        }
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    @Override public void onDestroyView() { super.onDestroyView(); binding = null; }
}
