package com.comeforfood.saferoute.feature.profile;

import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.annotation.StringRes;
import androidx.fragment.app.Fragment;
import com.comeforfood.saferoute.MainActivity;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.SafeRouteApp;
import com.comeforfood.saferoute.core.model.ReportDto;
import com.comeforfood.saferoute.core.network.ApiCalls;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.databinding.FragmentProfileBinding;
import com.comeforfood.saferoute.feature.shared.AppNavigation;
import com.comeforfood.saferoute.feature.shared.FlowPageFragment;
import java.util.Locale;

/** Account home. Contribution counts come from the user's own reports; nothing is estimated. */
public class ProfileFragment extends Fragment {
    private FragmentProfileBinding binding;

    @Nullable @Override
    public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup container, @Nullable Bundle saved) {
        binding = FragmentProfileBinding.inflate(inflater, container, false);
        return binding.getRoot();
    }

    @Override public void onViewCreated(@NonNull View view, @Nullable Bundle saved) {
        SessionManager session = new SessionManager(requireContext());
        boolean signedIn = session.isLoggedIn();
        binding.btnBack.setOnClickListener(v -> AppNavigation.back(this));

        String name = session.getFullName().trim();
        String email = session.getEmail();
        binding.tvFullName.setText(signedIn ? (name.isEmpty() ? email : name) : getString(R.string.profile_guest_name));
        binding.tvEmail.setText(email);
        binding.tvEmail.setVisibility(signedIn && !name.isEmpty() ? View.VISIBLE : View.GONE);
        binding.avatarInitials.setVisibility(signedIn ? View.VISIBLE : View.GONE);
        if (!signedIn) ((ViewGroup.MarginLayoutParams) ((View) binding.tvFullName.getParent()).getLayoutParams()).setMarginStart(0);
        binding.avatarInitials.setText(initials(name.isEmpty() ? email : name));
        binding.tvRole.setVisibility(signedIn ? View.VISIBLE : View.GONE);
        binding.tvRole.setText(roleLabel(session.getRole()));

        binding.guestNote.setVisibility(signedIn ? View.GONE : View.VISIBLE);
        binding.btnAccount.setVisibility(signedIn ? View.GONE : View.VISIBLE);
        binding.btnAccount.setOnClickListener(v -> host().openFeatureFragment(new com.comeforfood.saferoute.feature.auth.LoginFragment()));
        binding.btnLogout.setVisibility(signedIn ? View.VISIBLE : View.GONE);
        binding.btnLogout.setOnClickListener(v -> host().logout());

        binding.btnMyReports.setOnClickListener(v -> AppNavigation.navigate(this, R.id.action_profile_to_myReports));
        binding.btnFeedback.setOnClickListener(v -> AppNavigation.navigate(this, R.id.action_profile_to_feedback));
        binding.btnSaved.setOnClickListener(v -> host().openFlow(FlowPageFragment.Page.SAVED));
        binding.btnNotifications.setOnClickListener(v -> host().openFlow(FlowPageFragment.Page.NOTIFICATIONS));
        binding.btnReviewer.setVisibility(session.isReviewerOrAdmin() ? View.VISIBLE : View.GONE);
        binding.btnReviewer.setOnClickListener(v -> AppNavigation.navigate(this, R.id.action_profile_to_reviewer));
        binding.btnSettings.setOnClickListener(v -> host().openFlow(FlowPageFragment.Page.SETTINGS));
        binding.btnPrivacy.setOnClickListener(v -> host().openFlow(FlowPageFragment.Page.PRIVACY));

        if (signedIn) loadStats();
    }

    /** Counts from GET /reports/mine. On failure the row simply stays hidden. */
    private void loadStats() {
        ApiCalls.enqueue(getViewLifecycleOwner(), ((SafeRouteApp) requireActivity().getApplication()).api().service.mine(), reports -> {
            if (binding == null) return;
            int verified = 0, pending = 0;
            for (ReportDto.ReportResponse r : reports) {
                if (ReportDto.STATUS_VERIFIED.equals(r.getStatus())) verified++;
                else if (ReportDto.STATUS_PENDING.equals(r.getStatus())) pending++;
            }
            binding.statSent.setText(String.valueOf(reports.size()));
            binding.statVerified.setText(String.valueOf(verified));
            binding.statPending.setText(String.valueOf(pending));
            binding.statsRow.setVisibility(View.VISIBLE);
        }, error -> { if (binding != null) binding.statsRow.setVisibility(View.GONE); });
    }

    static String initials(String value) {
        String[] parts = value.trim().split("[\\s@._-]+");
        StringBuilder out = new StringBuilder();
        if (parts.length > 0 && !parts[0].isEmpty()) out.appendCodePoint(parts[0].codePointAt(0));
        if (parts.length > 1 && !parts[parts.length - 1].isEmpty()) out.appendCodePoint(parts[parts.length - 1].codePointAt(0));
        return out.length() == 0 ? "?" : out.toString().toUpperCase(Locale.forLanguageTag("vi-VN"));
    }

    @StringRes private static int roleLabel(String role) {
        if ("ADMIN".equals(role)) return R.string.role_admin_label;
        if ("REVIEWER".equals(role)) return R.string.role_reviewer_label;
        return R.string.role_user_label;
    }

    private MainActivity host() { return (MainActivity) requireActivity(); }

    @Override public void onDestroyView() { super.onDestroyView(); binding = null; }
}
