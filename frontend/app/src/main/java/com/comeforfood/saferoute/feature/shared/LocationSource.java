package com.comeforfood.saferoute.feature.shared;

import android.content.Context;
import android.location.Location;
import com.google.android.gms.tasks.CancellationTokenSource;
import java.util.function.Consumer;

/** Where the phone is. Answers once, with null when that cannot be found out. */
public interface LocationSource {
    CancellationTokenSource request(Context context, Consumer<Location> result);
}
