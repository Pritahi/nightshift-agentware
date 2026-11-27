from decimal import Decimal


def total(items, tax=Decimal("0.08")):
    subtotal = sum(Decimal(str(p)) * q for p, q in items)
    return subtotal * (1 + tax)


def test_total_includes_tax():
    assert total([(10.00, 2)]) == Decimal("21.6000")
