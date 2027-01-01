"""DB 구조 변경(Flyway)의 테스트. 예전 버전으로 만든 DB를 지금 버전으로 올려 본다.

PostgreSQL과 psql, 빌드한 앱이 필요하다. 접속 정보는 PGHOST, PGPORT, PGUSER, PGPASSWORD로 정한다.
테스트마다 crm_upgrade_로 시작하는 DB를 만들고 지운다.

실행: mvn package -DskipTests && python3 -m pytest db-upgrade
"""
import os
import re
import socket
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import pytest


HERE = Path(__file__).parent
JAR = next((HERE.parent / "target").glob("b2b-crm-*.jar"), None)
ENV = {"PGHOST": "localhost", "PGPORT": "5432", "PGUSER": "postgres", "PGCLIENTENCODING": "UTF8", **os.environ}

# 열 순서와 제약 조건 이름은 만든 방법에 따라 달라질 수 있어 비교하지 않는다.
SCHEMA = """
select 'column ' || table_name || '.' || column_name || ' ' || udt_name || ' ' ||
       coalesce(character_maximum_length::text, numeric_precision || ',' || numeric_scale, datetime_precision::text, '') ||
       ' null=' || is_nullable || ' identity=' || is_identity || ' default=' || coalesce(column_default, '')
from information_schema.columns where table_schema = 'public' and table_name <> 'flyway_schema_history'
union all
select 'constraint ' || conrelid::regclass || ' ' || pg_get_constraintdef(oid)
from pg_constraint where connamespace = 'public'::regnamespace and conrelid <> coalesce(to_regclass('flyway_schema_history'), 0)
union all
select 'index ' || regexp_replace(indexdef, 'INDEX \\S+ ', 'INDEX ')
from pg_indexes where schemaname = 'public' and tablename <> 'flyway_schema_history'
"""
TABLES = "select tablename from pg_tables where schemaname = 'public' and tablename <> 'flyway_schema_history'"
HISTORY = "select version || ' ' || type from flyway_schema_history where success order by installed_rank"


def sql(db: str, query: str) -> list[str]:
    command = ["psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-d", db]
    result = subprocess.run(command, input=query, env=ENV, text=True, encoding="utf-8", capture_output=True)
    assert result.returncode == 0, result.stderr
    return result.stdout.splitlines()


def schema(db: str) -> list[str]:
    # pg_dump로 옮긴 DB는 같은 CHECK 조건도 형 변환과 괄호의 위치가 다르다.
    casts = re.compile(r"::(character varying|text)|[()\[\]]")
    return sorted(casts.sub("", line) if " CHECK " in line else line for line in sql(db, SCHEMA))


def columns(db: str) -> dict[str, list[str]]:
    return {
        table: sql(db, f"select column_name from information_schema.columns where table_schema = 'public' and table_name = '{table}' order by 1")
        for table in sql(db, TABLES)
    }


def rows(db: str, tables: dict[str, list[str]]) -> dict[str, set[str]]:
    """표마다 저장된 행. 두 DB를 비교할 수 있게 고를 열을 정해서 읽는다."""
    return {
        table: set(sql(db, "select row_to_json(r) from (select {} from {}) r".format(", ".join(f'"{name}"' for name in names), table)))
        for table, names in tables.items()
    }


