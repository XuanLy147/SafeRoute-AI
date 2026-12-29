package com.comeforfood.saferoute.feature.report;

import com.comeforfood.saferoute.core.model.ReportDto;

/** The one place that turns a draft into what the server receives. */
final class ReportSubmission {
    /** Same order as R.array.report_categories and R.array.report_severities. */
    private static final String[] CATEGORIES = {"Nứt đường", "D40", "Ngập nước", "Vật cản"};
    private static final String[] SEVERITIES = {"LOW", "MEDIUM", "HIGH"};

    private ReportSubmission() {}

    static ReportDto.CreateRequest from(ReportDraft draft) {
        ReportDto.CreateRequest request = new ReportDto.CreateRequest(draft.uploadedId(),
                draft.point().latitude, draft.point().longitude, CATEGORIES[draft.category()],
                SEVERITIES[draft.severity()], draft.description(), draft.detections());
        request.setModelVersion(draft.modelVersion());
        request.setClientRequestId(draft.requestId());
        return request;
    }

    /** Changes when the user edits anything that is sent. */
    static String fingerprint(ReportDraft draft) {
        StringBuilder out = new StringBuilder(draft.image() + "|" + draft.point().latitude + "|" + draft.point().longitude
                + "|" + draft.category() + "|" + draft.severity() + "|" + draft.description());
        for (com.comeforfood.saferoute.core.model.DetectionDto d : draft.detections()) out.append('|').append(d.getClassCode());
        return out.toString();
    }
}
