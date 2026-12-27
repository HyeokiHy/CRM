package com.example.b2bcrm.customer;

import java.math.BigDecimal;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import com.example.b2bcrm.customer.dto.CustomerDetailsRequest;
import com.example.b2bcrm.customer.dto.CustomerRenameRequest;
import com.example.b2bcrm.customer.dto.CustomerResponse;
import com.example.b2bcrm.deal.Deal;
import com.example.b2bcrm.deal.DealRepository;
import com.example.b2bcrm.deal.DealVisibility;
import com.example.b2bcrm.quote.SalesOrder;
import com.example.b2bcrm.quote.SalesOrderRepository;
import com.example.b2bcrm.user.AppUser;
import com.example.b2bcrm.user.JobLevel;
import com.example.b2bcrm.user.UserService;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

/**
 * 고객사 이름은 따로 저장하지 않고 Deal의 회사 이름으로 모은다. 대소문자만 다르면 같은 고객사다.
 * 등록 절차가 없으므로, 이미 등록된 회사인지로 다른 팀의 고객을 알아낼 수 없다.
 */
@Service
public class CustomerService {

    private final DealRepository dealRepository;
    private final SalesOrderRepository orderRepository;
    private final CustomerDetailsRepository detailsRepository;
    private final DealVisibility dealVisibility;
    private final UserService userService;

    public CustomerService(
        DealRepository dealRepository,
        SalesOrderRepository orderRepository,
        CustomerDetailsRepository detailsRepository,
        DealVisibility dealVisibility,
        UserService userService
    ) {
        this.dealRepository = dealRepository;
        this.orderRepository = orderRepository;
        this.detailsRepository = detailsRepository;
        this.dealVisibility = dealVisibility;
        this.userService = userService;
    }

    @Transactional(readOnly = true)
    public List<CustomerResponse> findCustomers() {
        Map<Long, List<SalesOrder>> ordersByDeal = orderRepository.findAllWithDeal().stream()
            .collect(Collectors.groupingBy(order -> order.getQuote().getDeal().getId()));

        Map<String, CustomerDetails> detailsByCompany = detailsRepository.findAll().stream()
            .collect(Collectors.toMap(CustomerDetails::getCompanyKey, Function.identity()));
        Predicate<Deal> visible = dealVisibility.visibleTo(userService.currentUser());

        return dealRepository.findAllByOrderByIdDesc().stream()
            .collect(Collectors.groupingBy(deal -> Deal.companyKey(deal.getCompany())))
            .entrySet().stream()
            .filter(customer -> customer.getValue().stream().anyMatch(visible))
            .map(customer -> toResponse(
                customer.getValue().stream().filter(visible).toList(),
                visible.test(firstDealOf(customer.getValue())) ? detailsByCompany.get(customer.getKey()) : null,
                ordersByDeal))
            .sorted(Comparator.comparing(CustomerResponse::name, String.CASE_INSENSITIVE_ORDER))
            .toList();
    }

    /**
     * 고객사 정보는 그 고객사와 먼저 거래를 시작한 팀에게만 보인다.
     * 다른 팀 영업사원이 회사 이름으로 Deal을 만들거나 바꿔 정보를 꺼내 볼 수 없게 하기 위해서다.
     */
    private Deal firstDealOf(List<Deal> deals) {
        return deals.stream()
            .min(Comparator.comparing(Deal::getCustomerSince).thenComparing(Deal::getId))
            .orElseThrow();
    }

    /** 대소문자만 다른 고객사가 있으면 그 표기를 쓴다. 볼 수 없는 Deal의 표기는 드러나지 않게 쓰지 않는다. */
    public String knownNameOf(String company, Long ownDealId) {
        Predicate<Deal> visible = dealVisibility.visibleTo(userService.currentUser());
        String cleaned = Deal.cleanCompany(company);
        return dealsOf(cleaned)
            .filter(deal -> !deal.getId().equals(ownDealId))
            .filter(visible)
            .map(Deal::getCompany)
            .findFirst()
            .orElse(cleaned);
    }

