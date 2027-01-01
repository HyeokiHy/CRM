package com.example.b2bcrm.deal.dto;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import com.example.b2bcrm.deal.DealOutcome;
import com.example.b2bcrm.deal.LossReason;

/** masked면 볼 수 없는 Deal이라 고객 정보, 금액, 다음 액션, 실주 이유가 비어 있다. */
public class DealResponse {

    private final Long id;
    private final String company;
    private final String contact;
    private final String owner;
    private final String stage;
    private final String stageCode;
    private final DealOutcome outcome;
    private final LossReason lossReason;
    private final BigDecimal value;
    private final Integer probability;
    private final String priority;
    private final String priorityCode;
    private final LocalDate closeDate;
    private final String nextAction;
    private final String opportunityLocation;
    private final String expectedItems;
    private final LocalDateTime createdAt;
    private final LocalDateTime updatedAt;
    private final boolean masked;

    public DealResponse(
        Long id,
        String company,
        String contact,
        String owner,
        String stage,
        String stageCode,
        DealOutcome outcome,
        LossReason lossReason,
        BigDecimal value,
        Integer probability,
        String priority,
        String priorityCode,
        LocalDate closeDate,
        String nextAction,
        String opportunityLocation,
        String expectedItems,
        LocalDateTime createdAt,
        LocalDateTime updatedAt,
        boolean masked
    ) {
        this.id = id;
        this.company = company;
        this.contact = contact;
        this.owner = owner;
        this.stage = stage;
        this.stageCode = stageCode;
        this.outcome = outcome;
        this.lossReason = lossReason;
        this.value = value;
        this.probability = probability;
        this.priority = priority;
        this.priorityCode = priorityCode;
        this.closeDate = closeDate;
        this.nextAction = nextAction;
        this.opportunityLocation = opportunityLocation;
        this.expectedItems = expectedItems;
        this.createdAt = createdAt;
        this.updatedAt = updatedAt;
        this.masked = masked;
    }

    public Long getId() {
        return id;
    }

    public String getCompany() {
        return company;
    }

    public String getContact() {
        return contact;
    }

    public String getOwner() {
        return owner;
    }

    public String getStage() {
        return stage;
    }

    public String getStageCode() {
        return stageCode;
    }

    public DealOutcome getOutcome() {
        return outcome;
    }

    public LossReason getLossReason() {
        return lossReason;
    }

    public BigDecimal getValue() {
        return value;
    }

    public Integer getProbability() {
        return probability;
    }

    public String getPriority() {
        return priority;
    }

    public String getPriorityCode() {
        return priorityCode;
    }

    public LocalDate getCloseDate() {
        return closeDate;
    }

    public String getNextAction() {
        return nextAction;
    }

    public String getOpportunityLocation() {
        return opportunityLocation;
    }

    public String getExpectedItems() {
        return expectedItems;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public LocalDateTime getUpdatedAt() {
        return updatedAt;
    }

    public boolean isMasked() {
        return masked;
    }
}
