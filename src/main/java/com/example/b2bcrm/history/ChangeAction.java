package com.example.b2bcrm.history;

import java.util.EnumSet;
import java.util.Set;

public enum ChangeAction {
    DEAL_CREATED,
    DEAL_UPDATED,
    DEAL_MOVED,
    DEAL_WON,
    DEAL_LOST,
    DEAL_DELETED,
    FILE_UPLOADED,
    FILE_DELETED,
    QUOTE_CREATED,
    QUOTE_APPROVED,
    QUOTE_APPROVED_WITH_TEST_KEY,
    QUOTE_AMOUNT_APPROVED,
    ORDER_PLACED,
    CUSTOMER_RENAMED,
    CUSTOMER_DETAILS_CHANGED,
    USER_CREATED,
    USER_ASSIGNED,
    PASSWORD_CHANGED,
    PASSWORD_RESET;

    /** 사용자 계정에 관한 이력. 사용자 관리와 마찬가지로 관리자만 본다. */
    static final Set<ChangeAction> ABOUT_USERS = EnumSet.of(USER_CREATED, USER_ASSIGNED, PASSWORD_CHANGED, PASSWORD_RESET);
}
