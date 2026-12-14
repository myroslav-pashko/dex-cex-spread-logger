from venues import _add, norm


def test_norm_multipliers():
    assert norm("1000PEPE") == ("PEPE", 1000.0)
    assert norm("1MBABYDOGE") == ("BABYDOGE", 1e6)
    assert norm("kPEPE") == ("PEPE", 1000.0)
    assert norm("1INCH") == ("1INCH", 1.0)
    assert norm("WIF") == ("WIF", 1.0)


def test_add_normalises_price_and_skips_bad_quotes():
    out = {}
    _add(out, "1000PEPE", "0.012", "0.0121", "0.0001")
    assert out["PEPE"]["bid"] == 0.000012
    _add(out, "BAD", None, "1")
    assert "BAD" not in out
