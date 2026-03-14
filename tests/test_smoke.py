"""Smoke test to verify pytest and project imports work."""


def test_import_niknovel() -> None:
    import niknovel

    assert niknovel.__doc__ is not None
