-- Flyway 도입 전에 만든 DB를 처음 열 때만 실행된다. V1과 같은 구조인지 확인하고, 다르면 아무것도 기록하지 않고 멈춘다.
-- 여기서 멈추면 Flyway 도입 직전 버전(커밋 c957c29)을 한 번 실행한 뒤 다시 시작한다. README의 "DB 구조 변경" 참고.
select company_changed_at from deals where 1 = 0;
select job_level, team, password_version, password_change_required from app_users where 1 = 0;
select required_level, amount_approved_by from quotes where 1 = 0;
select approver, approval_key, approved_at from quote_approvals where 1 = 0;
select deal_id, content from attachments where 1 = 0;
select company_key, business_number from customer_details where 1 = 0;
select action, deal_id, subject from change_logs where 1 = 0;
select field_name, before_value, after_value from change_log_fields where 1 = 0;
