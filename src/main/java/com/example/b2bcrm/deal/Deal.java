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
