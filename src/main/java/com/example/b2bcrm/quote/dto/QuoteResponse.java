package com.example.b2bcrm.quote.dto;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.quote.Quote;
import com.example.b2bcrm.quote.QuoteStatus;

/** 승인 키는 담지 않는다. 키는 발급 응답으로만 나간다. */
public record QuoteResponse(
    Long id,
    Long dealId,
    QuoteStatus status,
    BigDecimal total,
    List<Line> lines,
    List<Approval> approvals,
    String orderNumber,
    LocalDateTime createdAt
) {
    public record Line(String sku, String productName, ProductFamily family, int quantity, BigDecimal unitPrice, BigDecimal lineTotal) {
    }

    public record Approval(ProductFamily family, String approver, boolean approved) {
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
                .map(approval -> new Approval(approval.getFamily(), approval.getApprover(), approval.isApproved()))
                .toList(),
            quote.getOrder() == null ? null : quote.getOrder().getOrderNumber(),
            quote.getCreatedAt()
        );
    }
}
