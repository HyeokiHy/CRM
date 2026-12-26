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
import com.example.b2bcrm.quote.dto.PendingApprovalResponse;
import com.example.b2bcrm.quote.dto.QuoteActorRequest;
import com.example.b2bcrm.quote.dto.QuoteApproveRequest;
import com.example.b2bcrm.quote.dto.QuoteCreateRequest;
import com.example.b2bcrm.quote.dto.QuoteResponse;
import com.example.b2bcrm.user.AppUser;
import com.example.b2bcrm.user.JobLevel;
import com.example.b2bcrm.user.UserService;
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
    private final UserService userService;
    private final AmountApprovalPolicy amountApprovalPolicy;
    private final ApplicationEventPublisher events;
    private final boolean testApprovalEnabled;

    public QuoteService(
        QuoteRepository quoteRepository,
        SalesOrderRepository orderRepository,
        DealRepository dealRepository,
        ProductRepository productRepository,
        UserService userService,
        AmountApprovalPolicy amountApprovalPolicy,
        ApplicationEventPublisher events,
        @Value("${crm.quote.test-approval-enabled:false}") boolean testApprovalEnabled
    ) {
        this.quoteRepository = quoteRepository;
        this.orderRepository = orderRepository;
        this.dealRepository = dealRepository;
        this.productRepository = productRepository;
        this.userService = userService;
        this.amountApprovalPolicy = amountApprovalPolicy;
        this.events = events;
        this.testApprovalEnabled = testApprovalEnabled;
    }

    @Transactional(readOnly = true)
    public List<QuoteResponse> findQuotes(Long dealId) {
        return quoteRepository.findByDealIdOrderByIdDesc(dealId).stream().map(QuoteResponse::from).toList();
    }

    /** 저장해 둔 알림이 아니라 지금 상태로 계산하므로, 승인되거나 담당이 바뀌면 바로 반영된다. */
    @Transactional(readOnly = true)
    public List<PendingApprovalResponse> findPendingApprovals(String approver) {
        return userService.findByUsername(approver).map(this::pendingApprovalsOf).orElse(List.of());
    }

    private List<PendingApprovalResponse> pendingApprovalsOf(AppUser user) {
        List<JobLevel> levels = userService.approvalLevelsOf(user);
        return quoteRepository.findWaitingFor(user.getTeam(), levels).stream()
            .map(quote -> PendingApprovalResponse.from(
                quote,
                quote.isWaitingForTeam(user.getTeam()) ? user.getTeam() : null,
                quote.isWaitingForLevel(levels) ? quote.getRequiredLevel() : null))
            .toList();
    }

    @Transactional
    public QuoteResponse createQuote(QuoteCreateRequest request) {
        AppUser actor = userService.authenticate(request.username(), request.password());
        Deal deal = dealRepository.findById(request.dealId())
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Deal not found."));

        requireSalesPermission(deal, actor);
        List<QuoteLine> lines = quantitiesByProduct(request).entrySet().stream()
            .map(entry -> new QuoteLine(getProduct(entry.getKey()), entry.getValue()))
            .toList();
        return QuoteResponse.from(quoteRepository.save(new Quote(deal, lines, amountApprovalPolicy)));
    }

    /** 개발환경용: 담당 팀을 대신해 승인 키를 발급한다. 다시 발급하면 이전 키는 쓸 수 없다. */
    @Transactional
    public ApprovalKeyResponse issueTestApprovalKey(Long id, ProductFamily family) {
        requireTestApprovalEnabled();
        QuoteApproval approval = getPendingApproval(getQuoteForUpdate(id), family);
        String key = family.name() + "-" + UUID.randomUUID();
        approval.issueKey(key);
        return new ApprovalKeyResponse(family, key);
    }

    @Transactional
    public QuoteResponse approveQuote(Long id, QuoteApproveRequest request) {
        AppUser actor = userService.authenticate(request.username(), request.password());
        Quote quote = getQuoteForUpdate(id);
        QuoteApproval approval = getPendingApproval(quote, request.family());
        if (request.key() == null) {
            requireTeamMember(actor, request.family());
        } else {
            requireTestKey(approval, request.key().trim());
        }
        approval.approve(actor.getUsername());
        return QuoteResponse.from(quote);
    }

    @Transactional
    public QuoteResponse approveAmount(Long id, QuoteActorRequest request) {
        AppUser actor = userService.authenticate(request.username(), request.password());
        Quote quote = getQuoteForUpdate(id);
        requireAmountApprover(quote, actor);
        quote.approveAmount(actor.getUsername());
        return QuoteResponse.from(quote);
    }

    @Transactional
    public QuoteResponse placeOrder(Long id, QuoteActorRequest request) {
        AppUser actor = userService.authenticate(request.username(), request.password());
        Quote quote = getQuoteForUpdate(id);
        requireSalesPermission(quote.getDeal(), actor);
        requireOrderable(quote);
        SalesOrder order = orderRepository.save(new SalesOrder(quote));
        events.publishEvent(new OrderPlacedEvent(
            order.getOrderNumber(), quote.getDeal().getCompany(), quote.getDeal().getOwner(), order.getTotal()));
        return QuoteResponse.from(quote);
    }

    /** 영업사원은 자기 Deal만, PM 이상과 관리자는 모든 Deal의 견적을 만들고 주문할 수 있다. */
    private void requireSalesPermission(Deal deal, AppUser actor) {
        if (!userService.isAdmin(actor)
            && !actor.getJobLevel().isAtLeast(JobLevel.PM)
            && !deal.getOwner().equalsIgnoreCase(actor.getUsername())) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Only the deal owner, a PM or above, or an admin can quote or order for this deal.");
        }
    }

    /** 직급과 관계없이 담당 팀 소속이면 승인할 수 있다. 관리자도 팀 소속이 아니면 승인할 수 없다. */
    private void requireTeamMember(AppUser actor, ProductFamily family) {
        if (actor.getTeam() != family) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Only the " + family + " team can approve " + family + " products.");
        }
    }

    private void requireTestKey(QuoteApproval approval, String key) {
        requireTestApprovalEnabled();
        if (!approval.matchesKey(key)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Invalid approval key for " + approval.getFamily() + " products.");
        }
    }

    private void requireTestApprovalEnabled() {
        if (!testApprovalEnabled) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Test approval is disabled in this environment.");
        }
    }

    private void requireAmountApprover(Quote quote, AppUser actor) {
        JobLevel required = quote.getRequiredLevel();
        if (required == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "This quote does not need amount approval.");
        }
        if (quote.getAmountApprovedBy() != null) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "The quote amount is already approved.");
        }
        if (!actor.getJobLevel().isAtLeast(required)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Approving this amount requires " + required + " or above.");
        }
    }

    private void requireOrderable(Quote quote) {
        if (quote.getStatus() == QuoteStatus.ORDERED) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "This quote has already been ordered.");
        }
        if (quote.getStatus() == QuoteStatus.APPROVAL_REQUIRED) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Approval is required before ordering.");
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
