package com.example.b2bcrm.dashboard;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import com.example.b2bcrm.dashboard.DashboardResponse.LostDeals;
import com.example.b2bcrm.dashboard.DashboardResponse.Sales;
import com.example.b2bcrm.dashboard.DashboardResponse.StageConversion;
import com.example.b2bcrm.dashboard.DashboardResponse.WaitingApproval;
import com.example.b2bcrm.dashboard.DashboardResponse.WaitingQuotes;
import com.example.b2bcrm.deal.Deal;
import com.example.b2bcrm.deal.DealOutcome;
import com.example.b2bcrm.deal.DealRepository;
import com.example.b2bcrm.deal.DealStage;
import com.example.b2bcrm.deal.DealVisibility;
import com.example.b2bcrm.deal.LossReason;
import com.example.b2bcrm.history.ChangeAction;
import com.example.b2bcrm.history.ChangeLogRepository;
import com.example.b2bcrm.history.StageRecord;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.quote.Quote;
import com.example.b2bcrm.quote.QuoteRepository;
import com.example.b2bcrm.user.JobLevel;
import com.example.b2bcrm.user.UserService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * 실적 대시보드. 볼 수 없는 Deal은 계산에 넣지 않는다.
 * 합계나 건수에 넣으면, 보이는 Deal을 빼서 다른 팀의 금액과 진행 상황을 알아낼 수 있다.
 */
@Service
public class DashboardService {

    private final DealRepository dealRepository;
    private final QuoteRepository quoteRepository;
    private final ChangeLogRepository changeLogRepository;
    private final DealVisibility dealVisibility;
    private final UserService userService;

    public DashboardService(
        DealRepository dealRepository,
        QuoteRepository quoteRepository,
        ChangeLogRepository changeLogRepository,
        DealVisibility dealVisibility,
        UserService userService
    ) {
        this.dealRepository = dealRepository;
        this.quoteRepository = quoteRepository;
        this.changeLogRepository = changeLogRepository;
        this.dealVisibility = dealVisibility;
        this.userService = userService;
    }

    @Transactional(readOnly = true)
    public DashboardResponse summarize() {
        Predicate<Deal> visible = dealVisibility.visibleTo(userService.currentUser());
        List<Deal> all = dealRepository.findAll();
        List<Deal> deals = all.stream().filter(visible).toList();
        return new DashboardResponse(
            deals.size() < all.size(),
            salesOf(null, deals),
            salesByTeam(deals),
            lossReasons(deals),
            conversions(deals),
            waitingQuotes(visible));
    }

    /** 팀 순서대로, 팀이 없는 담당자는 마지막에 둔다. */
    private List<Sales> salesByTeam(List<Deal> deals) {
        Map<String, ProductFamily> teams = userService.teamsByUsername();
        Map<ProductFamily, List<Deal>> byTeam = new HashMap<>();
        deals.forEach(deal -> byTeam
            .computeIfAbsent(teams.get(deal.getOwner().toLowerCase(Locale.ROOT)), team -> new ArrayList<>())
            .add(deal));
        return Stream.concat(Arrays.stream(ProductFamily.values()), Stream.of((ProductFamily) null))
            .filter(byTeam::containsKey)
            .map(team -> salesOf(team, byTeam.get(team)))
            .toList();
    }

    private Sales salesOf(ProductFamily team, List<Deal> deals) {
        List<Deal> open = deals.stream().filter(deal -> deal.getStage() != DealStage.CLOSED).toList();
        List<Deal> won = withOutcome(deals, DealOutcome.WON);
        List<Deal> lost = withOutcome(deals, DealOutcome.LOST);
        return new Sales(
            team,
            open.size(),
            sum(open, Deal::getValue),
            sum(open, deal -> deal.getValue().multiply(BigDecimal.valueOf(deal.getProbability(), 2)))
                .setScale(2, RoundingMode.HALF_UP),
            won.size(),
            sum(won, Deal::getValue),
            lost.size(),
            sum(lost, Deal::getValue),
            deals.size() - open.size() - won.size() - lost.size(),
            percent(won.size(), won.size() + lost.size()));
    }

