package com.example.b2bcrm.attachment;

import java.time.LocalDateTime;
import com.example.b2bcrm.deal.Deal;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import org.hibernate.Length;

/** Deal에 첨부한 파일. 내용도 DB에 저장한다. */
@Entity
@Table(name = "attachments")
public class Attachment {

    public static final int MAX_NAME_LENGTH = 200;

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "deal_id", nullable = false, updatable = false)
    private Deal deal;

    @Column(nullable = false, updatable = false, length = MAX_NAME_LENGTH)
    private String fileName;

    @Column(nullable = false, updatable = false)
    private long sizeBytes;

    @Column(nullable = false, updatable = false, length = 60)
    private String uploadedBy;

    @Column(nullable = false, updatable = false)
    private LocalDateTime uploadedAt = LocalDateTime.now();

    @Column(nullable = false, updatable = false, length = Length.LONG32)
    private byte[] content;

    protected Attachment() {
    }

    public Attachment(Deal deal, String fileName, byte[] content, String uploadedBy) {
        this.deal = deal;
        this.fileName = fileName;
        this.sizeBytes = content.length;
        this.content = content;
        this.uploadedBy = uploadedBy;
    }

    public Long getId() {
        return id;
    }

    public Deal getDeal() {
        return deal;
    }

    public String getFileName() {
        return fileName;
    }

    public long getSizeBytes() {
        return sizeBytes;
    }

    public String getUploadedBy() {
        return uploadedBy;
    }

    public LocalDateTime getUploadedAt() {
        return uploadedAt;
    }

    public byte[] getContent() {
        return content;
    }
}
