package com.example.b2bcrm.quote;

import java.time.LocalDateTime;
import com.example.b2bcrm.product.ProductFamily;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

/** 견적에 포함된 제품군 하나에 대한 담당자 승인. */
@Entity
@Table(name = "quote_approvals")
public class QuoteApproval {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 32)
    private ProductFamily family;

    @Column(nullable = false, length = 60)
    private String approver;

    @Column(length = 60)
    private String approvalKey;

    private LocalDateTime approvedAt;

    protected QuoteApproval() {
    }

    public QuoteApproval(ProductFamily family) {
        this.family = family;
        this.approver = family.getApprover();
    }

    public void issueKey(String key) {
        this.approvalKey = key;
    }

    /** 발급된 키와 일치할 때만 승인한다. */
    public boolean approveWith(String key) {
        if (approvalKey == null || !approvalKey.equals(key)) {
            return false;
        }
        approvedAt = LocalDateTime.now();
        return true;
    }

    public boolean isApproved() {
        return approvedAt != null;
    }

    public ProductFamily getFamily() {
        return family;
    }

    public String getApprover() {
        return approver;
    }
}
