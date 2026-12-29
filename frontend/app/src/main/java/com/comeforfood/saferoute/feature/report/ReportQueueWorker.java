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
        boolean again = ReportQueue.send(getApplicationContext(),
                ((SafeRouteApp) getApplicationContext()).api().service, session.getEmail());
        return again ? Result.retry() : Result.success();
    }
}
