package com.example.b2bcrm.history;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

/** 항목 하나가 바뀌기 전과 후의 값. 값이 없으면 null이다. */
@Embeddable
public record FieldChange(
    @Column(name = "field_name", nullable = false, length = 40) String field,
    @Column(name = "before_value") String before,
    @Column(name = "after_value") String after
) {

    public static FieldChange of(String field, Object value) {
        return new FieldChange(field, null, String.valueOf(value));
    }
}
