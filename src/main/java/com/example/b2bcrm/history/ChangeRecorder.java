package com.example.b2bcrm.history;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/** 변경과 같은 트랜잭션에서만 기록한다. 변경이 취소되면 기록도 남지 않고, 기록에 실패하면 변경도 취소된다. */
@Component
@Transactional(propagation = Propagation.MANDATORY)
public class ChangeRecorder {

    private final ChangeLogRepository repository;

    public ChangeRecorder(ChangeLogRepository repository) {
        this.repository = repository;
    }

    /** 달라진 항목만 남긴다. 달라진 것이 없으면 기록하지 않는다. */
    public void recordChange(
        ChangeAction action, Long dealId, String subject, Map<String, String> before, Map<String, String> after
    ) {
        Set<String> fields = new LinkedHashSet<>(before.keySet());
        fields.addAll(after.keySet());
        List<FieldChange> changes = new ArrayList<>();
        for (String field : fields) {
            if (!Objects.equals(before.get(field), after.get(field))) {
                changes.add(new FieldChange(field, before.get(field), after.get(field)));
            }
        }
        if (!changes.isEmpty()) {
            save(action, dealId, subject, changes);
        }
    }

    public void recordEvent(ChangeAction action, Long dealId, String subject, FieldChange... details) {
        save(action, dealId, subject, Arrays.asList(details));
    }

    private void save(ChangeAction action, Long dealId, String subject, List<FieldChange> changes) {
        String actor = SecurityContextHolder.getContext().getAuthentication().getName();
        repository.save(new ChangeLog(actor, action, dealId, subject, changes));
    }
}
