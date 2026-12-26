package com.example.b2bcrm.user;

/** 직급. 낮은 순서로 적으며, 상위 직급은 하위 직급이 승인할 수 있는 것을 모두 승인할 수 있다. */
public enum JobLevel {
    SALES,
    PM,
    TEAM_LEAD,
    C_LEVEL;

    public boolean isAtLeast(JobLevel other) {
        return compareTo(other) >= 0;
    }
}
