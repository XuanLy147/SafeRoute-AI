package com.comeforfood.saferoute.core.model;

import com.google.gson.annotations.SerializedName;
import java.util.List;

/** Decisions about the signed-in user's own reports. */
public final class NotificationDto {
    private NotificationDto() {}

    public static class Inbox {
        public int unread;
        public List<Item> items;
    }

    public static class Item {
        public long id;
        @SerializedName("report_id") public long reportId;
        public String kind; // VERIFIED, REJECTED, RESOLVED
        @SerializedName("category_user") public String category;
        @SerializedName("created_at") public String createdAt;
        public boolean read;
    }

    public static class Unread { public int unread; }
}
