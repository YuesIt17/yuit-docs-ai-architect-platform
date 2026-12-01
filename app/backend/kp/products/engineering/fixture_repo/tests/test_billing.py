from src.billing import total


def test_total():
    assert total(10) == 10
