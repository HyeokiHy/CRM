package com.example.b2bcrm.product;

/** 제품군. approver가 있으면 그 담당자의 승인이 있어야 견적을 주문으로 전환할 수 있다. */
public enum ProductFamily {
    PACKAGING(null),
    SAFETY(null),
    AUTOMATION("S. Lee"),
    ENERGY("M. Han");

    private final String approver;

    ProductFamily(String approver) {
        this.approver = approver;
    }

    public String getApprover() {
        return approver;
    }

    public boolean requiresApproval() {
        return approver != null;
    }
}
