package com.example.b2bcrm.history;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/history")
public class HistoryController {

    private final HistoryService historyService;

    public HistoryController(HistoryService historyService) {
        this.historyService = historyService;
    }

    @GetMapping
    public HistoryResponse listHistory(
        @RequestParam(required = false) Long dealId, @RequestParam(required = false) Long before
    ) {
        return historyService.findHistory(dealId, before);
    }
}
