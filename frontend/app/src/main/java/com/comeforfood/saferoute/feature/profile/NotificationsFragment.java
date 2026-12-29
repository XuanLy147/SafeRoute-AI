package com.comeforfood.saferoute.feature.profile;

import android.content.res.ColorStateList;
import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import androidx.annotation.NonNull;
import androidx.annotation.StringRes;
import androidx.fragment.app.Fragment;
import com.comeforfood.saferoute.MainActivity;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.SafeRouteApp;
import com.comeforfood.saferoute.core.model.HazardLabel;
import com.comeforfood.saferoute.core.model.NotificationDto;
import com.comeforfood.saferoute.core.model.ReportDto;
import com.comeforfood.saferoute.core.network.ApiCalls;
import com.comeforfood.saferoute.core.network.ApiService;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.databinding.FragmentFlowPageBinding;
import com.comeforfood.saferoute.databinding.ItemMyReportBinding;
import com.comeforfood.saferoute.feature.reports.ReportDetailFragment;
import com.comeforfood.saferoute.feature.reports.StatusStyle;
import com.comeforfood.saferoute.feature.shared.DisplayText;
import com.google.android.material.button.MaterialButton;

/** What reviewers decided about my reports. Read when opened; there is no push service. */
public class NotificationsFragment extends Fragment {
    private FragmentFlowPageBinding binding;

    @Override public View onCreateView(@NonNull LayoutInflater inflater, ViewGroup parent, Bundle saved) {
        binding = FragmentFlowPageBinding.inflate(inflater, parent, false);
        return binding.getRoot();
    }

    @Override public void onViewCreated(@NonNull View view, Bundle saved) {
        binding.flowTitle.setText(R.string.flow_notifications);
        binding.flowBack.setOnClickListener(v -> host().navigateBack());
        load();
    }

    private ApiService api() { return ((SafeRouteApp) requireActivity().getApplication()).api().service; }
    private MainActivity host() { return (MainActivity) requireActivity(); }

    private void load() {
        binding.flowActions.removeAllViews();
        if (!new SessionManager(requireContext()).isLoggedIn()) {
            binding.flowBody.setText(R.string.notifications_guest);
            action(R.string.profile_sign_in, () -> host().openFeatureFragment(new com.comeforfood.saferoute.feature.auth.LoginFragment()));
            return;
        }
        binding.flowBody.setText(R.string.notifications_loading);
        ApiCalls.enqueue(getViewLifecycleOwner(), api().notifications(50), this::show, error -> {
            binding.flowBody.setText(error);
            action(R.string.detail_retry, this::load);
        });
    }

    private void show(NotificationDto.Inbox inbox) {
        if (inbox.items == null || inbox.items.isEmpty()) {
            binding.flowBody.setText(R.string.notifications_empty);
            return;
        }
        binding.flowBody.setText(inbox.unread == 0 ? getString(R.string.notifications_all_read)
                : getResources().getQuantityString(R.plurals.notifications_unread, inbox.unread, inbox.unread));
        for (NotificationDto.Item n : inbox.items) {
            ItemMyReportBinding row = ItemMyReportBinding.inflate(getLayoutInflater(), binding.flowActions, false);
            row.rowTitle.setText(HazardLabel.display(n.category));
            StatusStyle.apply(row.rowStatus, n.kind);
            row.rowDot.setBackgroundTintList(ColorStateList.valueOf(requireContext().getColor(n.read ? R.color.outline : R.color.primary)));
            row.rowMeta.setText(getString(R.string.my_reports_meta, DisplayText.time(n.createdAt), String.valueOf(n.reportId)));
            row.rowDescription.setText(message(n.kind));
            row.getRoot().setContentDescription(getString(n.read ? R.string.notification_read : R.string.notification_new) + ". "
                    + row.rowTitle.getText() + ". " + row.rowDescription.getText() + " " + row.rowMeta.getText());
            row.getRoot().setOnClickListener(v -> host().openFeatureFragment(ReportDetailFragment.at(String.valueOf(n.reportId))));
            binding.flowActions.addView(row.getRoot());
        }
        // Newest first. Only what is on screen becomes read; one that arrives meanwhile stays new.
        if (inbox.unread > 0) ApiCalls.enqueue(getViewLifecycleOwner(), api().notificationsRead(inbox.items.get(0).id), r -> {}, e -> {});
    }

    @StringRes private static int message(String kind) {
        if (ReportDto.STATUS_VERIFIED.equals(kind)) return R.string.notification_verified;
        if (ReportDto.STATUS_RESOLVED.equals(kind)) return R.string.notification_resolved;
        return R.string.notification_rejected;
    }

    private void action(@StringRes int label, Runnable run) {
        MaterialButton b = (MaterialButton) getLayoutInflater().inflate(R.layout.item_secondary_button, binding.flowActions, false);
        b.setText(label);
        b.setIcon(null);
        b.setOnClickListener(v -> run.run());
        binding.flowActions.addView(b);
    }

    @Override public void onDestroyView() { binding = null; super.onDestroyView(); }
}
