-- 성능 테스트용 데이터. 영업기회 번호 :from ~ :to 만큼 추가한다.
-- 고객사마다 영업기회 10건, 절반에 견적 1건, 견적의 80%는 주문 완료, 영업기회마다 이력 5건이다.
-- 직접 실행: psql -v from=1 -v to=5000 -d <DB> -f performance/data.sql

insert into app_users (username, password, role, job_level, team, created_at)
select 'Rep ' || n, '!', 'USER', 'SALES', (array['PACKAGING','SAFETY','AUTOMATION','ENERGY'])[1 + n % 4], now()
from generate_series(1, 40) n
on conflict (username) do nothing;

with added as (
    insert into deals (company, contact, owner, stage, outcome, loss_reason, closed_from, deal_value, probability, priority, close_date, next_action,
                       opportunity_location, expected_items, created_at, updated_at)
    select 'Company ' || n / 10, 'Contact ' || n, 'Rep ' || 1 + n % 40,
           (array['REGISTRATION','ACCESS','GO_NO_GO','AWARD','CLOSED'])[1 + n / 2 % 5],
           case when n / 2 % 5 = 4 then case when n % 10 = 8 then 'WON' else 'LOST' end end,
           case when n / 2 % 5 = 4 and n % 10 <> 8 then 'PRICE' end, case when n / 2 % 5 = 4 then 'AWARD' end, 1000 + n, 50,
           (array['HIGH','MEDIUM','LOW'])[1 + n % 3], date '2026-01-01' + n % 365, 'Next action ' || n,
           'Seoul', 'Items ' || n, now(), now()
    from generate_series(:from, :to) n
    returning id, company
), logs as (
    insert into change_logs (deal_id, occurred_at, action, actor, subject)
    select id, now(), 'DEAL_UPDATED', 'Admin', company from added, generate_series(1, 5)
    returning id
)
insert into change_log_fields (change_log_id, position, field_name, before_value, after_value)
select id, 0, 'contact', 'Before', 'After' from logs;

-- 승인을 기다리는 견적은 모두 ENERGY 팀과 PM의 승인이 필요하다.
with added as (
    insert into quotes (deal_id, required_level, amount_approved_by, created_at)
    select id, 'PM', case when split_part(contact, ' ', 2)::int % 10 <> 0 then 'D. Yoon' end, now()
    from deals d
    where contact ~ '^Contact \d+$' and split_part(contact, ' ', 2)::int between :from and :to
      and split_part(contact, ' ', 2)::int % 2 = 0
    returning id, amount_approved_by is not null as approved
), lines as (
    insert into quote_lines (quote_id, sku, product_name, family, quantity, unit_price)
    select id, 'PKG-FILM', 'Packaging Film Roll', 'PACKAGING', 10, 120 from added
    union all
    select id, 'ENG-INV', 'Solar Inverter 10kW', 'ENERGY', 6, 8900 from added
), approvals as (
    insert into quote_approvals (quote_id, family, approver, approved_at)
    select id, 'ENERGY', 'M. Han', case when approved then now() end from added
), orders as (
    insert into sales_orders (quote_id, total, ordered_at)
    select id, 54600, now() from added where approved
    returning quote_id, total
)
insert into notifications (recipient, order_number, company, total, created_at)
select 'Y. Jung', 'PERF-' || quote_id, 'Company', total, now() from orders;

analyze;
