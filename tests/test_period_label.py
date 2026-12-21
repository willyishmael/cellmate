"""The Period dropdown's labels show the year."""

import pytest

from ui.widget.period_dropdown import period_label


@pytest.mark.parametrize("months, label", [
    ((2026, 11, 2026, 12), "November to December 2026"),
    ((2026, 12, 2027, 1), "December 2026 to January 2027"),
    ((2025, 1, 2025, 2), "January to February 2025"),
])
def test_period_label(months, label):
    assert period_label(*months) == label
