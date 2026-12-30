package com.comeforfood.saferoute.feature.reports;

import android.graphics.Bitmap;
import android.graphics.Rect;
import android.util.LruCache;
import android.view.View;
import android.view.ViewTreeObserver;
import android.widget.ImageView;
import androidx.fragment.app.Fragment;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.SafeRouteApp;
import com.comeforfood.saferoute.core.network.PrivateImage;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.feature.map.Hazard;
import com.comeforfood.saferoute.feature.map.HazardSign;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

/**
 * Small photos in report lists. A photo is fetched only when its row is on screen and is kept in
 * memory for the current session only. Guests, missing and failed photos show the warning sign.
 */
public final class ReportThumbs {
    private static final int SIDE = 256;
    private static final LruCache<String, Bitmap> CACHE = new LruCache<String, Bitmap>(8 * 1024 * 1024) {
        @Override protected int sizeOf(String key, Bitmap value) { return value.getByteCount(); }
    };
    private static final class Waiting {
        final ImageView view; final String url;
        Waiting(ImageView view, String url) { this.view = view; this.url = url; }
    }
    private final Fragment owner;
    private final List<Waiting> waiting = new ArrayList<>();

    /** Create once per view, in onViewCreated. */
    public ReportThumbs(Fragment owner) {
        this.owner = owner;
        ViewTreeObserver.OnGlobalLayoutListener laidOut = this::loadVisible;
        ViewTreeObserver.OnScrollChangedListener scrolled = this::loadVisible;
        View.OnAttachStateChangeListener attached = new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) {
                v.getViewTreeObserver().addOnGlobalLayoutListener(laidOut);
                v.getViewTreeObserver().addOnScrollChangedListener(scrolled);
            }
            @Override public void onViewDetachedFromWindow(View v) {
                waiting.clear();
                v.getViewTreeObserver().removeOnGlobalLayoutListener(laidOut);
                v.getViewTreeObserver().removeOnScrollChangedListener(scrolled);
            }
        };
        View root = owner.requireView();
        root.addOnAttachStateChangeListener(attached);
        if (root.isAttachedToWindow()) attached.onViewAttachedToWindow(root); // FragmentManager adds the view first.
    }

    /** Call before filling the list again. */
    public void clear() { waiting.clear(); }

    public void show(ImageView view, String url, Hazard.Severity severity, boolean verified) {
        sign(view, severity, verified);
        if (url == null || !new SessionManager(owner.requireContext()).isLoggedIn()) return;
        Bitmap cached = CACHE.get(key(url));
        if (cached != null) photo(view, cached);
        else {
            waiting.add(new Waiting(view, url));
            view.post(this::loadVisible); // A sheet is another window: the screen's own layout never reports it.
        }
    }

    public static void sign(ImageView view, Hazard.Severity severity, boolean verified) {
        view.setScaleType(ImageView.ScaleType.CENTER);
        view.setImageDrawable(new HazardSign(view.getContext(), severity, verified, 36));
        view.setClipToOutline(true);
    }

    private static void photo(ImageView view, Bitmap bitmap) {
        view.setScaleType(ImageView.ScaleType.CENTER_CROP);
        view.setImageBitmap(bitmap);
    }

    private void loadVisible() {
        Rect seen = new Rect();
        for (Iterator<Waiting> rows = waiting.iterator(); rows.hasNext(); ) {
            Waiting row = rows.next();
            if (!row.view.isShown() || !row.view.getGlobalVisibleRect(seen)) continue;
            rows.remove();
            String key = key(row.url);
            PrivateImage.bitmap(owner.getViewLifecycleOwner(), ((SafeRouteApp) owner.requireActivity().getApplication()).api(), row.url, SIDE, bitmap -> {
                if (bitmap == null) return;
                CACHE.put(key, bitmap);
                photo(row.view, bitmap);
            });
        }
    }

    private String key(String url) { return new SessionManager(owner.requireContext()).generation() + " " + url; }
}
