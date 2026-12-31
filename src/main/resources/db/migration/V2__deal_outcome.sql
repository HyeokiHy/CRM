-- 종료한 Deal의 수주·실주 결과, 실주 이유, 종료하기 직전 단계.
alter table deals add column outcome varchar(16) constraint deals_outcome_check check (outcome in ('WON','LOST'));
alter table deals add column loss_reason varchar(16) constraint deals_loss_reason_check check (loss_reason in ('PRICE','COMPETITOR','BUDGET','SCHEDULE','OTHER'));
alter table deals add column closed_from varchar(32) constraint deals_closed_from_check check (closed_from in ('REGISTRATION','ACCESS','GO_NO_GO','AWARD','CLOSED'));

-- 예전에는 Award에서만 종료할 수 있었다.
update deals set closed_from = 'AWARD' where stage = 'CLOSED';
-- 주문이 있으면 수주로 본다. 나머지는 근거가 없으므로 결과를 비워 두고 수주율에서 뺀다.
update deals set outcome = 'WON'
where stage = 'CLOSED'
  and exists (select 1 from quotes q join sales_orders o on o.quote_id = q.id where q.deal_id = deals.id);
