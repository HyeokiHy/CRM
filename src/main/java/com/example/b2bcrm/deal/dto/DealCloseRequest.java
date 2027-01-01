package com.example.b2bcrm.deal.dto;

import com.example.b2bcrm.deal.DealOutcome;
import com.example.b2bcrm.deal.LossReason;
import jakarta.validation.constraints.NotNull;

/** lossReason은 실주일 때만 있고, 이때는 꼭 있어야 한다. */
public record DealCloseRequest(@NotNull DealOutcome outcome, LossReason lossReason) {
}
