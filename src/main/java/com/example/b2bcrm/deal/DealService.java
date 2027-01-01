package com.example.b2bcrm.deal;

import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import com.example.b2bcrm.attachment.AttachmentRepository;
import com.example.b2bcrm.customer.CustomerService;
import com.example.b2bcrm.deal.dto.DealCloseRequest;
import com.example.b2bcrm.deal.dto.DealCreateRequest;
import com.example.b2bcrm.deal.dto.DealMoveRequest;
import com.example.b2bcrm.deal.dto.DealResponse;
import com.example.b2bcrm.deal.dto.DealUpdateRequest;
import com.example.b2bcrm.deal.mapper.DealMapper;
import com.example.b2bcrm.history.ChangeAction;
import com.example.b2bcrm.history.ChangeRecorder;
import com.example.b2bcrm.quote.QuoteRepository;
import com.example.b2bcrm.quote.SalesOrderRepository;
import com.example.b2bcrm.user.AppUser;
import com.example.b2bcrm.user.JobLevel;
import com.example.b2bcrm.user.UserService;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class DealService {

    private final DealRepository dealRepository;
    private final UserService userService;
    private final DealMapper dealMapper;
    private final DealVisibility dealVisibility;
    private final QuoteRepository quoteRepository;
    private final SalesOrderRepository orderRepository;
    private final CustomerService customerService;
    private final AttachmentRepository attachmentRepository;
    private final ChangeRecorder changeRecorder;

    public DealService(
        DealRepository dealRepository,
        UserService userService,
        DealMapper dealMapper,
        DealVisibility dealVisibility,
        QuoteRepository quoteRepository,
        SalesOrderRepository orderRepository,
        CustomerService customerService,
        AttachmentRepository attachmentRepository,
        ChangeRecorder changeRecorder
    ) {
        this.dealRepository = dealRepository;
        this.userService = userService;
        this.dealMapper = dealMapper;
        this.dealVisibility = dealVisibility;
        this.quoteRepository = quoteRepository;
        this.orderRepository = orderRepository;
        this.customerService = customerService;
        this.attachmentRepository = attachmentRepository;
        this.changeRecorder = changeRecorder;
    }

    public List<DealResponse> findDeals(String search, String stage, String priority) {
        String normalizedSearch = normalize(search);
        String normalizedStage = normalize(stage);
        String normalizedPriority = normalize(priority);

        Predicate<Deal> visible = dealVisibility.visibleTo(userService.currentUser());

        return dealRepository.findAll().stream()
            .filter(deal -> matchesStage(deal, normalizedStage))
            .filter(deal -> matchesPriority(deal, normalizedPriority))
            .sorted(Comparator.comparing(Deal::getCloseDate))
            .map(deal -> dealMapper.toResponse(deal, visible.test(deal)))
            .filter(deal -> matchesSearch(deal, normalizedSearch))
            .collect(Collectors.toList());
    }

    public DealResponse findDeal(Long id) {
        return toResponse(getDeal(id));
    }

    @Transactional
    public DealResponse createDeal(DealCreateRequest request) {
        requireCreatableStage(request.getStage());
        Deal deal = dealMapper.toEntity(request);
        deal.setCompany(customerService.knownNameOf(request.getCompany(), null));
        if (deal.getStage() == DealStage.ACCESS) {
            requireAccessStart(deal, userService.currentUser());
            requireCustomerAndBudget(deal);
        }
        dealRepository.save(deal);
        changeRecorder.recordChange(
            ChangeAction.DEAL_CREATED, deal.getId(), deal.getCompany(), Map.of(), dealMapper.toHistoryValues(deal));
        return toResponse(deal);
    }

    @Transactional
    public DealResponse updateDeal(Long id, DealUpdateRequest request) {
        Deal deal = getDealForUpdate(id);
        requireEditPermission(deal, userService.currentUser());
        if (request.getStage() != deal.getStage()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Stage can only be changed by moving the deal."
            );
        }
        requireClosedProbabilityKept(deal, request.getProbability());
        String previousCompany = deal.getCompany();
        Map<String, String> before = dealMapper.toHistoryValues(deal);
        dealMapper.updateEntity(deal, request);
        deal.setCompany(customerService.knownNameOf(request.getCompany(), id));
        if (!Deal.companyKey(previousCompany).equals(Deal.companyKey(deal.getCompany()))) {
            deal.markCompanyChanged();
        }
        dealRepository.save(deal);
        changeRecorder.recordChange(
            ChangeAction.DEAL_UPDATED, id, deal.getCompany(), before, dealMapper.toHistoryValues(deal));
        customerService.removeUnusedDetails(previousCompany);
        return toResponse(deal);
    }

    @Transactional
    public DealResponse moveDeal(Long id, DealMoveRequest request) {
        Deal deal = getDealForUpdate(id);
        AppUser actor = userService.currentUser();
        requireMovePermission(deal, actor);
        Map<String, String> before = dealMapper.toHistoryValues(deal);

        if ("next".equalsIgnoreCase(request.getDirection())) {
            DealStage nextStage = deal.getStage().next();
            validateForwardMove(deal, nextStage, actor);
            moveTo(deal, nextStage);
        } else if ("back".equalsIgnoreCase(request.getDirection()) || "previous".equalsIgnoreCase(request.getDirection())) {
            if (deal.getStage() == DealStage.CLOSED) {
                requireReopenPermission(deal, actor);
                deal.reopen();
            } else {
                moveTo(deal, deal.getStage().previous());
            }
        } else {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Direction must be next or back.");
        }

        dealRepository.saveAndFlush(deal);
        changeRecorder.recordChange(
            ChangeAction.DEAL_MOVED, id, deal.getCompany(), before, dealMapper.toHistoryValues(deal));
        return toResponse(deal);
    }

    private void moveTo(Deal deal, DealStage stage) {
        deal.setStage(stage);
        deal.setProbability(stage.getDefaultProbability());
    }

    /** 실주는 어느 단계에서든, 수주는 주문이 있는 Award에서만 종료할 수 있다. */
    @Transactional
    public DealResponse closeDeal(Long id, DealCloseRequest request) {
        Deal deal = getDealForUpdate(id);
        AppUser actor = userService.currentUser();
        requireMovePermission(deal, actor);
        requireOwnerOrAdmin(deal, actor);
        requireOpen(deal);
        boolean won = request.outcome() == DealOutcome.WON;
        if (won) {
            requireWinnable(deal, request.lossReason());
        } else {
            requireLosable(deal, request.lossReason());
        }

        Map<String, String> before = dealMapper.toHistoryValues(deal);
        deal.close(request.outcome(), request.lossReason());
        dealRepository.saveAndFlush(deal);
        changeRecorder.recordChange(
            won ? ChangeAction.DEAL_WON : ChangeAction.DEAL_LOST,
            id, deal.getCompany(), before, dealMapper.toHistoryValues(deal));
        return toResponse(deal);
    }

    private DealResponse toResponse(Deal deal) {
        return dealMapper.toResponse(deal, dealVisibility.visibleTo(userService.currentUser()).test(deal));
    }

    /** 내용을 볼 수 있는 사람만 옮길 수 있다. Award 승인, 종료, 종료 되돌리기는 여기에 더해 따로 확인한다. */
    private void requireMovePermission(Deal deal, AppUser actor) {
        if (!dealVisibility.visibleTo(actor).test(deal)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Only the owner's team, a PM or above, or an admin can move this deal.");
        }
    }

    private void validateForwardMove(Deal deal, DealStage nextStage, AppUser actor) {
        if (nextStage == DealStage.CLOSED) {
            requireOpen(deal);
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Close the deal as won or lost instead.");
        }

        if (deal.getStage() == DealStage.REGISTRATION && nextStage == DealStage.ACCESS) {
            requireCustomerAndBudget(deal);
            return;
        }

        if (deal.getStage() == DealStage.ACCESS && nextStage == DealStage.GO_NO_GO) {
            requireOpportunityLocationAndItems(deal);
            return;
        }

        if (deal.getStage() == DealStage.GO_NO_GO && nextStage == DealStage.AWARD) {
            requireAdmin(actor);
        }
    }

    private void requireOpen(Deal deal) {
        if (deal.getStage() == DealStage.CLOSED) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "This deal is already closed.");
        }
    }

    private void requireWinnable(Deal deal, LossReason lossReason) {
        if (lossReason != null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Only a lost deal can have a loss reason.");
        }
        if (deal.getStage() != DealStage.AWARD) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Only an Award deal can be closed as won.");
        }
        if (!orderRepository.existsByQuoteDealId(deal.getId())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "A deal needs an order to be closed as won.");
        }
    }

    private void requireLosable(Deal deal, LossReason lossReason) {
        if (lossReason == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Choose a reason to close the deal as lost.");
        }
        if (orderRepository.existsByQuoteDealId(deal.getId())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "A deal with an order cannot be closed as lost.");
        }
    }

    /** 종료한 Deal의 확률은 결과로 정해진다. 바꿀 수 있으면 실주한 금액이 예상 금액에 다시 들어간다. */
    private void requireClosedProbabilityKept(Deal deal, Integer probability) {
        if (deal.getStage() == DealStage.CLOSED && !deal.getProbability().equals(probability)) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "The probability of a closed deal cannot be changed.");
        }
    }

    private void requireCustomerAndBudget(Deal deal) {
        if (isBlank(deal.getCompany()) || isBlank(deal.getContact()) || deal.getValue().signum() <= 0) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Registration to Access requires customer information and a budget value."
            );
        }
    }

    private void requireOpportunityLocationAndItems(Deal deal) {
        if (isBlank(deal.getOpportunityLocation()) || isBlank(deal.getExpectedItems())) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Access to Go - No Go requires opportunity location and expected items or materials."
            );
        }
    }

    private void requireAdmin(AppUser actor) {
        if (!userService.isAdmin(actor)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN,
                "Only an admin can approve a Go - No Go deal for Award."
            );
        }
    }

    private void requireOwnerOrAdmin(Deal deal, AppUser actor) {
        if (!isOwnerOrAdmin(deal, actor)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN,
                "Only the deal owner or an admin can close a deal."
            );
        }
    }

    private void requireCreatableStage(DealStage stage) {
        if (stage != DealStage.REGISTRATION && stage != DealStage.ACCESS) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "New deals must start at Registration or Access."
            );
        }
    }

    /**
     * 현장에서 미리 합의할 수 있는 PM 이상과 관리자는 어느 고객이든, 영업사원은 재주문만 Access에서 시작할 수 있다.
     * 다른 팀의 고객인지 알아낼 수 없도록 본인이 볼 수 있는 Deal의 주문만 재주문의 근거로 본다.
     */
    private void requireAccessStart(Deal deal, AppUser actor) {
        if (userService.isAdmin(actor) || actor.getJobLevel().isAtLeast(JobLevel.PM)) {
            return;
        }
        if (!customerService.hasVisibleOrder(deal.getCompany())) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN,
                "Only a PM or above can start at Access, unless your team already has an order from this company."
            );
        }
    }

    private void requireEditPermission(Deal deal, AppUser actor) {
        if (!isOwnerOrAdmin(deal, actor)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN,
                "Only the deal owner or an admin can edit or delete a deal."
            );
        }
    }

    private void requireReopenPermission(Deal deal, AppUser actor) {
        if (!isOwnerOrAdmin(deal, actor)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN,
                "Only the deal owner or an admin can reopen a Closed deal."
            );
        }
    }

    private boolean isOwnerOrAdmin(Deal deal, AppUser actor) {
        return userService.isAdmin(actor) || deal.getOwner().equalsIgnoreCase(actor.getUsername());
    }

    @Transactional
    public void deleteDeal(Long id) {
        Deal deal = getDeal(id);
        requireEditPermission(deal, userService.currentUser());
        if (quoteRepository.existsByDealId(id)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "A deal with quotes cannot be deleted.");
        }
        attachmentRepository.deleteByDealId(id);
        dealRepository.delete(deal);
        changeRecorder.recordChange(
            ChangeAction.DEAL_DELETED, id, deal.getCompany(), dealMapper.toHistoryValues(deal), Map.of());
        customerService.removeUnusedDetails(deal.getCompany());
    }

    /** 이 사용자가 수정할 수 있는 Deal만 돌려준다. */
    public Deal getEditableDeal(Long id, AppUser actor) {
        Deal deal = getDeal(id);
        requireEditPermission(deal, actor);
        return deal;
    }

    /** 고객 정보와 금액을 볼 수 있는 Deal인지 확인한다. */
    public void requireVisible(Deal deal, AppUser viewer) {
        if (!dealVisibility.visibleTo(viewer).test(deal)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Only the owner's team, a PM or above, or an admin can view these files.");
        }
    }

    public Deal getDeal(Long id) {
        return dealRepository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Deal not found."));
    }

    private Deal getDealForUpdate(Long id) {
        return dealRepository.findWithLockById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Deal not found."));
    }

    /** 가린 값으로는 찾지 않는다. 검색 결과로 가린 내용을 알아낼 수 있기 때문이다. */
    private boolean matchesSearch(DealResponse deal, String search) {
        String searchable = Stream.of(
            deal.getCompany(),
            deal.getContact(),
            deal.getOwner(),
            deal.getStage(),
            deal.getPriority(),
            deal.getNextAction(),
            deal.getOpportunityLocation(),
            deal.getExpectedItems()
        ).filter(Objects::nonNull).collect(Collectors.joining(" ")).toLowerCase(Locale.ROOT);

        return searchable.contains(search);
    }

    private boolean matchesStage(Deal deal, String stage) {
        return stage.isEmpty()
            || "all".equals(stage)
            || deal.getStage().name().toLowerCase(Locale.ROOT).equals(stage)
            || deal.getStage().getLabel().toLowerCase(Locale.ROOT).equals(stage);
    }

    private boolean matchesPriority(Deal deal, String priority) {
        return priority.isEmpty()
            || "all".equals(priority)
            || deal.getPriority().name().toLowerCase(Locale.ROOT).equals(priority)
            || deal.getPriority().getLabel().toLowerCase(Locale.ROOT).equals(priority);
    }

    private String normalize(String value) {
        return value == null ? "" : value.trim().toLowerCase(Locale.ROOT);
    }

    private boolean isBlank(String value) {
        return value == null || value.trim().isEmpty();
    }
}
