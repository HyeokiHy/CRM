package com.example.b2bcrm.attachment;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface AttachmentRepository extends JpaRepository<Attachment, Long> {

    /** 파일 내용은 읽지 않는다. */
    @Query("""
        select new com.example.b2bcrm.attachment.AttachmentResponse(
            a.id, a.fileName, a.sizeBytes, a.uploadedBy, a.uploadedAt)
        from Attachment a where a.deal.id = :dealId order by a.id desc
        """)
    List<AttachmentResponse> findSummaries(@Param("dealId") Long dealId);

    @Modifying
    @Query("delete from Attachment a where a.deal.id = :dealId")
    void deleteByDealId(@Param("dealId") Long dealId);
}
