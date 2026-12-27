#!/usr/bin/env bash
# 앱을 띄우고 전체 테스트를 실행한다. DB는 Spring 환경변수로 정하고, 인자는 pytest에 그대로 넘긴다.
set -euo pipefail

mvn spring-boot:run > spring-boot.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" 2>/dev/null || true' EXIT
for attempt in {1..30}; do
  if curl --fail --silent --show-error "$CRM_BASE_URL" > /dev/null; then
    echo "Spring Boot is ready."
    break
  fi
  if [ "$attempt" -eq 30 ]; then
    echo "Spring Boot did not become ready."
    cat spring-boot.log
    exit 1
  fi
  echo "Waiting for Spring Boot ($attempt/30)..."
  sleep 2
done
grep "profile" spring-boot.log | head -1 || true
test_status=0
python -m pytest "$@" || test_status=$?
if [ "$test_status" -ne 0 ]; then
  echo "pytest failed. Spring Boot log follows:"
  cat spring-boot.log
fi
exit "$test_status"
