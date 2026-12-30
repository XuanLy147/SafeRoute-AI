package com.comeforfood.saferoute.feature.reports;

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
import com.comeforfood.saferoute.feature.report.ReportQueue;
import com.comeforfood.saferoute.feature.shared.AppNavigation;
import com.comeforfood.saferoute.feature.shared.DisplayText;
import java.util.ArrayList;
import java.util.List;

/** The signed-in user's own reports. Shows only server data; never sample cards. */
public class MyReportsFragment extends Fragment {
    private FragmentMyReportsBinding binding;
    private ReportThumbs thumbs;
    private static final int PAGE = 30;
    private List<ReportDto.ReportResponse> reports = new ArrayList<>();

    @Nullable @Override
    public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup container, @Nullable Bundle saved) {
        binding = FragmentMyReportsBinding.inflate(inflater, container, false);
        return binding.getRoot();
    }

    @Override public void onViewCreated(@NonNull View view, @Nullable Bundle saved) {
        binding.btnBack.setOnClickListener(v -> AppNavigation.back(this));
        binding.myReportsRetry.setOnClickListener(v -> load());
        binding.myReportsMore.setOnClickListener(v -> loadOlder());
        binding.btnStartFirstReport.setOnClickListener(v ->
                ((com.google.android.material.bottomnavigation.BottomNavigationView)
                        requireActivity().findViewById(R.id.navigation)).setSelectedItemId(R.id.nav_report));
        binding.chipGroupFilter.setOnCheckedStateChangeListener((group, ids) -> renderList());
        thumbs = new ReportThumbs(this);
        renderQueue();
        if (binding.queuedRows.getChildCount() > 0) watchQueue();
        load();
    }

    /** Reload once the background sender has finished a run. */
    private void watchQueue() {
        final boolean[] working = {false};
        androidx.work.WorkManager.getInstance(requireContext()).getWorkInfosForUniqueWorkLiveData(ReportQueue.WORK)
                .observe(getViewLifecycleOwner(), runs -> {
            boolean busy = false;
            for (androidx.work.WorkInfo run : runs) busy |= run.getState() == androidx.work.WorkInfo.State.RUNNING;
            if (working[0] && !busy) { renderQueue(); load(); }
            working[0] = busy;
        });
    }

    private void renderQueue() {
        binding.queuedRows.removeAllViews();
        String owner = new com.comeforfood.saferoute.core.session.SessionManager(requireContext()).getEmail();
        for (ReportQueue.Item item : ReportQueue.items(requireContext(), owner)) {
            ItemMyReportBinding row = ItemMyReportBinding.inflate(getLayoutInflater(), binding.queuedRows, false);
            row.getRoot().setId(R.id.queuedReport);
            row.rowTitle.setText(HazardLabel.display(item.report.getCategoryUser()));
            StatusStyle.apply(row.rowStatus, item.problem == null ? ReportDto.STATUS_PENDING : ReportDto.STATUS_REJECTED);
            row.rowStatus.setText(item.problem == null ? R.string.queue_waiting : R.string.queue_problem);
            ReportThumbs.sign(row.rowPhoto, Hazard.Severity.parse(item.report.getSeverity()), false);
            row.rowMeta.setText(DisplayText.time(item.report.getObservedAt()));
            row.rowDescription.setText(item.problem == null ? getString(R.string.queue_waiting_note) : item.problem);
            row.getRoot().setOnClickListener(v -> new com.google.android.material.dialog.MaterialAlertDialogBuilder(requireContext())
                    .setTitle(row.rowTitle.getText()).setMessage(row.rowDescription.getText())
                    .setPositiveButton(R.string.queue_retry, (d, w) -> {
                        try { ReportQueue.retry(requireContext(), item); } catch (java.io.IOException e) { return; }
                        renderQueue();
                        watchQueue();
                    })
                    .setNegativeButton(R.string.queue_delete, (d, w) -> {
                        ReportQueue.remove(requireContext(), item.id);
                        renderQueue();
                    })
                    .setNeutralButton(R.string.queue_close, null).show());
            binding.queuedRows.addView(row.getRoot());
        }
    }

    private void load() {
        binding.myReportsRetry.setVisibility(View.GONE);
        binding.myReportsMore.setVisibility(View.GONE);
        binding.emptyState.setVisibility(View.GONE);
        binding.reportRows.removeAllViews();
        binding.reportsUnavailable.setText(R.string.my_reports_loading);
        com.comeforfood.saferoute.feature.shared.Skeleton.show(binding.reportSkeleton, R.layout.skeleton_row, 4);
        ApiCalls.enqueue(getViewLifecycleOwner(), ((SafeRouteApp) requireActivity().getApplication()).api().service.mine(0, PAGE), result -> {
            com.comeforfood.saferoute.feature.shared.Skeleton.hide(binding.reportSkeleton);
            reports = new ArrayList<>(result);
            summarise(result.size() == PAGE);
            binding.reportsUnavailable.setVisibility(result.isEmpty() ? View.GONE : View.VISIBLE);
            binding.chipGroupFilter.setVisibility(result.isEmpty() ? View.GONE : View.VISIBLE);
            binding.emptyState.setVisibility(result.isEmpty() && binding.queuedRows.getChildCount() == 0 ? View.VISIBLE : View.GONE);
            renderList();
        }, error -> {
            com.comeforfood.saferoute.feature.shared.Skeleton.hide(binding.reportSkeleton);
            binding.reportsUnavailable.setText(error);
            binding.myReportsRetry.setVisibility(View.VISIBLE);
        });
    }

    private void summarise(boolean more) {
        int verified = 0;
        for (ReportDto.ReportResponse r : reports) if (ReportDto.STATUS_VERIFIED.equals(r.getStatus())) verified++;
        binding.reportsUnavailable.setText(getString(more ? R.string.my_reports_summary_part : R.string.my_reports_summary, reports.size(), verified));
        binding.myReportsMore.setVisibility(more ? View.VISIBLE : View.GONE);
        binding.myReportsMore.setEnabled(true);
    }

    private void loadOlder() {
        binding.myReportsMore.setEnabled(false);
        List<ReportDto.ReportResponse> before = reports;
        ApiCalls.enqueue(getViewLifecycleOwner(), ((SafeRouteApp) requireActivity().getApplication()).api().service.mine(before.size(), PAGE), older -> {
            if (reports != before) return; // The list was loaded afresh in the meantime.
            java.util.Set<String> known = new java.util.HashSet<>();
            for (ReportDto.ReportResponse r : reports) known.add(r.getId());
            for (ReportDto.ReportResponse r : older) if (known.add(r.getId())) reports.add(r);
            summarise(older.size() == PAGE);
            renderList();
        }, error -> {
            binding.myReportsMore.setEnabled(true);
            com.google.android.material.snackbar.Snackbar.make(binding.getRoot(), error, com.google.android.material.snackbar.Snackbar.LENGTH_LONG).show();
        });
    }

    private String selectedStatus() {
        int id = binding.chipGroupFilter.getCheckedChipId();
        if (id == R.id.chipFilterPending) return ReportDto.STATUS_PENDING;
        if (id == R.id.chipFilterVerified) return ReportDto.STATUS_VERIFIED;
        if (id == R.id.chipFilterResolved) return ReportDto.STATUS_RESOLVED;
        if (id == R.id.chipFilterRejected) return ReportDto.STATUS_REJECTED;
        return null;
    }

    private void renderList() {
        if (binding == null) return;
        binding.reportRows.removeAllViews();
        thumbs.clear();
        String status = selectedStatus();
        for (ReportDto.ReportResponse r : reports) {
            if (status != null && !status.equals(r.getStatus())) continue;
            ItemMyReportBinding row = ItemMyReportBinding.inflate(getLayoutInflater(), binding.reportRows, false);
            row.rowTitle.setText(HazardLabel.display(r.getCategoryUser()));
            StatusStyle.apply(row.rowStatus, r.getStatus());
            thumbs.show(row.rowPhoto, r.getImageUrl(), Hazard.Severity.parse(r.getSeverity()),
                    ReportDto.STATUS_VERIFIED.equals(r.getStatus()));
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
