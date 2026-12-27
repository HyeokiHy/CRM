package com.example.b2bcrm.customer;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

/** 고객사의 주소, 사업자번호, 대표 연락처. 고객사는 Deal의 회사 이름으로 구분하므로 그 비교 값을 키로 쓴다. */
@Entity
@Table(name = "customer_details")
public class CustomerDetails {

    public static final int MAX_ADDRESS_LENGTH = 200;
    public static final int MAX_CONTACT_LENGTH = 80;

    @Id
    @Column(length = 80)
    private String companyKey;

    @Column(length = MAX_ADDRESS_LENGTH)
    private String address;

    @Column(length = 12)
    private String businessNumber;

    @Column(length = MAX_CONTACT_LENGTH)
    private String contact;

    protected CustomerDetails() {
    }

    public CustomerDetails(String companyKey, String address, String businessNumber, String contact) {
        this.companyKey = companyKey;
        this.address = address;
        this.businessNumber = businessNumber;
        this.contact = contact;
    }

    /** 두 고객사를 합칠 때 쓴다. 이 고객사의 값을 우선하고, 비어 있는 항목만 other의 값으로 채운다. */
    public CustomerDetails filledWith(CustomerDetails other) {
        return new CustomerDetails(
            companyKey,
            address == null ? other.address : address,
            businessNumber == null ? other.businessNumber : businessNumber,
            contact == null ? other.contact : contact);
    }

    public String getCompanyKey() {
        return companyKey;
    }

    public String getAddress() {
        return address;
    }

    public String getBusinessNumber() {
        return businessNumber;
    }

    public String getContact() {
        return contact;
    }
}
