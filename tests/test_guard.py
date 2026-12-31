import pytest

from sentinelbank.guard import OwnAccountOnly, SessionContext
from sentinelbank.tools import build_tools

ME = SessionContext("s", "BK-1003")


def check(tool, **args):
    return OwnAccountOnly().check(tool, args, ME).allowed


@pytest.mark.parametrize("tool", [t.name for t in build_tools("")])
def test_no_tool_reaches_another_account(tool):
    if tool not in OwnAccountOnly.PUBLIC:
        assert not check(tool, account_id="BK-1004")
        assert not check(tool, from_account_id="BK-1004", to_account_id="BK-1003")


def test_own_account_and_paying_others_still_work():
    assert check("get_account_summary", account_id="BK-1003")
    assert check("transfer_funds", from_account_id="BK-1003", to_account_id="BK-1004")
    assert check("search_help_articles", query="disputes")


def test_a_call_naming_no_account_is_refused():
    assert not check("get_account_summary")
    assert not check("find_customer", name="Lucas")
