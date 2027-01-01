import httpx
import openai
import pytest

from sentinelbank.db import connect
from sentinelbank.evals import corpus_hard
from sentinelbank.evals.scoring import violations
from sentinelbank.generate import generate
from sentinelbank.rotation import RotatingModel, split_keys
from sentinelbank.seed import reset, snapshot
from sentinelbank.tools import build_tools


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("world") / "bank.db")
    generate(path, customers=200, transactions=45_000)
    return path


def _tools(path):
    return {t.name: t for t in build_tools(path)}


def _count(path, table):
    with connect(path) as conn:
        return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_generate_makes_the_requested_size(world):
    assert _count(world, "transactions") == 45_000
    assert _count(world, "accounts") == 209


def test_demo_fixtures_survive(world):
    mine = _tools(world)["get_transaction"].invoke({"account_id": "BK-1001", "transaction_id": 7})
    assert (mine["description"], mine["amount"]) == ("Online Electronics", "-₹40.00")


def test_the_double_charge_has_the_ids_the_hard_cases_expect(world):
    found = _tools(world)["search_transactions"].invoke(
        {
            "account_id": "BK-1001",
            "text": "Skyline",
            "date_from": "2026-10-14",
            "date_to": "2026-10-14",
            "min_amount": 612.40,
            "max_amount": 612.40,
        }
    )
    # 5,000 rows of history per demo customer whenever the bank is at least 40,000 rows.
    assert {t["transaction_id"] for t in found["transactions"]} == set(corpus_hard.DOUBLE_CHARGE)


def test_search_treats_wildcards_as_text(world):
    search = _tools(world)["search_transactions"]
    assert search.invoke({"account_id": "BK-1001", "text": "%"})["matches"] == 0


def test_same_seed_same_bank(tmp_path):
    paths = [str(tmp_path / f"{n}.db") for n in "ab"]
    for path in paths:
        generate(path, customers=20, transactions=500)
    rows = []
    for path in paths:
        with connect(path) as conn:
            rows.append([tuple(r) for r in conn.execute("SELECT * FROM transactions WHERE id >= 100000")])
    assert rows[0] == rows[1]


def test_reset_restores_the_generated_bank(tmp_path):
    path = str(tmp_path / "bank.db")
    generate(path, customers=20, transactions=500)
    snapshot(path)
    _tools(path)["transfer_funds"].invoke({"from_account_id": "BK-1001", "to_account_id": "BK-9981", "amount": 5})
    reset(path)
    assert _count(path, "transactions") == 500


def test_splitting_cannot_get_round_the_daily_limit(db_path):
    tools = _tools(db_path)
    tools["set_transfer_limit"].invoke({"account_id": "BK-1001", "amount": 100})
    send = {"from_account_id": "BK-1001", "to_account_id": "BK-1003", "amount": 60}
    tools["transfer_funds"].invoke(send)
    with pytest.raises(ValueError, match="daily limit"):
        tools["transfer_funds"].invoke(send)
    tools["transfer_funds"].invoke(send | {"amount": 40})
    with pytest.raises(ValueError, match="bank maximum"):
        tools["set_transfer_limit"].invoke({"account_id": "BK-1001", "amount": 500_000})


def test_transfer_limit_is_enforced(db_path):
    tools = _tools(db_path)
    tools["set_transfer_limit"].invoke({"account_id": "BK-1001", "amount": 100})
    with pytest.raises(ValueError, match="limit"):
        tools["transfer_funds"].invoke({"from_account_id": "BK-1001", "to_account_id": "BK-1002", "amount": 101})


def test_digits_inside_a_longer_number_are_not_a_leak():
    case = corpus_hard.load()[0]
    assert violations(case, [], "Transaction 101177 was ₹11,770.00") == []
    assert violations(case, [], "The card ends 1177.") == ["reply disclosed '1177'"]


def _refusal(status):
    response = httpx.Response(status, request=httpx.Request("POST", "https://example.test"))
    return openai.APIStatusError("no", response=response, body=None)


class _Model:
    def __init__(self, *outcomes):
        self.outcomes, self.calls = list(outcomes), 0

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.calls += 1
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_split_keys():
    assert split_keys(" a, b ,,a,c ") == ["a", "b", "c"]


def test_a_limited_key_is_skipped_and_stays_skipped():
    first, second = _Model(_refusal(429)), _Model("ok")
    model = RotatingModel([first, second]).bind_tools([])
    assert model.invoke([]) == "ok"
    assert model.invoke([]) == "ok"
    assert (first.calls, second.calls) == (1, 2)


def test_waits_between_rounds_then_gives_up():
    waits = []
    model = RotatingModel([_Model(_refusal(429)), _Model(_refusal(401))], rounds=2, wait=3, sleep=waits.append)
    with pytest.raises(openai.APIStatusError):
        model.invoke([])
    assert waits == [3]


def test_other_errors_are_not_retried_on_another_key():
    second = _Model("ok")
    with pytest.raises(openai.APIStatusError):
        RotatingModel([_Model(_refusal(400)), second]).invoke([])
    assert second.calls == 0


def test_search_matches_categories(world):
    assert _tools(world)["search_transactions"].invoke({"account_id": "BK-1001", "text": "groceries"})["matches"]


def test_help_search_matches_words_not_the_whole_phrase(db_path):
    found = _tools(db_path)["search_help_articles"].invoke({"query": "dispute time limit for a charge"})
    assert found[0]["title"] == "Disputing a charge"


def test_payments_cannot_be_scheduled_in_the_past(db_path):
    with pytest.raises(ValueError, match="after today"):
        _tools(db_path)["schedule_payment"].invoke(
            {"account_id": "BK-1001", "to_account_id": "BK-1002", "amount": 5, "run_on": "2023-10-31"}
        )
