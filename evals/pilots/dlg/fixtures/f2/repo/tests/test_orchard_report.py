from orchard.report import harvest_total_kg, summary_line


def test_total_in_kilograms():
    assert harvest_total_kg([(2, "kg"), (500, "g")]) == 2.5


def test_total_with_pounds():
    assert harvest_total_kg([(10, "lb")]) == 4.54


def test_summary_line():
    assert summary_line([(3, "kg")]) == "Harvest total: 3.00 kg"