    private List<Deal> withOutcome(List<Deal> deals, DealOutcome outcome) {
        return deals.stream().filter(deal -> deal.getOutcome() == outcome).toList();
    }

    private List<LostDeals> lossReasons(List<Deal> deals) {
        Map<LossReason, List<Deal>> lost = withOutcome(deals, DealOutcome.LOST).stream()
            .collect(Collectors.groupingBy(Deal::getLossReason));
        return Arrays.stream(LossReason.values())
            .filter(lost::containsKey)
            .map(reason -> new LostDeals(reason, lost.get(reason).size(), sum(lost.get(reason), Deal::getValue)))
            .toList();
    }

    private BigDecimal sum(List<Deal> deals, Function<Deal, BigDecimal> amount) {
        return deals.stream().map(amount).reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    /**
     * 처음 시작한 단계부터 가장 멀리 간 단계까지 거친 것으로 본다. 되돌린 Deal도 한 번 간 단계는 거친 것이다.
     * 실주로 종료한 Deal은 종료 직전 단계까지만 간 것으로 본다. 그래서 Closed까지 간 것은 수주와 결과가 없는 예전 종료다.
     * 이력이 생기기 전에 만든 Deal은 시작 단계를 알 수 없어 Registration에서 시작한 것으로 본다.
     */
    private List<StageConversion> conversions(List<Deal> deals) {
        Map<Long, DealStage> started = new HashMap<>();
        Map<Long, DealStage> furthest = new HashMap<>();
        deals.forEach(deal -> furthest.put(
            deal.getId(), deal.getOutcome() == DealOutcome.LOST ? deal.getClosedFrom() : deal.getStage()));
        for (StageRecord record : changeLogRepository.findStageRecords()) {
            DealStage stage = DealStage.valueOf(record.stage());
            if (record.action().equals(ChangeAction.DEAL_CREATED.name())) {
                started.put(record.dealId(), stage);
            }
            furthest.computeIfPresent(record.dealId(), (id, reached) -> stage.compareTo(reached) > 0 ? stage : reached);
        }
        return Arrays.stream(DealStage.values())
            .filter(stage -> stage != stage.next())
            .map(stage -> {
                List<DealStage> passed = furthest.entrySet().stream()
                    .filter(deal -> started.getOrDefault(deal.getKey(), DealStage.REGISTRATION).compareTo(stage) <= 0)
                    .map(Map.Entry::getValue)
                    .filter(reached -> reached.compareTo(stage) >= 0)
                    .toList();
                int advanced = (int) passed.stream().filter(reached -> reached != stage).count();
                return new StageConversion(stage, passed.size(), advanced, percent(advanced, passed.size()));
            })
            .toList();
    }

    private BigDecimal percent(int part, int whole) {
        return whole == 0 ? null : BigDecimal.valueOf(part * 100L).divide(BigDecimal.valueOf(whole), 1, RoundingMode.HALF_UP);
    }

    private WaitingQuotes waitingQuotes(Predicate<Deal> visible) {
        List<Quote> quotes = quoteRepository.findWaiting().stream()
            .filter(quote -> visible.test(quote.getDeal()))
            .toList();
        Map<ProductFamily, Long> families = quotes.stream()
            .map(Quote::getWaitingFamilies)
            .flatMap(Collection::stream)
            .collect(Collectors.groupingBy(Function.identity(), Collectors.counting()));
        Map<JobLevel, Long> levels = quotes.stream()
            .map(Quote::getWaitingLevel)
            .filter(Objects::nonNull)
            .collect(Collectors.groupingBy(Function.identity(), Collectors.counting()));
        return new WaitingQuotes(quotes.size(), Stream.concat(
            Arrays.stream(ProductFamily.values()).filter(families::containsKey)
                .map(family -> new WaitingApproval(family, null, families.get(family).intValue())),
            Arrays.stream(JobLevel.values()).filter(levels::containsKey)
                .map(level -> new WaitingApproval(null, level, levels.get(level).intValue()))).toList());
    }
}
