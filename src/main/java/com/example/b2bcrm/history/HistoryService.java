package com.example.b2bcrm.history;

import java.util.List;
import com.example.b2bcrm.deal.Deal;
import com.example.b2bcrm.deal.DealRepository;
import com.example.b2bcrm.deal.DealVisibility;
import com.example.b2bcrm.user.AppUser;
import com.example.b2bcrm.user.UserService;
import org.springframework.data.domain.Limit;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class HistoryService {

    private static final int PAGE_SIZE = 50;

    private final ChangeLogRepository changeLogRepository;
    private final DealRepository dealRepository;
    private final DealVisibility dealVisibility;
    private final UserService userService;

    public HistoryService(
        ChangeLogRepository changeLogRepository,
        DealRepository dealRepository,
        DealVisibility dealVisibility,
        UserService userService
    ) {
        this.changeLogRepository = changeLogRepository;
        this.dealRepository = dealRepository;
        this.dealVisibility = dealVisibility;
        this.userService = userService;
    }

    /** PM 이상과 관리자는 지워진 Deal, 고객사, 사용자 이력까지 모두 보고, 영업사원은 지금 볼 수 있는 Deal의 이력만 본다. */
    @Transactional(readOnly = true)
    public HistoryResponse findHistory(Long dealId, Long before) {
        AppUser viewer = userService.currentUser();
        long upTo = before == null ? Long.MAX_VALUE : before;
        Limit limit = Limit.of(PAGE_SIZE + 1);
        List<ChangeLog> logs = dealId == null && dealVisibility.seesEverything(viewer)
            ? changeLogRepository.findByIdLessThanOrderByIdDesc(upTo, limit)
            : changeLogRepository.findByDealIdInAndIdLessThanOrderByIdDesc(readableDealIds(dealId, viewer), upTo, limit);
        return new HistoryResponse(
            logs.stream().limit(PAGE_SIZE).map(HistoryResponse.Item::from).toList(), logs.size() > PAGE_SIZE);
    }

    private List<Long> readableDealIds(Long dealId, AppUser viewer) {
        if (dealId == null) {
            return dealRepository.findAll().stream()
                .filter(dealVisibility.visibleTo(viewer))
                .map(Deal::getId)
                .toList();
        }
        if (!dealVisibility.seesEverything(viewer)) {
            Deal deal = dealRepository.findById(dealId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Deal not found."));
            if (!dealVisibility.visibleTo(viewer).test(deal)) {
                throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN, "Only the owner's team, a PM or above, or an admin can view this history.");
            }
        }
        return List.of(dealId);
    }
}
