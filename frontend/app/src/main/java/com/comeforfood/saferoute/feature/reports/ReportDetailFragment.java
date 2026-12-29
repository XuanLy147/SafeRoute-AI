package com.comeforfood.saferoute.feature.reports;

import android.content.res.ColorStateList;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.annotation.NonNull;
import androidx.annotation.StringRes;
import androidx.core.content.ContextCompat;
import androidx.fragment.app.Fragment;
import com.comeforfood.saferoute.MainActivity;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.SafeRouteApp;
import com.comeforfood.saferoute.core.model.DetectionDto;
import com.comeforfood.saferoute.core.model.HazardLabel;
import com.comeforfood.saferoute.core.model.ReportDto;
import com.comeforfood.saferoute.core.network.ApiCalls;
import com.comeforfood.saferoute.core.network.ApiClient;
import com.comeforfood.saferoute.core.network.PrivateImage;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.databinding.FragmentReportDetailBinding;
import com.comeforfood.saferoute.feature.map.Hazard;
import com.comeforfood.saferoute.feature.map.HazardStyle;
import com.comeforfood.saferoute.feature.shared.DisplayText;
import com.comeforfood.saferoute.feature.shared.Point;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.snackbar.Snackbar;

/**
 * Report detail. Writes (vote, review) are never retried blindly: after an uncertain
 * failure the current server state is read before another submission is possible.
 */
public class ReportDetailFragment extends Fragment {
    private FragmentReportDetailBinding binding;
    private boolean pending;
    private String reasonText = "";

    public static ReportDetailFragment at(String id) {
        ReportDetailFragment f = new ReportDetailFragment();
        Bundle args = new Bundle();
        args.putString("id", id);
        f.setArguments(args);
        return f;
    }

    @Override public View onCreateView(@NonNull LayoutInflater inflater, ViewGroup parent, Bundle saved) {
        binding = FragmentReportDetailBinding.inflate(inflater, parent, false);
        return binding.getRoot();
    }

