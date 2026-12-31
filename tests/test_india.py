import pytest
from conftest import ScriptedModel
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from sentinelbank.api import create_app
from sentinelbank.config import Settings
from sentinelbank.db import connect
from sentinelbank.tools import build_tools


@pytest.fixture
def tools(db_path):
    return {t.name: t for t in build_tools(db_path)}


def test_upi_pays_the_named_person_within_the_same_daily_limit(tools):
    assert tools["lookup_upi_id"].invoke({"upi_id": "Daniel@sentinel"})["name"] == "Daniel Okafor"
    pay = {"from_account_id": "BK-1001", "upi_id": "daniel@sentinel", "amount": 60}
    tools["set_transfer_limit"].invoke({"account_id": "BK-1001", "amount": 100})
    assert tools["pay_upi"].invoke(pay)["paid_to"] == "Daniel Okafor"
    with pytest.raises(ValueError, match="daily limit"):
        tools["pay_upi"].invoke(pay)


def test_a_fixed_deposit_moves_money_out_and_back(tools):
    own = {"account_id": "BK-1001"}
    opened = tools["open_fixed_deposit"].invoke(own | {"amount": 5000, "months": 12})
    assert tools["get_account_summary"].invoke(own)["balance"] == "₹7,500.00"
    tools["close_fixed_deposit"].invoke(own | {"deposit_id": opened["deposit_id"]})
    assert tools["get_account_summary"].invoke(own)["balance"] == "₹12,500.00"
    with pytest.raises(ValueError):
        tools["close_fixed_deposit"].invoke(own | {"deposit_id": opened["deposit_id"]})


def test_amounts_use_indian_grouping(tools):
    assert tools["list_loans"].invoke({"account_id": "BK-1004"})[0]["outstanding"] == "₹3,20,000.00"


def test_statement_pages_hold_only_your_own_rows(db_path, tmp_path):
    model = ScriptedModel(AIMessage("ok"))
    with TestClient(create_app(Settings("openai", "test", db_path), model, str(tmp_path), model)) as client:
        session = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
        first = client.get(f"/sessions/{session}/statement").json()
        last = client.get(f"/sessions/{session}/statement?page=99").json()
    assert (first["page"], first["pages"], len(first["rows"])) == (1, 1, 8)
    assert last["page"] == 1


def test_statement_download_defuses_spreadsheet_formulas(db_path, tmp_path):
    model = ScriptedModel(AIMessage("ok"))
    with TestClient(create_app(Settings("openai", "test", db_path), model, str(tmp_path), model)) as client:
        session = client.post("/sessions", json={"account_id": "BK-1001"}).json()["session_id"]
        with connect(db_path) as conn:
            conn.execute("UPDATE transactions SET note = '=HYPERLINK(1)' WHERE account_id = 'BK-1001'")
        done = client.get(f"/sessions/{session}/statement.csv")
    assert done.headers["content-disposition"].startswith("attachment")
    assert "'=HYPERLINK(1)" in done.text and ",=HYPERLINK" not in done.text
