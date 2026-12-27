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

    /**
     * 관리자는 모두 보고, PM 이상은 사용자 이력을 뺀 모두를 본다. 지워진 Deal과 고객사 정보의 이력도 포함한다.
     * 영업사원은 지금 볼 수 있는 Deal의 이력만 본다.
     */
    @Transactional(readOnly = true)
    public HistoryResponse findHistory(Long dealId, Long before) {
        AppUser viewer = userService.currentUser();
        List<ChangeLog> logs = findLogs(dealId, viewer, before == null ? Long.MAX_VALUE : before, Limit.of(PAGE_SIZE + 1));
        return new HistoryResponse(
            logs.stream().limit(PAGE_SIZE).map(HistoryResponse.Item::from).toList(), logs.size() > PAGE_SIZE);
    }

    private List<ChangeLog> findLogs(Long dealId, AppUser viewer, long before, Limit limit) {
        if (dealId != null || !dealVisibility.seesEverything(viewer)) {
            return changeLogRepository.findByDealIdInAndIdLessThanOrderByIdDesc(
                readableDealIds(dealId, viewer), before, limit);
        }
        if (userService.isAdmin(viewer)) {
            return changeLogRepository.findByIdLessThanOrderByIdDesc(before, limit);
        }
        List<String> aboutUsers = ChangeAction.ABOUT_USERS.stream().map(Enum::name).toList();
        return changeLogRepository.findByActionNotInAndIdLessThanOrderByIdDesc(aboutUsers, before, limit);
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
