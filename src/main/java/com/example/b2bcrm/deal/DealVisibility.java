package com.example.b2bcrm.deal;

import java.util.List;
import java.util.function.Predicate;
import com.example.b2bcrm.user.AppUser;
import com.example.b2bcrm.user.JobLevel;
import com.example.b2bcrm.user.UserService;
import org.springframework.stereotype.Component;

/**
 * 고객 정보와 금액을 볼 수 있는 Deal을 정한다. 단계도 볼 수 있는 Deal만 옮길 수 있다.
 * 영업사원은 본인과 같은 팀 동료가 담당하는 Deal만, PM 이상과 관리자는 모두 볼 수 있다.
 */
@Component
public class DealVisibility {

    private final UserService userService;

    public DealVisibility(UserService userService) {
        this.userService = userService;
    }

    public boolean seesEverything(AppUser viewer) {
        return userService.isAdmin(viewer) || viewer.getJobLevel().isAtLeast(JobLevel.PM);
    }

    public Predicate<Deal> visibleTo(AppUser viewer) {
        if (seesEverything(viewer)) {
            return deal -> true;
        }
        List<String> owners = userService.usernamesInTeamOf(viewer);
        return deal -> owners.stream().anyMatch(deal.getOwner()::equalsIgnoreCase);
    }
}
