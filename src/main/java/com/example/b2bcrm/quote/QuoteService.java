package com.example.b2bcrm.quote;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import com.example.b2bcrm.deal.Deal;
import com.example.b2bcrm.deal.DealRepository;
import com.example.b2bcrm.product.Product;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.product.ProductRepository;
import com.example.b2bcrm.quote.dto.ApprovalKeyResponse;
import com.example.b2bcrm.quote.dto.QuoteCreateRequest;
import com.example.b2bcrm.quote.dto.QuoteResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class QuoteService {

    private static final int MAX_QUANTITY = 100_000;

    private final QuoteRepository quoteRepository;
    private final SalesOrderRepository orderRepository;
    private final DealRepository dealRepository;
    private final ProductRepository productRepository;
    private final ApplicationEventPublisher events;
    private final boolean testApprovalEnabled;

    public QuoteService(
        QuoteRepository quoteRepository,
        SalesOrderRepository orderRepository,
        DealRepository dealRepository,
        ProductRepository productRepository,
        ApplicationEventPublisher events,
        @Value("${crm.quote.test-approval-enabled:false}") boolean testApprovalEnabled
    ) {
        this.quoteRepository = quoteRepository;
        this.orderRepository = orderRepository;
        this.dealRepository = dealRepository;
        this.productRepository = productRepository;
        this.events = events;
        this.testApprovalEnabled = testApprovalEnabled;
    }

    @Transactional(readOnly = true)
    public List<QuoteResponse> findQuotes(Long dealId) {
        return quoteRepository.findByDealIdOrderByIdDesc(dealId).stream().map(QuoteResponse::from).toList();
    }

    @Transactional
    public QuoteResponse createQuote(QuoteCreateRequest request) {
        Deal deal = dealRepository.findById(request.dealId())
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Deal not found."));

        List<QuoteLine> lines = quantitiesByProduct(request).entrySet().stream()
            .map(entry -> new QuoteLine(getProduct(entry.getKey()), entry.getValue()))
            .toList();
        return QuoteResponse.from(quoteRepository.save(new Quote(deal, lines)));
    }

    /** 개발환경용: 담당자를 대신해 승인 키를 발급한다. 다시 발급하면 이전 키는 쓸 수 없다. */
    @Transactional
    public ApprovalKeyResponse issueTestApprovalKey(Long id, ProductFamily family) {
        if (!testApprovalEnabled) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Test approval is disabled in this environment.");
        }

        QuoteApproval approval = getPendingApproval(getQuoteForUpdate(id), family);
        String key = family.name() + "-" + UUID.randomUUID();
        approval.issueKey(key);
        return new ApprovalKeyResponse(family, approval.getApprover(), key);
    }

    @Transactional
    public QuoteResponse approveQuote(Long id, ProductFamily family, String key) {
        Quote quote = getQuoteForUpdate(id);
        if (!getPendingApproval(quote, family).approveWith(key.trim())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Invalid approval key for " + family + " products.");
        }
        return QuoteResponse.from(quote);
    }

    @Transactional
    public QuoteResponse placeOrder(Long id) {
        Quote quote = getQuoteForUpdate(id);
        requireOrderable(quote);
        SalesOrder order = orderRepository.save(new SalesOrder(quote));
        events.publishEvent(new OrderPlacedEvent(
            order.getOrderNumber(), quote.getDeal().getCompany(), quote.getDeal().getOwner(), order.getTotal()));
        return QuoteResponse.from(quote);
    }

    private void requireOrderable(Quote quote) {
        if (quote.getStatus() == QuoteStatus.ORDERED) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "This quote has already been ordered.");
        }
        if (quote.getStatus() == QuoteStatus.APPROVAL_REQUIRED) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Product approval is required before ordering.");
        }
    }

    /** 같은 제품이 여러 줄이면 합쳐서 합계 수량의 단가를 적용한다. */
    private Map<Long, Integer> quantitiesByProduct(QuoteCreateRequest request) {
        Map<Long, Integer> quantities = new LinkedHashMap<>();
        request.lines().forEach(line -> quantities.merge(line.productId(), line.quantity(), Integer::sum));
        if (quantities.values().stream().anyMatch(quantity -> quantity > MAX_QUANTITY)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Quantity per product must be 100,000 or less.");
        }
        return quantities;
    }

    private Product getProduct(Long id) {
        return productRepository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Product not found."));
    }

    private Quote getQuoteForUpdate(Long id) {
        return quoteRepository.findWithLockById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Quote not found."));
    }

    private QuoteApproval getPendingApproval(Quote quote, ProductFamily family) {
        QuoteApproval approval = quote.getApprovals().stream()
            .filter(item -> item.getFamily() == family)
            .findFirst()
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "This quote does not need approval for " + family + " products."));
        if (approval.isApproved()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, family + " products are already approved.");
        }
        return approval;
    }
}
