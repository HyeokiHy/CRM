package com.example.b2bcrm.deal;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Locale;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Table;

@Entity
@Table(name = "deals")
public class Deal {

    public static final int MAX_COMPANY_LENGTH = 80;

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = MAX_COMPANY_LENGTH)
    private String company;

    private LocalDateTime companyChangedAt;

    @Column(nullable = false, length = 80)
    private String contact;

    @Column(nullable = false, length = 60)
    private String owner;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 32)
    private DealStage stage;

    /** 종료한 Deal에만 있다. 결과를 고르기 전 버전에서 종료했고 주문이 없는 Deal은 비어 있다. */
    @Enumerated(EnumType.STRING)
    @Column(length = 16)
    private DealOutcome outcome;

    @Enumerated(EnumType.STRING)
    @Column(length = 16)
    private LossReason lossReason;

    /** 종료하기 직전 단계. 되돌리면 이 단계로 간다. */
    @Enumerated(EnumType.STRING)
    @Column(length = 32)
    private DealStage closedFrom;

    @Column(name = "deal_value", nullable = false, precision = 14, scale = 2)
    private BigDecimal value;

    @Column(nullable = false)
    private Integer probability;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 16)
    private Priority priority;

    @Column(nullable = false)
    private LocalDate closeDate;

    @Column(nullable = false, length = 180)
    private String nextAction;

    @Column(length = 120)
    private String opportunityLocation;

    @Column(length = 180)
    private String expectedItems;

    @Column(nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @Column(nullable = false)
    private LocalDateTime updatedAt;

    @PrePersist
    void onCreate() {
        LocalDateTime now = LocalDateTime.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    void onUpdate() {
        updatedAt = LocalDateTime.now();
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    /** 앞뒤와 겹친 공백을 정리한 회사 이름. */
    public static String cleanCompany(String company) {
        return company.trim().replaceAll("\\s+", " ");
    }

    /** 같은 고객사인지 비교하는 값. 대소문자와 공백 차이는 무시한다. */
    public static String companyKey(String company) {
        return cleanCompany(company).toLowerCase(Locale.ROOT);
    }

    /** 이 회사의 Deal이 된 시각. 회사를 바꾼 적이 없으면 만든 시각이다. */
    public LocalDateTime getCustomerSince() {
        return companyChangedAt == null ? createdAt : companyChangedAt;
    }

    public void markCompanyChanged() {
        companyChangedAt = LocalDateTime.now();
    }

    public String getCompany() {
        return company;
    }

    public void setCompany(String company) {
        this.company = company;
    }

    public String getContact() {
        return contact;
    }

    public void setContact(String contact) {
        this.contact = contact;
    }

    public String getOwner() {
        return owner;
    }

    public void setOwner(String owner) {
        this.owner = owner;
    }

    public DealStage getStage() {
        return stage;
    }

    public void setStage(DealStage stage) {
        this.stage = stage;
    }

    /** 실주한 Deal은 예상 금액에 들어가지 않도록 확률이 0이 된다. */
    public void close(DealOutcome outcome, LossReason lossReason) {
        closedFrom = stage;
        this.outcome = outcome;
        this.lossReason = lossReason;
        stage = DealStage.CLOSED;
        probability = outcome == DealOutcome.LOST ? 0 : DealStage.CLOSED.getDefaultProbability();
    }

    public void reopen() {
        stage = closedFrom;
        probability = stage.getDefaultProbability();
        closedFrom = null;
        outcome = null;
        lossReason = null;
    }

    public DealOutcome getOutcome() {
        return outcome;
    }

    public LossReason getLossReason() {
        return lossReason;
    }

    public DealStage getClosedFrom() {
        return closedFrom;
    }

    public BigDecimal getValue() {
        return value;
    }

    public void setValue(BigDecimal value) {
        this.value = value;
    }

    public Integer getProbability() {
        return probability;
    }

    public void setProbability(Integer probability) {
        this.probability = probability;
    }

    public Priority getPriority() {
        return priority;
    }

    public void setPriority(Priority priority) {
        this.priority = priority;
    }

    public LocalDate getCloseDate() {
        return closeDate;
    }

    public void setCloseDate(LocalDate closeDate) {
        this.closeDate = closeDate;
    }

    public String getNextAction() {
        return nextAction;
    }

    public void setNextAction(String nextAction) {
        this.nextAction = nextAction;
    }

    public String getOpportunityLocation() {
        return opportunityLocation;
    }

    public void setOpportunityLocation(String opportunityLocation) {
        this.opportunityLocation = opportunityLocation;
    }

    public String getExpectedItems() {
        return expectedItems;
    }

    public void setExpectedItems(String expectedItems) {
        this.expectedItems = expectedItems;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public LocalDateTime getUpdatedAt() {
        return updatedAt;
    }
}