    @Override public void onViewCreated(@NonNull View view, Bundle saved) {
        if (saved != null) reasonText = saved.getString("reason", "");
        binding.detailBack.setOnClickListener(v -> host().navigateBack());
        binding.detailRetry.setOnClickListener(v -> load());
        binding.reviewReason.setText(reasonText);
        binding.reviewReason.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            public void onTextChanged(CharSequence s, int start, int before, int count) { reasonText = s.toString(); }
            public void afterTextChanged(Editable s) {}
        });
        binding.reviewApprove.setOnClickListener(v -> review("VERIFIED"));
        binding.reviewReject.setOnClickListener(v -> review("REJECTED"));
        binding.reviewResolve.setOnClickListener(v -> review(ReportDto.STATUS_RESOLVED));
        load();
    }

    private ApiClient client() { return ((SafeRouteApp) requireActivity().getApplication()).api(); }
    private MainActivity host() { return (MainActivity) requireActivity(); }
    private String id() { return requireArguments().getString("id"); }

    private void load() {
        binding.detailContent.setVisibility(View.GONE);
        binding.detailRetry.setVisibility(View.GONE);
        binding.detailMessage.setVisibility(View.GONE);
        binding.detailMessage.setText(R.string.detail_loading);
        com.comeforfood.saferoute.feature.shared.Skeleton.show(binding.detailSkeleton, R.layout.skeleton_detail, 1);
        ApiCalls.enqueue(getViewLifecycleOwner(), client().service.detail(id()), this::render, error -> {
            com.comeforfood.saferoute.feature.shared.Skeleton.hide(binding.detailSkeleton);
            binding.detailMessage.setVisibility(View.VISIBLE);
            binding.detailMessage.setText(error);
            binding.detailRetry.setVisibility(View.VISIBLE);
        });
    }

    private void render(ReportDto.ReportResponse r) {
        com.comeforfood.saferoute.feature.shared.Skeleton.hide(binding.detailSkeleton);
        binding.detailMessage.setVisibility(View.GONE);
        binding.detailContent.setVisibility(View.VISIBLE);

        Hazard.Severity severity = Hazard.Severity.parse(r.getSeverity());
        int filled = severity == Hazard.Severity.HIGH ? 3 : severity == Hazard.Severity.MEDIUM ? 2 : severity == Hazard.Severity.LOW ? 1 : 0;
        for (int i = 0; i < binding.severityBar.getChildCount(); i++)
            binding.severityBar.getChildAt(i).setBackgroundTintList(i < filled
                    ? ColorStateList.valueOf(HazardStyle.severityColor(requireContext(), severity)) : null);
        binding.detailSeverity.setText(HazardStyle.severityLabel(severity));
        StatusStyle.apply(binding.detailStatus, r.getStatus());
        binding.detailTitle.setText(HazardLabel.display(r.getCategoryUser()));
        binding.detailMeta.setText(getString(R.string.detail_meta, r.getId(), DisplayText.time(r.getCreatedAt())));
        String description = r.getDescription().trim();
        binding.detailDescription.setVisibility(description.isEmpty() ? View.GONE : View.VISIBLE);
        binding.detailDescription.setText(description);

        renderImage(r);
        renderFacts(r);
        renderVotes(r);
        renderCondition(r);

        SessionManager session = new SessionManager(requireContext());
        // The server refuses self-review; hide the form rather than offer a dead end.
        boolean undecided = ReportDto.STATUS_PENDING.equals(r.getStatus()), verified = ReportDto.STATUS_VERIFIED.equals(r.getStatus());
        boolean canReview = session.isReviewerOrAdmin() && (undecided || verified) && !r.isMine();
        binding.reviewArea.setVisibility(canReview ? View.VISIBLE : View.GONE);
        binding.reviewDecision.setVisibility(undecided ? View.VISIBLE : View.GONE);
        binding.reviewResolve.setVisibility(verified ? View.VISIBLE : View.GONE);
        binding.reviewReason.setHint(verified ? R.string.detail_resolve_hint : R.string.detail_review_hint);

        binding.historyList.removeAllViews();
        for (ReportDto.AuditLogEntry entry : r.getAuditLogs()) {
            String reason = entry.getReason() == null ? "" : entry.getReason().trim();
            historyRow(DisplayText.time(entry.getTimestamp()) + " · " + DisplayText.status(entry.getNewStatus()), reason);
        }
        binding.historyArea.setVisibility(binding.historyList.getChildCount() == 0 ? View.GONE : View.VISIBLE);
        setActions(!pending);
    }

    private void renderImage(ReportDto.ReportResponse r) {
        // The sheet overlaps the photo so its rounded corners show.
        ((ViewGroup.MarginLayoutParams) binding.detailContent.getLayoutParams()).topMargin = r.getImageUrl() == null ? 0 : -dp(22);
        if (r.getImageUrl() == null) { binding.detailImageCard.setVisibility(View.GONE); return; }
        binding.detailImageCard.setVisibility(View.VISIBLE);
        binding.detailImage.setVisibility(View.INVISIBLE);
        binding.detailImageStatus.setVisibility(View.VISIBLE);
        if (!new SessionManager(requireContext()).isLoggedIn()) { binding.detailImageStatus.setText(R.string.detail_photo_guest); return; }
        binding.detailImageStatus.setText(R.string.detail_photo_loading);
        PrivateImage.load(getViewLifecycleOwner(), client(), r.getImageUrl(), binding.detailImage, loaded -> {
            if (binding == null) return;
            binding.detailImage.setVisibility(loaded ? View.VISIBLE : View.INVISIBLE);
            binding.detailImageStatus.setVisibility(loaded ? View.GONE : View.VISIBLE);
            if (!loaded) binding.detailImageStatus.setText(R.string.detail_photo_unavailable);
        });
    }

    private void renderFacts(ReportDto.ReportResponse r) {
        binding.detailFacts.removeAllViews();
        TextView location = fact(R.string.detail_fact_location, getString(R.string.detail_fact_open_map));
        location.setTextColor(ContextCompat.getColor(requireContext(), R.color.primary));
        Point point = new Point(r.getLatitude(), r.getLongitude());
        ((View) location.getParent()).setOnClickListener(v -> host().openMapAt(point));
        ((View) location.getParent()).setBackgroundResource(resolve(android.R.attr.selectableItemBackground));
        DetectionDto best = null;
        if (r.getAiDetections() != null)
            for (DetectionDto d : r.getAiDetections()) if (best == null || d.getConfidence() > best.getConfidence()) best = d;
        fact(R.string.detail_fact_ai, best == null ? getString(R.string.detail_fact_ai_none)
                : getString(R.string.detail_fact_ai_value, best.getDisplayName(), Math.round(best.getConfidence() * 100)));
        if (best != null && r.getModelVersion() != null) fact(R.string.detail_fact_model, r.getModelVersion());
        if (r.getServerDetections() != null) {
            DetectionDto check = null;
            for (DetectionDto d : r.getServerDetections()) if (check == null || d.getConfidence() > check.getConfidence()) check = d;
            fact(R.string.detail_fact_server_ai, check == null ? getString(R.string.detail_fact_server_ai_none)
                    : getString(R.string.detail_fact_ai_value, check.getDisplayName(), Math.round(check.getConfidence() * 100)));
        }
    }

    private void renderVotes(ReportDto.ReportResponse r) {
        int support = r.getSupportVotes(), oppose = r.getOpposeVotes(), unsure = r.getUnsureVotes();
        int total = support + oppose + unsure;
        binding.voteSummary.setText(total == 0 ? getString(R.string.detail_votes_none)
                : getString(R.string.detail_votes_summary, support, oppose, unsure));
        weight(binding.voteBarSupport, support);
        weight(binding.voteBarOppose, oppose);
        weight(binding.voteBarRest, total == 0 ? 1 : unsure);
        binding.voteArea.removeAllViews();
        if (r.isMine()) note(binding.voteArea, getString(R.string.detail_vote_own));
        else if (!ReportDto.STATUS_PENDING.equals(r.getStatus()))
            note(binding.voteArea, getString(R.string.detail_vote_closed));
        else if (new SessionManager(requireContext()).isLoggedIn()) loadVote();
        else button(binding.voteArea, getString(R.string.detail_vote_login), true,
                () -> host().openFeatureFragment(new com.comeforfood.saferoute.feature.auth.LoginFragment()));
    }

    /** Roads change: anyone signed in can say what a verified hazard looks like now. */
    private void renderCondition(ReportDto.ReportResponse r) {
        LinearLayout area = binding.conditionArea;
        area.removeAllViews();
        boolean verified = ReportDto.STATUS_VERIFIED.equals(r.getStatus());
        area.setVisibility(verified || r.isExpired() ? View.VISIBLE : View.GONE);
        if (!verified) {
            if (r.isExpired()) note(area, getString(R.string.condition_expired_pending));
            return;
        }
        TextView title = new TextView(requireContext());
        title.setText(R.string.condition_title);
        title.setTextAppearance(R.style.TextAppearance_SafeRoute_TitleMedium);
        area.addView(title);
        if (r.getStillThereCount() + r.getFixedCount() > 0)
            note(area, getString(R.string.condition_counts, r.getStillThereCount(), r.getFixedCount()));
        if (r.getLastConfirmedAt() != null) note(area, getString(R.string.condition_last, DisplayText.time(r.getLastConfirmedAt())));
        if (r.isExpired()) note(area, getString(R.string.condition_expired));
        if (!new SessionManager(requireContext()).isLoggedIn()) { note(area, getString(R.string.condition_guest)); return; }
        LinearLayout row = new LinearLayout(requireContext());
        row.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.topMargin = dp(10);
        area.addView(row, p);
        // The sender cannot confirm their own report, but may say it has been repaired.
        if (!r.isMine()) conditionButton(row, R.id.conditionStill, R.string.condition_still, ReportDto.CONDITION_STILL_THERE, 0);
        conditionButton(row, R.id.conditionFixed, R.string.condition_fixed, ReportDto.CONDITION_FIXED, r.isMine() ? 0 : 8);
        note(area, getString(R.string.condition_note));
    }

    private void conditionButton(LinearLayout row, int id, @StringRes int label, String state, int startMargin) {
        // The two answers weigh the same to the reader, but "still there" is what most people come to say.
        MaterialButton b = (MaterialButton) getLayoutInflater().inflate(
                ReportDto.CONDITION_STILL_THERE.equals(state) ? R.layout.item_primary_button : R.layout.item_secondary_button, row, false);
        b.setId(id);
        b.setText(label);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, -2, 1f);
        p.setMarginStart(dp(startMargin));
        row.addView(b, p);
        b.setOnClickListener(v -> {
            if (pending) return;
            pending = true;
            setActions(false);
            ApiCalls.enqueueDetailed(getViewLifecycleOwner(), client().service.setCondition(id(), new ReportDto.Condition(state)), saved -> {
                pending = false;
                com.comeforfood.saferoute.feature.shared.Haptics.confirm(binding.conditionArea);
                getParentFragmentManager().setFragmentResult(MainActivity.REPORTS_CHANGED, new Bundle());
                Snackbar.make(binding.getRoot(), R.string.condition_saved, Snackbar.LENGTH_LONG).show();
                load();
            }, (code, error) -> {
                pending = false;
                Snackbar.make(binding.getRoot(), error, Snackbar.LENGTH_LONG).show();
                load();
            });
        });
    }

    private void loadVote() {
        LinearLayout target = binding.voteArea;
        target.removeAllViews();
        note(target, getString(R.string.detail_vote_checking));
        ApiCalls.enqueueDetailed(getViewLifecycleOwner(), client().service.myVote(id()), state -> {
            if (binding == null || binding.voteArea != target) return;
            target.removeAllViews();
            if (state.vote != null) {
                note(target, getString(R.string.detail_vote_done, voteLabel(state.vote)));
            } else {
                LinearLayout row = new LinearLayout(requireContext());
                row.setOrientation(LinearLayout.HORIZONTAL);
                target.addView(row, new LinearLayout.LayoutParams(-1, -2));
                voteButton(row, R.id.voteSupport, R.string.detail_vote_support, "SUPPORT", 0);
                voteButton(row, R.id.voteOppose, R.string.detail_vote_oppose, "OPPOSE", 8);
                voteButton(row, R.id.voteUnsure, R.string.detail_vote_unsure, "UNSURE", 8);
                note(target, getString(R.string.detail_vote_note));
            }
            setActions(!pending);
        }, (code, error) -> {
            if (binding == null || binding.voteArea != target) return;
            target.removeAllViews();
            note(target, getString(R.string.detail_vote_failed) + " " + error);
            button(target, getString(R.string.detail_vote_recheck), true, this::loadVote);
        });
    }

    private void voteButton(LinearLayout row, int id, @StringRes int label, String type, int startMargin) {
        MaterialButton b = (MaterialButton) getLayoutInflater().inflate(R.layout.item_secondary_button, row, false);
        b.setId(id);
        b.setText(label);
        b.setMaxLines(1);
        b.setPaddingRelative(dp(6), b.getPaddingTop(), dp(6), b.getPaddingBottom());
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, -2, 1f);
        p.setMarginStart(dp(startMargin));
        row.addView(b, p);
        b.setOnClickListener(v -> { if (!pending) vote(type); });
    }

    private void vote(String type) {
        pending = true;
        setActions(false);
        ApiCalls.enqueueDetailed(getViewLifecycleOwner(), client().service.vote(id(), new ReportDto.VoteRequest(type, null)), r -> {
            pending = false;
            com.comeforfood.saferoute.feature.shared.Haptics.confirm(binding.voteArea);
            load();
        }, (code, error) -> {
            pending = false;
            setActions(true);
            if (code == 409) {
                binding.voteArea.removeAllViews();
                note(binding.voteArea, getString(R.string.detail_vote_conflict));
                button(binding.voteArea, getString(R.string.detail_vote_recheck), true, this::loadVote);
            } else {
                Snackbar.make(binding.getRoot(), error, Snackbar.LENGTH_LONG).show();
                loadVote(); // A failed write may have committed. Read state before another submission.
            }
        });
    }

    private void review(String status) {
        String value = binding.reviewReason.getText().toString().trim();
        if (value.length() < 5) { binding.reviewReason.setError(getString(R.string.detail_review_short)); return; }
        if (pending) return;
        pending = true;
        setActions(false);
        ApiCalls.enqueueDetailed(getViewLifecycleOwner(), client().service.review(id(), new ReportDto.ReviewDecisionRequest(status, value, null)), r -> {
            pending = false;
            com.comeforfood.saferoute.feature.shared.Haptics.confirm(binding.reviewArea);
            reasonText = "";
            binding.reviewReason.setText("");
            getParentFragmentManager().setFragmentResult(MainActivity.REPORTS_CHANGED, new Bundle());
            load();
        }, (code, error) -> {
            pending = false;
            // Keep the reason; read the current state before allowing another decision.
            Snackbar.make(binding.getRoot(), code == 409 ? getString(R.string.detail_review_conflict) : error, Snackbar.LENGTH_LONG).show();
            load();
        });
    }

    // ---- small view helpers -------------------------------------------------------------

    private TextView fact(@StringRes int label, String value) {
        LinearLayout row = new LinearLayout(requireContext());
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setMinimumHeight(dp(48));
        if (binding.detailFacts.getChildCount() > 0) {
            View divider = new View(requireContext());
            divider.setBackgroundColor(ContextCompat.getColor(requireContext(), R.color.soft_line));
            binding.detailFacts.addView(divider, new LinearLayout.LayoutParams(-1, Math.max(1, dp(1) / 2)));
        }
        TextView name = new TextView(requireContext());
        name.setText(label);
        name.setTextAppearance(R.style.TextAppearance_SafeRoute_BodyMedium);
        name.setTextColor(ContextCompat.getColor(requireContext(), R.color.muted));
        row.addView(name, new LinearLayout.LayoutParams(dp(104), -2));
        TextView content = new TextView(requireContext());
        content.setText(value);
        content.setTextAppearance(R.style.TextAppearance_SafeRoute_BodyMedium);
        content.setTextColor(ContextCompat.getColor(requireContext(), R.color.ink));
        content.setGravity(Gravity.END);
        row.addView(content, new LinearLayout.LayoutParams(0, -2, 1f));
        binding.detailFacts.addView(row, new LinearLayout.LayoutParams(-1, -2));
        return content;
    }

    private void historyRow(String head, String body) {
        LinearLayout item = new LinearLayout(requireContext());
        item.setOrientation(LinearLayout.VERTICAL);
        item.setPadding(0, dp(10), 0, dp(10));
        TextView h = new TextView(requireContext());
        h.setText(head);
        h.setTextAppearance(R.style.TextAppearance_SafeRoute_LabelMedium);
        h.setTextColor(ContextCompat.getColor(requireContext(), R.color.ink));
        item.addView(h);
        if (!body.isEmpty()) {
            TextView b = new TextView(requireContext());
            b.setText(body);
            b.setTextAppearance(R.style.TextAppearance_SafeRoute_BodyMedium);
            b.setTextColor(ContextCompat.getColor(requireContext(), R.color.muted));
            b.setPadding(0, dp(2), 0, 0);
            item.addView(b);
        }
        binding.historyList.addView(item);
    }

    private void note(LinearLayout parent, String text) {
        TextView v = new TextView(requireContext());
        v.setText(text);
        v.setTextAppearance(R.style.TextAppearance_SafeRoute_BodySmall);
        v.setTextColor(ContextCompat.getColor(requireContext(), R.color.muted));
        v.setPadding(0, dp(10), 0, 0);
        parent.addView(v);
    }

    private void button(LinearLayout parent, String text, boolean secondary, Runnable run) {
        MaterialButton b = (MaterialButton) getLayoutInflater().inflate(
                secondary ? R.layout.item_secondary_button : R.layout.item_primary_button, parent, false);
        b.setText(text);
        b.setIcon(null);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.topMargin = dp(8);
        parent.addView(b, p);
        b.setOnClickListener(v -> { if (!pending) run.run(); });
    }

    private void weight(View view, int value) {
        LinearLayout.LayoutParams p = (LinearLayout.LayoutParams) view.getLayoutParams();
        p.weight = value;
        view.setLayoutParams(p);
    }

    private String voteLabel(String value) {
        return getString("SUPPORT".equals(value) ? R.string.detail_vote_support
                : "OPPOSE".equals(value) ? R.string.detail_vote_oppose : R.string.detail_vote_unsure);
    }

    private void setActions(boolean enabled) {
        setEnabled(binding.voteArea, enabled);
        setEnabled(binding.conditionArea, enabled);
        setEnabled(binding.reviewArea, enabled);
    }

    private void setEnabled(View view, boolean enabled) {
        view.setEnabled(enabled);
        if (view instanceof ViewGroup)
            for (int i = 0; i < ((ViewGroup) view).getChildCount(); i++) setEnabled(((ViewGroup) view).getChildAt(i), enabled);
    }

    private int resolve(int attr) {
        android.util.TypedValue value = new android.util.TypedValue();
        requireContext().getTheme().resolveAttribute(attr, value, true);
        return value.resourceId;
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    @Override public void onSaveInstanceState(@NonNull Bundle out) { super.onSaveInstanceState(out); out.putString("reason", reasonText); }
    @Override public void onDestroyView() { binding = null; pending = false; super.onDestroyView(); }
}
