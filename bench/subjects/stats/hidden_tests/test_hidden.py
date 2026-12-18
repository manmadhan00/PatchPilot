"""Held-out tests the agent never sees: used to check that a fix is genuinely correct, not overfitted."""
from stats.core import (clamp, count_above, grade, is_leap, largest_gap, mean, median, moving_average,
                        percent_change)


def test_hidden_mean():
    assert mean([1, 2]) == 1.5 and mean([10]) == 10


def test_hidden_median():
    assert median([7]) == 7 and median([1, 2]) == 1.5 and median([9, 1, 5, 3, 7]) == 5


def test_hidden_clamp():
    assert clamp(0, 0, 10) == 0 and clamp(10, 0, 10) == 10


def test_hidden_moving_average():
    assert moving_average([2, 4, 6], 3) == [4] and moving_average([1, 2], 3) == []


def test_hidden_percent_change():
    assert percent_change(50, 25) == -50


def test_hidden_leap():
    assert is_leap(1600) and not is_leap(2100) and is_leap(1996)


def test_hidden_grade():
    assert grade(100) == "A" and grade(89) == "B" and grade(74) == "C" and grade(0) == "F"


def test_hidden_count_above():
    assert count_above([], 3) == 0 and count_above([4, 4], 3) == 2 and count_above([3], 3) == 0


def test_hidden_gap():
    assert largest_gap([5]) == 0 and largest_gap([1, 2, 3, 10]) == 7
