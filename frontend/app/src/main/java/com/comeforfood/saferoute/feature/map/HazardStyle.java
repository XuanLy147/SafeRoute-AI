package com.comeforfood.saferoute.feature.map;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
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

    /**
     * Marker bitmap. Verified: solid severity colour with a white ring. Unverified: white
     * centre, severity-coloured ring — visibly lighter, so it never reads as confirmed.
     */
    public static Bitmap marker(Context context, Hazard hazard) {
        float density = context.getResources().getDisplayMetrics().density;
        int size = Math.round(26 * density);
        float center = size / 2f;
        int color = severityColor(context, hazard.severity == Hazard.Severity.UNKNOWN
                ? Hazard.Severity.MEDIUM : hazard.severity);
        Bitmap bitmap = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(bitmap);
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        paint.setColor(0x33000000);
        canvas.drawCircle(center, center + density, center - density, paint);
        paint.setColor(0xFFFFFFFF);
        canvas.drawCircle(center, center, center - 1.5f * density, paint);
        paint.setColor(color);
        if (verified(hazard)) {
            canvas.drawCircle(center, center, center - 4.5f * density, paint);
        } else {
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(3f * density);
            canvas.drawCircle(center, center, center - 6f * density, paint);
            paint.setStyle(Paint.Style.FILL);
            canvas.drawCircle(center, center, 2.5f * density, paint);
        }
        return bitmap;
    }
}
