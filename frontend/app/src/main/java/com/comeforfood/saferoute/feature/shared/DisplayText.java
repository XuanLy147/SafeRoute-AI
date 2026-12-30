package com.comeforfood.saferoute.feature.shared;

import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public final class DisplayText {
    /** 330 m, 2,2 km. Rounded: neither GPS nor a reported pin is exact to the metre. */
    public static String distance(android.content.Context context,double meters) {
        long rounded=Math.round(meters/10)*10;
        return rounded<1000?context.getString(com.comeforfood.saferoute.R.string.distance_meters,(int)rounded)
            :context.getString(com.comeforfood.saferoute.R.string.distance_kilometers,new java.text.DecimalFormat("0.#").format(meters/1000));
    }
    private DisplayText() {}
    public static String time(String value) {
        if(value==null)return "Chưa có thời gian";
        try{return OffsetDateTime.parse(value).atZoneSameInstant(ZoneId.systemDefault())
            .format(DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm",Locale.forLanguageTag("vi-VN")));}
        catch(java.time.format.DateTimeParseException ignored){return value;}
    }
    public static String severity(String value) {
        if ("LOW".equals(value)) return "Thấp";
        if ("MEDIUM".equals(value)) return "Trung bình";
        if ("HIGH".equals(value)) return "Cao";
        return "Chưa có mức độ";
    }
    public static String status(String value) {
        if("VERIFIED".equals(value))return "Đã xác minh";
        if("REJECTED".equals(value))return "Từ chối";
        if("RESOLVED".equals(value))return "Đã sửa";
        if("PENDING_VERIFICATION".equals(value))return "Chờ xác minh";
        return value==null?"Chưa có trạng thái":value;
    }
}
