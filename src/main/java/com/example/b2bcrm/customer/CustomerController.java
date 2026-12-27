package com.example.b2bcrm.customer;

import java.util.List;
import com.example.b2bcrm.customer.dto.CustomerDetailsRequest;
import com.example.b2bcrm.customer.dto.CustomerRenameRequest;
import com.example.b2bcrm.customer.dto.CustomerResponse;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/customers")
public class CustomerController {

    private final CustomerService customerService;

    public CustomerController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @GetMapping
    public List<CustomerResponse> listCustomers() {
        return customerService.findCustomers();
    }

    @PutMapping("/details")
    public ResponseEntity<Void> saveDetails(@Valid @RequestBody CustomerDetailsRequest request) {
        customerService.saveDetails(request);
        return ResponseEntity.noContent().build();
    }

    @PatchMapping
    public ResponseEntity<Void> renameCustomer(@Valid @RequestBody CustomerRenameRequest request) {
        customerService.renameCustomer(request);
        return ResponseEntity.noContent().build();
    }
}
