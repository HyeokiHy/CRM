package com.example.b2bcrm.quote.dto;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.quote.Quote;
import com.example.b2bcrm.quote.QuoteStatus;
import com.example.b2bcrm.user.JobLevel;

/**
 * 승인 키는 담지 않는다. 키는 발급 응답으로만 나간다.
 * masked면 볼 수 없는 견적이라 번호와 상태만 있고 금액, 제품, 승인 내용은 비어 있다.
 */
public record QuoteResponse(
    Long id,
    Long dealId,
    QuoteStatus status,
    BigDecimal total,
    List<Line> lines,
    List<Approval> approvals,
    AmountApproval amountApproval,
    String orderNumber,
    LocalDateTime createdAt,
    boolean masked
) {
    public record Line(String sku, String productName, ProductFamily family, int quantity, BigDecimal unitPrice, BigDecimal lineTotal) {
    }

    /** 승인 전이면 approvedBy가 없다. */
    public record Approval(ProductFamily family, String approvedBy) {
    }

    public record AmountApproval(JobLevel requiredLevel, String approvedBy) {
    }

    public static QuoteResponse masked(Quote quote) {
        return new QuoteResponse(quote.getId(), quote.getDeal().getId(), quote.getStatus(),
            null, List.of(), List.of(), null, null, quote.getCreatedAt(), true);
    }

    public static QuoteResponse from(Quote quote) {
        return new QuoteResponse(
            quote.getId(),
            quote.getDeal().getId(),
            quote.getStatus(),
            quote.getTotal(),
            quote.getLines().stream()
                .map(line -> new Line(line.getSku(), line.getProductName(), line.getFamily(),
                    line.getQuantity(), line.getUnitPrice(), line.getLineTotal()))
                .toList(),
            quote.getApprovals().stream()
                .map(approval -> new Approval(approval.getFamily(), approval.getApprovedBy()))
                .toList(),
            quote.getRequiredLevel() == null
                ? null
                : new AmountApproval(quote.getRequiredLevel(), quote.getAmountApprovedBy()),
            quote.getOrder() == null ? null : quote.getOrder().getOrderNumber(),
            quote.getCreatedAt(),
            false
        );
    }
}
