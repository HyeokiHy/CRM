package com.example.b2bcrm.dashboard;

import java.math.BigDecimal;
import java.util.List;
import com.example.b2bcrm.deal.DealStage;
import com.example.b2bcrm.deal.LossReason;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.user.JobLevel;

/** 볼 수 있는 Deal만 모은 실적. 볼 수 없는 Deal이 빠졌으면 partial이다. */
public record DashboardResponse(
    boolean partial, Sales total, List<Sales> teams, List<LostDeals> lossReasons, List<StageConversion> stages,
    WaitingQuotes waiting
) {

    /**
     * 담당자의 지금 팀으로 모은다. team이 null이면 합계이거나 팀이 없는 담당자다.
     * 예상 매출은 종료되지 않은 Deal의 금액에 확률을 곱한 값이다.
     * winRate는 수주와 실주 중 수주의 백분율이고, 둘 다 없으면 null이다. 결과가 없는 종료(unknownDeals)는 넣지 않는다.
     */
    public record Sales(
        ProductFamily team, int openDeals, BigDecimal openValue, BigDecimal expectedRevenue,
        int wonDeals, BigDecimal wonValue, int lostDeals, BigDecimal lostValue, int unknownDeals, BigDecimal winRate
    ) {
    }

    public record LostDeals(LossReason reason, int deals, BigDecimal value) {
    }

    /** 이 단계를 거친 Deal과 그중 다음 단계까지 간 Deal. rate는 백분율이고 거친 Deal이 없으면 null이다. */
    public record StageConversion(DealStage stage, int deals, int advanced, BigDecimal rate) {
    }

    /** 승인을 기다리는 견적. 제품군과 금액 승인을 모두 기다리는 견적은 approvals의 양쪽에 들어간다. */
    public record WaitingQuotes(int quotes, List<WaitingApproval> approvals) {
    }

    /** 제품군 승인이면 family, 금액 승인이면 level이 있다. */
    public record WaitingApproval(ProductFamily family, JobLevel level, int quotes) {
    }
}
