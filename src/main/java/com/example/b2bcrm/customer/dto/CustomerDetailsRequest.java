package com.example.b2bcrm.customer.dto;

import com.example.b2bcrm.customer.CustomerDetails;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

/** name은 고객사 이름이다. 나머지는 비워 두면 지운다. */
public record CustomerDetailsRequest(
    @NotBlank String name,
    @Size(max = CustomerDetails.MAX_ADDRESS_LENGTH) String address,
    @Pattern(regexp = "\\s*|\\s*\\d{3}-?\\d{2}-?\\d{5}\\s*", message = "must be 10 digits, like 123-45-67890")
    String businessNumber,
    @Size(max = CustomerDetails.MAX_CONTACT_LENGTH) String contact
) {
}
