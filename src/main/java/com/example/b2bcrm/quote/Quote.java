package com.example.b2bcrm.quote;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import com.example.b2bcrm.deal.Deal;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.user.JobLevel;
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OneToOne;
import jakarta.persistence.OrderBy;
import jakarta.persistence.Table;
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

/**
 * 견적. 작성 후 품목을 바꿀 수 없으므로 승인받은 내용이 나중에 달라지지 않는다.
 * 목록을 읽을 때 견적마다 조회하지 않도록 품목과 승인은 SUBSELECT로 한 번에 읽는다.
 */
@Entity
@Table(name = "quotes")
public class Quote {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "deal_id", nullable = false, updatable = false)
    private Deal deal;

    @OneToMany(cascade = CascadeType.ALL)
    @JoinColumn(name = "quote_id", nullable = false)
    @OrderBy("id")
    @Fetch(FetchMode.SUBSELECT)
    private List<QuoteLine> lines = new ArrayList<>();

    @OneToMany(cascade = CascadeType.ALL)
    @JoinColumn(name = "quote_id", nullable = false)
    @OrderBy("id")
    @Fetch(FetchMode.SUBSELECT)
    private List<QuoteApproval> approvals = new ArrayList<>();

    /** 금액 승인에 필요한 직급. 작성할 때 정해지며, 승인이 필요 없으면 없다. */
    @Enumerated(EnumType.STRING)
    @Column(updatable = false, length = 16)
    private JobLevel requiredLevel;

    @Column(length = 60)
    private String amountApprovedBy;

    @OneToOne(mappedBy = "quote")
    private SalesOrder order;

    @Column(nullable = false, updatable = false)
    private LocalDateTime createdAt = LocalDateTime.now();

    protected Quote() {
    }

    public Quote(Deal deal, List<QuoteLine> lines, AmountApprovalPolicy policy) {
        this.deal = deal;
        this.lines.addAll(lines);
        lines.stream()
            .map(QuoteLine::getFamily)
            .filter(ProductFamily::requiresApproval)
            .distinct()
            .sorted()
            .map(QuoteApproval::new)
            .forEach(approvals::add);
        this.requiredLevel = policy.requiredLevel(getTotal());
    }

    public BigDecimal getTotal() {
        return lines.stream().map(QuoteLine::getLineTotal).reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public QuoteStatus getStatus() {
        if (order != null) {
            return QuoteStatus.ORDERED;
        }
        boolean approved = approvals.stream().allMatch(QuoteApproval::isApproved)
            && (requiredLevel == null || amountApprovedBy != null);
        return approved ? QuoteStatus.READY : QuoteStatus.APPROVAL_REQUIRED;
    }

    /** 아직 승인하지 않은 제품군. */
    public List<ProductFamily> getWaitingFamilies() {
        return approvals.stream().filter(approval -> !approval.isApproved()).map(QuoteApproval::getFamily).toList();
    }

    /** 금액 승인을 기다리는 직급. 기다리지 않으면 null이다. */
    public JobLevel getWaitingLevel() {
        return amountApprovedBy == null ? requiredLevel : null;
    }

    boolean isWaitingForTeam(ProductFamily team) {
        return approvals.stream().anyMatch(approval -> approval.getFamily() == team && !approval.isApproved());
    }

    boolean isWaitingForLevel(List<JobLevel> levels) {
        return requiredLevel != null && amountApprovedBy == null && levels.contains(requiredLevel);
    }

    public void approveAmount(String username) {
        amountApprovedBy = username;
    }

    public JobLevel getRequiredLevel() {
        return requiredLevel;
    }

    public String getAmountApprovedBy() {
        return amountApprovedBy;
    }

    void ordered(SalesOrder order) {
        this.order = order;
    }

    public Long getId() {
        return id;
    }

    public Deal getDeal() {
        return deal;
    }

    public List<QuoteLine> getLines() {
        return lines;
    }

    public List<QuoteApproval> getApprovals() {
        return approvals;
    }

    public SalesOrder getOrder() {
        return order;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }
}
