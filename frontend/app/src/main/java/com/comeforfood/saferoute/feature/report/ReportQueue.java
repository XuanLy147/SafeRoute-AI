package com.comeforfood.saferoute.feature.report;

import android.content.Context;
import androidx.work.BackoffPolicy;
import androidx.work.Constraints;
import androidx.work.ExistingWorkPolicy;
import androidx.work.NetworkType;
import androidx.work.OneTimeWorkRequest;
import androidx.work.WorkManager;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.core.model.ReportDto;
import com.comeforfood.saferoute.core.network.ApiCalls;
import com.comeforfood.saferoute.core.network.ApiService;
import com.comeforfood.saferoute.core.network.ImageUpload;
import com.google.gson.Gson;
import com.google.gson.JsonObject;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.TimeUnit;
import retrofit2.Response;

/**
 * Finished reports waiting for a connection, kept in the app's private storage.
 * Sending is safe to repeat: every report carries its own id and the server saves it once.
 * A report is only ever sent by the account that wrote it.
 */
public final class ReportQueue {
    public static final String WORK = "report-queue";
    private static final Object FILES = new Object(), SENDING = new Object();
    private static final Gson GSON = new Gson();

    private ReportQueue() {}

    public static final class Item {
        public String id;
        public String owner;
        public ReportDto.CreateRequest report;
        /** Set when the server refused it: it needs the user, not another try. */
        public String problem;
    }

    public static void add(Context context, String owner, ReportDto.CreateRequest report, byte[] jpeg) throws IOException {
        if (owner == null || owner.isEmpty() || report.getClientRequestId() == null) throw new IOException("Incomplete report");
        Item item = new Item();
        item.id = report.getClientRequestId();
        item.owner = owner;
        item.report = report;
        synchronized (FILES) {
            Files.write(photo(context, item.id).toPath(), jpeg);
            save(context, item); // Last: an item without its photo never appears.
        }
    }

    public static List<Item> items(Context context, String owner) {
        List<Item> found = new ArrayList<>();
        synchronized (FILES) {
            File[] files = folder(context).listFiles((dir, name) -> name.endsWith(".json"));
            if (files == null) return found;
            for (File file : files) {
                try {
                    Item item = GSON.fromJson(new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8), Item.class);
                    if (item != null && item.id != null && item.report != null && item.owner.equals(owner)) found.add(item);
                } catch (IOException | RuntimeException damaged) { /* Skip it; never block the others. */ }
            }
        }
        found.sort(Comparator.comparing(i -> String.valueOf(i.report.getObservedAt())));
        return found;
    }

    public static boolean isEmpty(Context context) {
        String[] files = folder(context).list((dir, name) -> name.endsWith(".json"));
        return files == null || files.length == 0;
    }

    public static void remove(Context context, String id) {
        synchronized (FILES) {
            entry(context, id).delete();
            photo(context, id).delete();
        }
    }

    public static void removeAll(Context context, String owner) {
        for (Item item : items(context, owner)) remove(context, item.id);
    }

    public static void retry(Context context, Item item) throws IOException {
        item.problem = null;
        item.report.setImageId(null); // The server may have dropped a photo that was never used.
        synchronized (FILES) {
            if (!entry(context, item.id).exists()) return; // Sent or deleted meanwhile.
            save(context, item);
        }
        schedule(context);
    }

    /** Sends when a network is available, also after the app or the phone restarts. */
    public static void schedule(Context context) {
        if (isEmpty(context)) return;
        OneTimeWorkRequest work = new OneTimeWorkRequest.Builder(ReportQueueWorker.class)
                .setConstraints(new Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS).build();
        WorkManager.getInstance(context).enqueueUniqueWork(WORK, ExistingWorkPolicy.REPLACE, work);
    }

    /**
     * Blocking; call from a worker thread. The token must be the owner's: it is used for every
     * request, so a report cannot end up in the account that signs in meanwhile.
     * @return true when something should be tried again later
     */
    public static boolean send(Context context, ApiService api, String owner, String token) {
        synchronized (SENDING) {
            for (Item item : items(context, owner)) {
                if (item.problem != null) continue;
                try {
                    int code = sendOne(context, api, item, "Bearer " + token);
                    if (code == GONE) continue;
                    if (code == 401) return false; // Signed out: continues after the next sign-in.
                    if (code == 429 || code >= 500) return true;
                    if (code < 200 || code >= 300 && code < 400) return true; // A proxy page, not our server.
                    if (code >= 400) {
                        item.problem = tooOld(item) ? context.getString(R.string.queue_too_old) : ApiCalls.message(code);
                        synchronized (FILES) { if (entry(context, item.id).exists()) save(context, item); }
                    } else remove(context, item.id);
                } catch (IOException offline) { return true; }
            }
            return false;
        }
    }

    private static final int GONE = -1;

    private static boolean waiting(Context context, Item item) {
        synchronized (FILES) { return entry(context, item.id).exists(); }
    }

    private static int sendOne(Context context, ApiService api, Item item, String bearer) throws IOException {
        if (!waiting(context, item)) return GONE; // Deleted by the user after the list was read.
        if (item.report.getImageId() == null) {
            File photo = photo(context, item.id);
            if (!photo.isFile()) return 400;
            Response<JsonObject> uploaded = api.uploadAs(bearer, ImageUpload.part(Files.readAllBytes(photo.toPath()))).execute();
            if (!uploaded.isSuccessful()) return code(uploaded);
            if (uploaded.body() == null || !uploaded.body().has("image_id")) return 502;
            item.report.setImageId(uploaded.body().get("image_id").getAsString());
            synchronized (FILES) { if (entry(context, item.id).exists()) save(context, item); }
        }
        if (!waiting(context, item)) return GONE;
        return code(api.createAs(bearer, item.report).execute());
    }

    /** The server takes observations up to 7 days old. */
    private static boolean tooOld(Item item) {
        try { return Instant.parse(item.report.getObservedAt()).isBefore(Instant.now().minus(Duration.ofDays(7))); }
        catch (RuntimeException missing) { return false; }
    }

    private static int code(Response<?> response) {
        if (response.errorBody() != null) response.errorBody().close();
        return response.code();
    }

    private static void save(Context context, Item item) throws IOException {
        File target = entry(context, item.id), draft = new File(target.getPath() + ".tmp");
        Files.write(draft.toPath(), GSON.toJson(item).getBytes(StandardCharsets.UTF_8));
        Files.move(draft.toPath(), target.toPath(), StandardCopyOption.REPLACE_EXISTING);
    }

    private static File folder(Context context) {
        File folder = new File(context.getFilesDir(), "report-queue");
        folder.mkdirs();
        return folder;
    }
    private static File entry(Context context, String id) { return new File(folder(context), id + ".json"); }
    private static File photo(Context context, String id) { return new File(folder(context), id + ".jpg"); }
}
