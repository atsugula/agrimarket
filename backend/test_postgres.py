"""Run existing business-flow checks on an isolated PostgreSQL schema."""
import os
import uuid
import pytest
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from fastapi.testclient import TestClient
import main
import test_api as checks

@pytest.fixture
def pg_client(monkeypatch):
    dsn = os.getenv('TEST_DATABASE_URL')
    if not dsn:
        pytest.skip('Requires a disposable PostgreSQL test database')
    schema = 'agri_test_' + uuid.uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
        try:
            monkeypatch.setattr(main, 'DATABASE_URL', make_conninfo(dsn, options=f'-csearch_path={schema},public'))
            with TestClient(main.app) as client:
                yield client
        finally:
            admin.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))

def test_pg_cycle(pg_client, tmp_path, monkeypatch):
    checks.test_cycle(tmp_path, monkeypatch)

def test_pg_search(pg_client):
    checks.test_search_and_validation(pg_client)

def test_pg_history(pg_client):
    checks.test_request_history_and_ownership(pg_client)

def test_pg_register_duplicate(pg_client):
    data = {'name':'Demo','email':'demo@example.invalid','password':'Test-only-2026','role':'consumer'}
    assert pg_client.post('/api/register', json=data).status_code == 201
    assert pg_client.post('/api/register', json=data).status_code == 409
