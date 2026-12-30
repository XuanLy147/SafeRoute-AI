package com.comeforfood.saferoute.feature.map;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import androidx.annotation.ColorInt;
import androidx.annotation.StringRes;
import androidx.core.content.ContextCompat;
import com.comeforfood.saferoute.R;

/** One place for how a hazard looks: severity colour/label, status pill colours, map marker. */
public final class HazardStyle {
    private HazardStyle() {}

    @ColorInt public static int severityColor(Context context, Hazard.Severity severity) {
        switch (severity) {
            case LOW: return ContextCompat.getColor(context, R.color.severity_low);
            case MEDIUM: return ContextCompat.getColor(context, R.color.severity_medium);
            case HIGH: return ContextCompat.getColor(context, R.color.severity_high);
            default: return ContextCompat.getColor(context, R.color.subtle);
        }
    }

    @StringRes public static int severityLabel(Hazard.Severity severity) {
        switch (severity) {
            case LOW: return R.string.severity_low_label;
            case MEDIUM: return R.string.severity_medium_label;
            case HIGH: return R.string.severity_high_label;
            default: return R.string.severity_unknown_label;
        }
    }

    public static boolean verified(Hazard hazard) { return hazard.status == Hazard.Status.VERIFIED; }

    @ColorInt public static int statusText(Context context, Hazard hazard) {
        return ContextCompat.getColor(context, verified(hazard) ? R.color.verified : R.color.warning);
    }

    @ColorInt public static int statusContainer(Context context, Hazard hazard) {
        return ContextCompat.getColor(context, verified(hazard) ? R.color.verified_container : R.color.pending_container);
    }

    /** Map marker: the warning sign, sized by severity. */
    public static Bitmap marker(Context context, Hazard hazard) {
        HazardSign sign = new HazardSign(context, hazard.severity, verified(hazard), HazardSign.mapSize(hazard.severity));
        Bitmap bitmap = Bitmap.createBitmap(sign.getIntrinsicWidth(), sign.getIntrinsicHeight(), Bitmap.Config.ARGB_8888);
        sign.draw(new Canvas(bitmap));
        return bitmap;
    }
}
