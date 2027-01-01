package com.example.b2bcrm.deal.mapper;

import java.util.LinkedHashMap;
import java.util.Map;
import com.example.b2bcrm.deal.Deal;
import com.example.b2bcrm.deal.dto.DealCreateRequest;
import com.example.b2bcrm.deal.dto.DealResponse;
import com.example.b2bcrm.deal.dto.DealUpdateRequest;
import org.springframework.stereotype.Component;

@Component
public class DealMapper {

    public Deal toEntity(DealCreateRequest request) {
        Deal deal = new Deal();
        applyCreateRequest(deal, request);
        return deal;
    }

    public void updateEntity(Deal deal, DealUpdateRequest request) {
        deal.setCompany(request.getCompany().trim());
        deal.setContact(request.getContact().trim());
        deal.setOwner(request.getOwner().trim());
        deal.setValue(request.getValue());
        deal.setProbability(request.getProbability());
        deal.setPriority(request.getPriority());
        deal.setCloseDate(request.getCloseDate());
        deal.setNextAction(request.getNextAction().trim());
        deal.setOpportunityLocation(trimToNull(request.getOpportunityLocation()));
        deal.setExpectedItems(trimToNull(request.getExpectedItems()));
    }

    public DealResponse toResponse(Deal deal, boolean visible) {
        return new DealResponse(
            deal.getId(),
            visible ? deal.getCompany() : null,
            visible ? deal.getContact() : null,
            deal.getOwner(),
            deal.getStage().getLabel(),
            deal.getStage().name(),
            deal.getOutcome(),
            visible ? deal.getLossReason() : null,
            visible ? deal.getValue() : null,
            deal.getProbability(),
            deal.getPriority().getLabel(),
            deal.getPriority().name(),
            deal.getCloseDate(),
            visible ? deal.getNextAction() : null,
            visible ? deal.getOpportunityLocation() : null,
            deal.getExpectedItems(),
            deal.getCreatedAt(),
            deal.getUpdatedAt(),
            !visible
        );
    }

    /** 변경 이력에 남기는 값. 언어에 따라 달라지지 않도록 코드와 숫자로 남긴다. */
    public Map<String, String> toHistoryValues(Deal deal) {
        Map<String, String> values = new LinkedHashMap<>();
        values.put("company", deal.getCompany());
        values.put("contact", deal.getContact());
        values.put("owner", deal.getOwner());
        values.put("stage", deal.getStage().name());
        values.put("outcome", nameOf(deal.getOutcome()));
        values.put("lossReason", nameOf(deal.getLossReason()));
        values.put("value", deal.getValue().stripTrailingZeros().toPlainString());
        values.put("probability", String.valueOf(deal.getProbability()));
        values.put("priority", deal.getPriority().name());
        values.put("closeDate", deal.getCloseDate().toString());
        values.put("nextAction", deal.getNextAction());
        values.put("opportunityLocation", deal.getOpportunityLocation());
        values.put("expectedItems", deal.getExpectedItems());
        return values;
    }

    private void applyCreateRequest(Deal deal, DealCreateRequest request) {
        deal.setCompany(request.getCompany().trim());
        deal.setContact(request.getContact().trim());
        deal.setOwner(request.getOwner().trim());
        deal.setStage(request.getStage());
        deal.setValue(request.getValue());
        deal.setProbability(request.getProbability());
        deal.setPriority(request.getPriority());
        deal.setCloseDate(request.getCloseDate());
        deal.setNextAction(request.getNextAction().trim());
        deal.setOpportunityLocation(trimToNull(request.getOpportunityLocation()));
        deal.setExpectedItems(trimToNull(request.getExpectedItems()));
    }

    private String nameOf(Enum<?> value) {
        return value == null ? null : value.name();
    }

    private String trimToNull(String value) {
        if (value == null || value.trim().isEmpty()) {
            return null;
        }
        return value.trim();
    }
}