    /** 본인이 볼 수 있는 Deal 중 이 회사의 주문이 있는지. */
    @Transactional(readOnly = true)
    public boolean hasVisibleOrder(String company) {
        return orderRepository.findAllWithDeal().stream()
            .map(order -> order.getQuote().getDeal())
            .filter(deal -> isSameCompany(deal, company))
            .anyMatch(dealVisibility.visibleTo(userService.currentUser()));
    }

    /** 최신순으로 돌려준다. */
    private Stream<Deal> dealsOf(String company) {
        return dealRepository.findAllByOrderByIdDesc().stream().filter(deal -> isSameCompany(deal, company));
    }

    private boolean isSameCompany(Deal deal, String company) {
        return Deal.companyKey(deal.getCompany()).equals(Deal.companyKey(company));
    }

    @Transactional
    public void saveDetails(CustomerDetailsRequest request) {
        requireManagePermission(userService.currentUser());
        requireDealsOf(request.name());
        String digits = blankToNull(request.businessNumber()) == null ? null : request.businessNumber().replaceAll("\\D", "");
        detailsRepository.save(new CustomerDetails(
            Deal.companyKey(request.name()),
            blankToNull(request.address()),
            digits == null ? null : digits.replaceFirst("(\\d{3})(\\d{2})(\\d{5})", "$1-$2-$3"),
            blankToNull(request.contact())));
    }

    /** Deal을 지우거나 회사를 바꿔 고객사가 없어지면 정보도 지운다. 나중에 같은 이름을 쓰는 다른 팀에게 보이지 않게 한다. */
    @Transactional
    public void removeUnusedDetails(String company) {
        if (dealsOf(company).findAny().isEmpty()) {
            detailsRepository.deleteById(Deal.companyKey(company));
        }
    }

    private String blankToNull(String value) {
        return value == null || value.isBlank() ? null : value.trim();
    }

    private List<Deal> requireDealsOf(String company) {
        List<Deal> deals = dealsOf(company).toList();
        if (deals.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Customer not found.");
        }
        return deals;
    }

    /** 모든 담당자의 Deal이 함께 바뀌므로 모든 Deal을 볼 수 있는 PM 이상과 관리자만 할 수 있다. */
    @Transactional
    public void renameCustomer(CustomerRenameRequest request) {
        requireManagePermission(userService.currentUser());
        List<Deal> deals = requireDealsOf(request.name());
        String company = isSameCompany(deals.get(0), request.newName())
            ? Deal.cleanCompany(request.newName())
            : knownNameOf(request.newName(), null);
        deals.forEach(deal -> deal.setCompany(company));
        moveDetails(Deal.companyKey(request.name()), Deal.companyKey(company));
    }

    private void moveDetails(String oldKey, String newKey) {
        if (oldKey.equals(newKey)) {
            return;
        }
        detailsRepository.findById(oldKey).ifPresent(old -> {
            CustomerDetails target = detailsRepository.findById(newKey)
                .orElseGet(() -> new CustomerDetails(newKey, null, null, null));
            detailsRepository.save(target.filledWith(old));
            detailsRepository.delete(old);
        });
    }

    private void requireManagePermission(AppUser actor) {
        if (!userService.isAdmin(actor) && !actor.getJobLevel().isAtLeast(JobLevel.PM)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Only a PM or above, or an admin can change a customer.");
        }
    }

    private CustomerResponse toResponse(
        List<Deal> deals, CustomerDetails details, Map<Long, List<SalesOrder>> ordersByDeal
    ) {
        List<CustomerResponse.DealHistory> histories = deals.stream()
            .map(deal -> new CustomerResponse.DealHistory(
                deal.getId(), deal.getOwner(), deal.getStage().name(), deal.getValue(), deal.getCloseDate(),
                ordersByDeal.getOrDefault(deal.getId(), List.of()).stream()
                    .map(order -> new CustomerResponse.Order(order.getOrderNumber(), order.getTotal(), order.getOrderedAt()))
                    .toList()))
            .toList();
        BigDecimal orderTotal = histories.stream()
            .flatMap(history -> history.orders().stream())
            .map(CustomerResponse.Order::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        return new CustomerResponse(
            firstDealOf(deals).getCompany(),
            details == null ? null : new CustomerResponse.Details(
                details.getAddress(), details.getBusinessNumber(), details.getContact()),
            orderTotal,
            histories);
    }
}
