package com.example.b2bcrm.quote.dto;

import java.math.BigDecimal;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.quote.Quote;
import com.example.b2bcrm.user.JobLevel;

/** 사용자가 승인할 차례인 견적. 제품군 승인이면 family, 금액 승인이면 requiredLevel이 있고 둘 다일 수도 있다. */
public record PendingApprovalResponse(
    Long quoteId,
    Long dealId,
    String company,
    BigDecimal total,
    ProductFamily family,
    JobLevel requiredLevel
) {
    public static PendingApprovalResponse from(Quote quote, ProductFamily family, JobLevel requiredLevel) {
        return new PendingApprovalResponse(
            quote.getId(), quote.getDeal().getId(), quote.getDeal().getCompany(), quote.getTotal(), family, requiredLevel);
    }
}
