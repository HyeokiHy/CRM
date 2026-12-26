package com.example.b2bcrm.quote;

import java.net.URI;
import java.util.List;
import com.example.b2bcrm.quote.dto.ApprovalKeyRequest;
import com.example.b2bcrm.quote.dto.ApprovalKeyResponse;
import com.example.b2bcrm.quote.dto.PendingApprovalResponse;
import com.example.b2bcrm.quote.dto.QuoteActorRequest;
import com.example.b2bcrm.quote.dto.QuoteApproveRequest;
import com.example.b2bcrm.quote.dto.QuoteCreateRequest;
import com.example.b2bcrm.quote.dto.QuoteResponse;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/quotes")
public class QuoteController {

    private final QuoteService quoteService;

    public QuoteController(QuoteService quoteService) {
        this.quoteService = quoteService;
    }

    @GetMapping
    public List<QuoteResponse> listQuotes(@RequestParam Long dealId) {
        return quoteService.findQuotes(dealId);
    }

    @GetMapping("/pending-approvals")
    public List<PendingApprovalResponse> listPendingApprovals(@RequestParam String approver) {
        return quoteService.findPendingApprovals(approver);
    }

    @PostMapping
    public ResponseEntity<QuoteResponse> createQuote(@Valid @RequestBody QuoteCreateRequest request) {
        QuoteResponse created = quoteService.createQuote(request);
        return ResponseEntity.created(URI.create("/api/quotes/" + created.id())).body(created);
    }

    @PostMapping("/{id}/test-approval-key")
    public ApprovalKeyResponse issueTestApprovalKey(@PathVariable Long id, @Valid @RequestBody ApprovalKeyRequest request) {
        return quoteService.issueTestApprovalKey(id, request.family());
    }

    @PostMapping("/{id}/approvals")
    public QuoteResponse approveQuote(@PathVariable Long id, @Valid @RequestBody QuoteApproveRequest request) {
        return quoteService.approveQuote(id, request);
    }

    @PostMapping("/{id}/amount-approval")
    public QuoteResponse approveAmount(@PathVariable Long id, @Valid @RequestBody QuoteActorRequest request) {
        return quoteService.approveAmount(id, request);
    }

    @PostMapping("/{id}/order")
    public QuoteResponse placeOrder(@PathVariable Long id, @Valid @RequestBody QuoteActorRequest request) {
        return quoteService.placeOrder(id, request);
    }
}
