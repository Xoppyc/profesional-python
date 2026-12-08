"""Integration tests for banking CRUD, double-entry transfers, import/export, FX, analytics."""

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "bank-account-service"


def test_clients_accounts_operations_and_double_entry_transfer(client: TestClient) -> None:
    c1 = client.post("/clients", json={"full_name": "Artem Kyrychenko", "email": "artem@test.com"})
    c2 = client.post("/clients", json={"full_name": "Olena Kovalenko", "email": "olena@test.com"})
    assert c1.status_code == 201
    assert c2.status_code == 201

    # Duplicate email rejected
    dup = client.post("/clients", json={"full_name": "Duplicate", "email": "ARTEM@test.com"})
    assert dup.status_code == 409

    a1 = client.post(
        "/accounts",
        json={"account_number": "UA0001", "client_id": c1.json()["id"], "initial_balance": 1000.0},
    )
    a2 = client.post(
        "/accounts",
        json={"account_number": "UA0002", "client_id": c2.json()["id"], "initial_balance": 200.0},
    )
    assert a1.status_code == 201
    assert a2.status_code == 201
    id1, id2 = a1.json()["id"], a2.json()["id"]

    # Deposit & withdraw
    dep = client.post(f"/accounts/{id1}/deposit", json={"amount": 500.0})
    assert dep.status_code == 200
    assert dep.json()["balance"] == 1500.0

    wd = client.post(f"/accounts/{id1}/withdraw", json={"amount": 300.0})
    assert wd.status_code == 200
    assert wd.json()["balance"] == 1200.0

    # Overdraft prevented
    over = client.post(f"/accounts/{id1}/withdraw", json={"amount": 5000.0})
    assert over.status_code == 400

    # Atomic double-entry transfer
    tr = client.post(
        "/transfers",
        json={"source_account_id": id1, "target_account_id": id2, "amount": 400.0},
    )
    assert tr.status_code == 200
    assert tr.json() == {"status": "success", "source_balance": 800.0, "target_balance": 600.0}

    # Same-account transfer rejected
    bad_tr = client.post(
        "/transfers",
        json={"source_account_id": id1, "target_account_id": id1, "amount": 10.0},
    )
    assert bad_tr.status_code == 400

    # Ledger transactions check
    txs = client.get(f"/accounts/{id1}/transactions").json()
    ops = [t["operation"] for t in txs]
    assert "transfer_out" in ops
    assert "deposit" in ops
    assert "withdraw" in ops

    # Statistics & sorting
    stats = client.get("/accounts/statistics").json()
    assert stats["total_accounts"] == 2
    assert stats["total_balance"] == 1400.0
    assert stats["richest_account"]["account_number"] == "UA0001"

    sorted_accs = client.get("/accounts", params={"sort_by": "balance"}).json()
    assert [a["account_number"] for a in sorted_accs] == ["UA0001", "UA0002"]


def test_csv_import_export_and_external_fx(client: TestClient) -> None:
    csv_payload = (
        "full_name,email,account_number,balance\n"
        "Ivan Franko,ivan@lnu.ua,UA9001,2500.0\n"
        "Bad Balance,bad@lnu.ua,UA9002,-50.0\n"
        "Lesya Ukrainka,lesya@lnu.ua,UA9003,3100.5\n"
    )
    imp = client.post(
        "/accounts/import",
        files={"file": ("accounts.csv", csv_payload.encode("utf-8"), "text/csv")},
    )
    assert imp.status_code == 200
    rep = imp.json()
    assert rep["total_rows"] == 3
    assert rep["imported_count"] == 2
    assert rep["skipped_count"] == 1

    exp_csv = client.get("/accounts/export", params={"fmt": "csv"})
    assert exp_csv.status_code == 200
    assert "UA9001,2500.0" in exp_csv.text

    exp_json = client.get("/accounts/export", params={"fmt": "json"})
    assert exp_json.status_code == 200
    assert len(exp_json.json()) == 2

    fx = client.get("/rates/USD")
    assert fx.status_code == 200
    assert fx.json()["currency"] == "USD"
    assert fx.json()["rate_to_uah"] == 41.5

    par = client.get("/analytics/parallel", params={"workers": 2})
    assert par.status_code == 200
    assert par.json()["total_accounts"] == 2
    assert par.json()["max_balance_account"] == "UA9003"
