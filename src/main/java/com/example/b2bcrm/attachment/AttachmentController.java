package com.example.b2bcrm.attachment;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
public class AttachmentController {

    private final AttachmentService attachmentService;

    public AttachmentController(AttachmentService attachmentService) {
        this.attachmentService = attachmentService;
    }

    @GetMapping("/api/deals/{dealId}/attachments")
    public List<AttachmentResponse> listAttachments(@PathVariable Long dealId) {
        return attachmentService.findAttachments(dealId);
    }

    @PostMapping("/api/deals/{dealId}/attachments")
    public ResponseEntity<AttachmentResponse> uploadAttachment(
        @PathVariable Long dealId, @RequestParam MultipartFile file
    ) throws IOException {
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(attachmentService.upload(dealId, file));
    }

    /** 브라우저가 파일을 화면에 열거나 형식을 추측해 실행하지 않고 저장만 하게 한다. */
    @GetMapping("/api/attachments/{id}/download")
    public ResponseEntity<byte[]> downloadAttachment(@PathVariable Long id) {
        Attachment attachment = attachmentService.download(id);
        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment()
                .filename(attachment.getFileName(), StandardCharsets.UTF_8).build().toString())
            .header("X-Content-Type-Options", "nosniff")
            .body(attachment.getContent());
    }

    @DeleteMapping("/api/attachments/{id}")
    public ResponseEntity<Void> deleteAttachment(@PathVariable Long id) {
        attachmentService.delete(id);
        return ResponseEntity.noContent().build();
    }
}
