package com.comeforfood.saferoute.feature.report;

import android.content.Context;
import androidx.annotation.NonNull;
import androidx.work.Worker;
import androidx.work.WorkerParameters;
import com.comeforfood.saferoute.SafeRouteApp;
import com.comeforfood.saferoute.core.session.SessionManager;

public class ReportQueueWorker extends Worker {
    public ReportQueueWorker(@NonNull Context context, @NonNull WorkerParameters parameters) { super(context, parameters); }

    @NonNull @Override public Result doWork() {
        SessionManager session = new SessionManager(getApplicationContext());
        if (!session.isLoggedIn()) return Result.success(); // Scheduled again after sign-in.
        String token = session.getToken(), owner = session.getEmail();
        if (token == null || !token.equals(session.getToken())) return Result.retry(); // Another account signed in between.
        boolean again = ReportQueue.send(getApplicationContext(),
                ((SafeRouteApp) getApplicationContext()).api().service, owner, token);
        // A new token (password changed, other account) still has its own reports to send.
        boolean changed = session.isLoggedIn() && !token.equals(session.getToken());
        return again || changed ? Result.retry() : Result.success();
    }
}
