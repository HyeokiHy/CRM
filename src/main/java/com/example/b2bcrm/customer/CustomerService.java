package com.example.b2bcrm.customer;

import java.math.BigDecimal;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;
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
 * 고객사는 따로 저장하지 않고 Deal의 회사 이름으로 모은다. 대소문자만 다르면 같은 고객사다.
 * 등록 절차가 없으므로, 이미 등록된 회사인지로 다른 팀의 고객을 알아낼 수 없다.
 */
@Service
public class CustomerService {

    private final DealRepository dealRepository;
    private final SalesOrderRepository orderRepository;
    private final DealVisibility dealVisibility;
    private final UserService userService;

    public CustomerService(
        DealRepository dealRepository,
        SalesOrderRepository orderRepository,
        DealVisibility dealVisibility,
        UserService userService
    ) {
        this.dealRepository = dealRepository;
        this.orderRepository = orderRepository;
        this.dealVisibility = dealVisibility;
        this.userService = userService;
    }

    @Transactional(readOnly = true)
    public List<CustomerResponse> findCustomers() {
        Map<Long, List<SalesOrder>> ordersByDeal = orderRepository.findAllWithDeal().stream()
            .collect(Collectors.groupingBy(order -> order.getQuote().getDeal().getId()));

        return dealRepository.findAllByOrderByIdDesc().stream()
            .filter(dealVisibility.visibleTo(userService.currentUser()))
            .collect(Collectors.groupingBy(deal -> Deal.companyKey(deal.getCompany())))
            .values().stream()
            .map(deals -> toResponse(deals, ordersByDeal))
            .sorted(Comparator.comparing(CustomerResponse::name, String.CASE_INSENSITIVE_ORDER))
            .toList();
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

    /** 모든 담당자의 Deal이 함께 바뀌므로 모든 Deal을 볼 수 있는 PM 이상과 관리자만 할 수 있다. */
    @Transactional
    public void renameCustomer(CustomerRenameRequest request) {
        requireRenamePermission(userService.currentUser());
        List<Deal> deals = dealsOf(request.name()).toList();
        if (deals.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Customer not found.");
        }
        String company = isSameCompany(deals.get(0), request.newName())
            ? Deal.cleanCompany(request.newName())
            : knownNameOf(request.newName(), null);
        deals.forEach(deal -> deal.setCompany(company));
    }

    private void requireRenamePermission(AppUser actor) {
        if (!userService.isAdmin(actor) && !actor.getJobLevel().isAtLeast(JobLevel.PM)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Only a PM or above, or an admin can rename a customer.");
        }
    }

    private CustomerResponse toResponse(List<Deal> deals, Map<Long, List<SalesOrder>> ordersByDeal) {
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
        // 최신순이라 마지막이 가장 먼저 만든 Deal이다.
        return new CustomerResponse(deals.get(deals.size() - 1).getCompany(), orderTotal, histories);
    }
}
