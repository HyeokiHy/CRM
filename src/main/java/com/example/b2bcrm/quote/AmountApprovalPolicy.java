package com.example.b2bcrm.quote;

import java.math.BigDecimal;
import com.example.b2bcrm.user.JobLevel;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** 견적 금액에 따라 승인에 필요한 직급을 정한다. 기준 금액은 application.properties에 있다. */
@Component
public class AmountApprovalPolicy {

    private final BigDecimal pmFrom;
    private final BigDecimal teamLeadFrom;
    private final BigDecimal cLevelFrom;

    public AmountApprovalPolicy(
        @Value("${crm.quote.amount-approval.pm-from}") BigDecimal pmFrom,
        @Value("${crm.quote.amount-approval.team-lead-from}") BigDecimal teamLeadFrom,
        @Value("${crm.quote.amount-approval.c-level-from}") BigDecimal cLevelFrom
    ) {
        if (pmFrom.compareTo(teamLeadFrom) > 0 || teamLeadFrom.compareTo(cLevelFrom) > 0) {
            throw new IllegalArgumentException("Amount approval limits must not decrease from PM to C-level.");
        }
        this.pmFrom = pmFrom;
        this.teamLeadFrom = teamLeadFrom;
        this.cLevelFrom = cLevelFrom;
    }

    /** 승인이 필요 없는 금액이면 null. */
    public JobLevel requiredLevel(BigDecimal total) {
        if (total.compareTo(cLevelFrom) >= 0) {
            return JobLevel.C_LEVEL;
        }
        if (total.compareTo(teamLeadFrom) >= 0) {
            return JobLevel.TEAM_LEAD;
        }
        return total.compareTo(pmFrom) >= 0 ? JobLevel.PM : null;
    }
}
