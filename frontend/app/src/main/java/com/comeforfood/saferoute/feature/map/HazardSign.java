package com.comeforfood.saferoute.feature.map;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.DashPathEffect;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.drawable.Drawable;
import androidx.annotation.NonNull;
import com.comeforfood.saferoute.R;

/**
 * The warning triangle that stands for a recorded hazard on the map, on a route and in lists.
 * Verified: solid border and fill. Not verified: white inside, dashed border, so it never reads as
 * confirmed. Higher severity is larger, and high severity is filled red.
 */
public final class HazardSign extends Drawable {
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path triangle = new Path();
    private final int yellow, red, ink, size;
    private final boolean verified, high;

    public HazardSign(Context context, Hazard.Severity severity, boolean verified, float sizeDp) {
        yellow = context.getColor(R.color.sign_yellow);
        red = context.getColor(R.color.sign_red);
        ink = context.getColor(R.color.on_sign_yellow);
        this.verified = verified;
        high = severity == Hazard.Severity.HIGH;
        size = Math.round(sizeDp * context.getResources().getDisplayMetrics().density);
        setBounds(0, 0, size, size);
    }

    /** Size on the map in dp. An unrated hazard is drawn as medium. */
    public static float mapSize(Hazard.Severity severity) {
        return severity == Hazard.Severity.LOW ? 28 : severity == Hazard.Severity.HIGH ? 40 : 34;
    }

    @Override public void draw(@NonNull Canvas canvas) {
        float s = Math.min(getBounds().width(), getBounds().height());
        canvas.save();
        canvas.translate(getBounds().exactCenterX() - s / 2, getBounds().exactCenterY() - s / 2);
        float border = s * 0.11f;
        triangle.rewind();
        triangle.moveTo(s * 0.5f, s * 0.17f);
        triangle.lineTo(s * 0.87f, s * 0.81f);
        triangle.lineTo(s * 0.13f, s * 0.81f);
        triangle.close();
        paint.setStrokeJoin(Paint.Join.ROUND);
        paint.setStrokeCap(Paint.Cap.ROUND);
        // White edge: keeps the sign apart from any road or panel under it.
        paint.setPathEffect(null);
        paint.setStyle(Paint.Style.FILL_AND_STROKE);
        paint.setStrokeWidth(border * 2f);
        paint.setColor(0xFFFFFFFF);
        canvas.drawPath(triangle, paint);

        paint.setStyle(Paint.Style.FILL);
        paint.setColor(!verified ? 0xFFFFFFFF : high ? red : yellow);
        canvas.drawPath(triangle, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(border);
        paint.setColor(red);
        if (!verified) {
            paint.setStrokeCap(Paint.Cap.BUTT);
            paint.setPathEffect(new DashPathEffect(new float[]{s * 0.13f, s * 0.075f}, s * 0.05f));
        }
        canvas.drawPath(triangle, paint);

        paint.setPathEffect(null);
        paint.setStrokeCap(Paint.Cap.ROUND);
        paint.setColor(verified && high ? 0xFFFFFFFF : ink);
        paint.setStrokeWidth(s * 0.085f);
        canvas.drawLine(s * 0.5f, s * 0.41f, s * 0.5f, s * 0.56f, paint);
        paint.setStyle(Paint.Style.FILL);
        canvas.drawCircle(s * 0.5f, s * 0.69f, s * 0.05f, paint);
        canvas.restore();
    }

    @Override public int getIntrinsicWidth() { return size; }
    @Override public int getIntrinsicHeight() { return size; }
    @Override public void setAlpha(int alpha) { paint.setAlpha(alpha); }
    @Override public void setColorFilter(ColorFilter filter) { paint.setColorFilter(filter); }
    @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
}
