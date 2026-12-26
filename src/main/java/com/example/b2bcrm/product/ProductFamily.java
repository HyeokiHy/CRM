package com.example.b2bcrm.product;

/** 제품군. 승인이 필요한 제품군은 그 제품군을 맡은 팀의 승인이 있어야 견적을 주문으로 전환할 수 있다. */
public enum ProductFamily {
    PACKAGING(false),
    SAFETY(false),
    AUTOMATION(true),
    ENERGY(true);

    private final boolean approvalRequired;

    ProductFamily(boolean approvalRequired) {
        this.approvalRequired = approvalRequired;
    }

    public boolean requiresApproval() {
        return approvalRequired;
    }
}
