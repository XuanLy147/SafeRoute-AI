package com.comeforfood.saferoute.feature.routing;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.util.AttributeSet;
import android.view.View;
import androidx.annotation.Nullable;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.feature.map.Hazard;
import com.comeforfood.saferoute.feature.map.HazardSign;
import java.util.ArrayList;
import java.util.List;

/** A stretch of road from start to end with a sign where each recorded hazard lies. */
public class RoadStripView extends View {
    private static final float ROAD_DP = 16, SIGN_DP = 28;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final List<Double> positions = new ArrayList<>();
    private final List<HazardSign> signs = new ArrayList<>();
    private boolean onSign;

    public RoadStripView(Context context, @Nullable AttributeSet attrs) {
        super(context, attrs);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO); // The card says the same in words.
    }

    public void show(Route route, boolean onSign) {
        this.onSign = onSign;
        positions.clear();
        signs.clear();
        if (route.nearbyHazards != null) for (Hazard hazard : route.nearbyHazards) {
            positions.add(RouteProgress.along(route.points, hazard.point));
            signs.add(new HazardSign(getContext(), hazard.severity, hazard.status == Hazard.Status.VERIFIED, SIGN_DP));
        }
        invalidate();
    }

    @Override protected void onMeasure(int widthSpec, int heightSpec) {
        setMeasuredDimension(getDefaultSize(0, widthSpec), Math.round(dp(SIGN_DP + 2)));
    }

    @Override protected void onDraw(Canvas canvas) {
        float width = getWidth(), middle = getHeight() / 2f, half = dp(ROAD_DP) / 2;
        paint.setColor(getContext().getColor(onSign ? R.color.road_on_sign : R.color.road));
        canvas.drawRoundRect(0, middle - half, width, middle + half, dp(6), dp(6), paint);
        paint.setColor(0xE6FFFFFF);
        // Whole dashes only, spread evenly, so the line never ends in a stump.
        float dash = dp(10), space = width - dp(20);
        int count = Math.max(1, (int) (space / dp(20)));
        float step = (space - dash) / Math.max(1, count - 1);
        for (int i = 0; i < count; i++) {
            float x = dp(10) + i * step;
            canvas.drawRect(x, middle - dp(1), x + dash, middle + dp(1), paint);
        }
        float sign = dp(SIGN_DP);
        for (int i = 0; i < signs.size(); i++) {
            canvas.save();
            canvas.translate((float) (positions.get(i) * (width - sign)), middle - sign / 2);
            signs.get(i).draw(canvas);
            canvas.restore();
        }
    }

    private float dp(float value) { return value * getResources().getDisplayMetrics().density; }
}
