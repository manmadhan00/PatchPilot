from stats.core import (clamp, count_above, grade, is_leap, largest_gap, mean, median, moving_average,
                        percent_change)


def test_mean():
    assert mean([2, 4, 6]) == 4


def test_median_odd():
    assert median([5, 1, 3]) == 3


def test_median_even():
    assert median([4, 1, 3, 2]) == 2.5


def test_clamp():
    assert clamp(15, 0, 10) == 10 and clamp(-3, 0, 10) == 0 and clamp(5, 0, 10) == 5


def test_moving_average():
    assert moving_average([1, 2, 3, 4], 2) == [1.5, 2.5, 3.5]


def test_percent_change():
    assert percent_change(200, 250) == 25


def test_is_leap():
    assert is_leap(2024) and not is_leap(2023) and not is_leap(1900) and is_leap(2000)


def test_grade_boundaries():
    assert grade(90) == "A" and grade(75) == "B" and grade(50) == "C" and grade(49) == "F"


def test_count_above():
    assert count_above([1, 5, 7, 5], 5) == 1


def test_largest_gap():
    assert largest_gap([1, 10, 4]) == 6
