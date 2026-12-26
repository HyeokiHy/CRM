package com.example.b2bcrm.attachment;

import java.time.LocalDateTime;

public record AttachmentResponse(
    Long id,
    String fileName,
    long sizeBytes,
    String uploadedBy,
    LocalDateTime uploadedAt
) {
    static AttachmentResponse from(Attachment attachment) {
        return new AttachmentResponse(
            attachment.getId(),
            attachment.getFileName(),
            attachment.getSizeBytes(),
            attachment.getUploadedBy(),
            attachment.getUploadedAt()
        );
    }
}
