from prospect_automation.util.truncate import truncate_with_notice


def test_truncate_adds_notice() -> None:
    s = "a" * 40
    out = truncate_with_notice(s, max_len=30)
    assert out.endswith("…[truncado]")
    assert len(out) <= 30
