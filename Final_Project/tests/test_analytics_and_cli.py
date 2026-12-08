"""Unit tests for parallel analytics (Lab 9) and CLI parser (Lab 1)."""

from bank_account_service.analytics import compute_parallel_analytics, profile_analytics
from bank_account_service.main import build_parser


def test_parallel_analytics_empty_and_populated() -> None:
    empty = compute_parallel_analytics([], workers=4)
    assert empty.total_accounts == 0
    assert empty.max_balance_account is None

    sample = [("UA1", 500.0), ("UA2", 2500.0), ("UA3", 1000.0), ("UA4", 4000.0)]
    res = compute_parallel_analytics(sample, workers=2)
    assert res.total_accounts == 4
    assert res.total_balance == 8000.0
    assert res.average_balance == 2000.0
    assert res.max_balance_account == "UA4"


def test_profile_analytics_returns_cprofile_output() -> None:
    result, report_text = profile_analytics(sample_size=500, workers=2)
    assert result.total_accounts == 500
    assert "function calls" in report_text


def test_cli_parser_supports_all_subcommands() -> None:
    parser = build_parser()
    assert parser.parse_args(["serve", "--port", "9000"]).port == 9000
    assert parser.parse_args(["cli"]).command == "cli"
    assert parser.parse_args(["benchmark", "--size", "100"]).size == 100
