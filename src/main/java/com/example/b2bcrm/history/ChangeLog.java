package com.example.b2bcrm.history;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import org.hibernate.annotations.BatchSize;
import org.hibernate.annotations.Immutable;

/** 누가 언제 무엇을 바꿨는지 남긴 기록. 만든 뒤에는 고치지 않는다. Deal이 지워져도 남도록 번호만 저장한다. */
@Entity
@Immutable
@Table(name = "change_logs", indexes = @Index(name = "idx_change_logs_deal", columnList = "deal_id"))
public class ChangeLog {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private Instant occurredAt;

    @Column(nullable = false, length = 60)
    private String actor;

    /** enum으로 매핑하면 PostgreSQL이 허용 값을 고정해, 나중에 종류를 늘릴 때 저장이 막힌다. */
    @Column(nullable = false, length = 40)
    private String action;

    @Column(name = "deal_id")
    private Long dealId;

    /** 바뀐 대상의 그때 이름. 고객사나 사용자 이름이다. */
    @Column(nullable = false, length = 80)
    private String subject;

    @Immutable
    @ElementCollection
    @CollectionTable(name = "change_log_fields", joinColumns = @JoinColumn(name = "change_log_id"))
    @OrderColumn(name = "position")
    @BatchSize(size = 50)
    private List<FieldChange> changes = new ArrayList<>();

    protected ChangeLog() {
    }

    ChangeLog(String actor, ChangeAction action, Long dealId, String subject, List<FieldChange> changes) {
        this.occurredAt = Instant.now();
        this.actor = actor;
        this.action = action.name();
        this.dealId = dealId;
        this.subject = subject;
        this.changes = new ArrayList<>(changes);
    }

    public Long getId() {
        return id;
    }

    public Instant getOccurredAt() {
        return occurredAt;
    }

    public String getActor() {
        return actor;
    }

    public String getAction() {
        return action;
    }

    public Long getDealId() {
        return dealId;
    }

    public String getSubject() {
        return subject;
    }

    public List<FieldChange> getChanges() {
        return changes;
    }
}
