package com.comeforfood.saferoute.feature.reports;

import android.content.res.ColorStateList;
import android.widget.TextView;
import androidx.core.content.ContextCompat;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.core.model.ReportDto;

/** Status pill styling shared by report screens: soft container, readable text colour. */
public final class StatusStyle {
    private StatusStyle() {}

    public static void apply(TextView pill, String status) {
        int text, container, label;
        if (ReportDto.STATUS_VERIFIED.equalsIgnoreCase(status)) {
            text = R.color.verified; container = R.color.verified_container; label = R.string.verified;
        } else if (ReportDto.STATUS_REJECTED.equalsIgnoreCase(status)) {
            text = R.color.error; container = R.color.rejected_container; label = R.string.status_rejected;
        } else if (ReportDto.STATUS_RESOLVED.equalsIgnoreCase(status)) {
            text = R.color.on_primary_container; container = R.color.primary_container; label = R.string.status_resolved;
        } else {
            text = R.color.warning; container = R.color.pending_container; label = R.string.pending;
        }
        pill.setText(label);
        pill.setTextColor(ContextCompat.getColor(pill.getContext(), text));
        pill.setBackgroundTintList(ColorStateList.valueOf(ContextCompat.getColor(pill.getContext(), container)));
    }
}