def start(db: str, *options: str) -> tuple[bool, str]:
    """앱을 켜서 준비가 끝나면 바로 끈다. 켜졌는지와 로그를 돌려준다."""
    assert JAR, "먼저 mvn package -DskipTests로 앱을 빌드하세요."
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {
        **os.environ, "SPRING_PROFILES_ACTIVE": "postgres", "SERVER_PORT": str(port),
        "DB_URL": f"jdbc:postgresql://{ENV['PGHOST']}:{ENV['PGPORT']}/{db}",
        "DB_USERNAME": ENV["PGUSER"], "DB_PASSWORD": ENV.get("PGPASSWORD", ""),
    }
    log = HERE.parent / "target" / f"{db}.log"
    with log.open("w") as output:
        app = subprocess.Popen(["java", "-jar", JAR, *options], env=env, stdout=output, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            stopped, text = app.poll() is not None, log.read_text("utf-8", "replace")
            if stopped or "Started B2bCrmApplication" in text:
                return not stopped, text
            time.sleep(0.25)
        raise AssertionError(f"앱이 90초 안에 뜨지 않았습니다. 로그: {log}")
    finally:
        app.terminate()
        app.wait(20)


@pytest.fixture
def database() -> Callable[..., str]:
    created = []

    def create(name: str, dump: str | None = None) -> str:
        db = f"crm_upgrade_{name}"
        sql("postgres", f"drop database if exists {db}")
        sql("postgres", f"create database {db}")
        created.append(db)
        if dump:
            sql(db, (HERE / "data" / dump).read_text("utf-8"))
        return db

    yield create
    for db in created:
        sql("postgres", f"drop database {db} with (force)")


def test_migrations_match_the_code(database: Callable[..., str]) -> None:
    """SQL로 만든 DB가 코드가 기대하는 구조와 같다"""
    migrated, expected = database("migrated"), database("expected")

    started, log = start(migrated)
    assert started, log[-3000:]
    started, log = start(expected, "--spring.flyway.enabled=false", "--spring.jpa.hibernate.ddl-auto=update")
    assert started, log[-3000:]

    assert schema(migrated) == schema(expected)


def test_existing_database_keeps_its_data(database: Callable[..., str]) -> None:
    """Flyway 도입 전 DB를 올려도 데이터가 그대로이고, 구조는 새 DB와 같아진다"""
    existing, new = database("existing", "before-flyway.sql"), database("new")
    before = columns(existing)
    data = rows(existing, before)
    assert all(data.values()), "모든 표에 예시 데이터가 있어야 한다."

    started, log = start(existing)
    assert started, log[-3000:]
    started, log = start(new)
    assert started, log[-3000:]

    after = columns(existing)
    kept = {table: [name for name in names if name in after.get(table, [])] for table, names in before.items()}
    assert kept == before, "표나 열을 지우는 변경이면 이 테스트에 지운 이유와 함께 예외를 적는다."
    now = rows(existing, kept)
    assert {table: data[table] - now[table] for table in data} == {table: set() for table in data}
    assert schema(existing) == schema(new)
    assert sql(existing, HISTORY)[0] == "1 BASELINE"
    assert sql(existing, HISTORY)[1:] == sql(new, HISTORY)[1:]


def test_old_closed_deals_get_a_result_only_from_orders(database: Callable[..., str]) -> None:
    """예전에 종료한 거래는 주문이 있으면 수주, 없으면 결과를 비워 두고, 종료하지 않은 거래는 그대로다"""
    db = database("outcome", "before-flyway.sql")
    ordered = "select q.deal_id from quotes q join sales_orders o on o.quote_id = q.id"
    [won] = sql(db, f"select min(id) from deals where id in ({ordered})")
    [quoted, plain, still] = sql(db, f"""
        insert into deals (company, contact, owner, stage, deal_value, probability, priority, close_date, next_action, created_at, updated_at)
        select name, 'QA', 'J. Kim', stage, 1, 100, 'LOW', '2026-12-31', 'QA', now(), now()
        from (values (1, 'Quoted', 'CLOSED'), (2, 'Plain', 'CLOSED'), (3, 'Open', 'AWARD')) v(n, name, stage) order by n
        returning id""")
    sql(db, f"""
        update deals set stage = 'CLOSED' where id = {won};
        insert into quotes (deal_id, created_at) values ({quoted}, now()), ({still}, now());
        insert into sales_orders (quote_id, total, ordered_at) select id, 1, now() from quotes where deal_id = {still}""")

    started, log = start(db)
    assert started, log[-3000:]

    results = sql(db, f"""
        select id, outcome, loss_reason, closed_from from deals
        where id in ({won}, {quoted}, {plain}, {still}) order by id""")
    assert results == [f"{won}|WON||AWARD", f"{quoted}|||AWARD", f"{plain}|||AWARD", f"{still}|||"]


def test_outdated_database_is_left_untouched(database: Callable[..., str]) -> None:
    """구조가 오래된 DB는 바꾸지 않고 시작을 멈춘다"""
    db = database("outdated", "first-postgres.sql")
    structure, tables = schema(db), columns(db)
    data = rows(db, tables)

    started, log = start(db)

    assert not started
    assert "beforeBaseline.sql" in log
    assert sql(db, "select to_regclass('flyway_schema_history') is null") == ["t"]
    assert schema(db) == structure
    assert rows(db, tables) == data
