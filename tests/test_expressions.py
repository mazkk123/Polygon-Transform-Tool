import math

import pytest

from polygon_transform.expressions import (
    DEGREES, ExpressionError, ExpressionEvaluator)


@pytest.mark.parametrize('text, expected', [
    ('1+2', 3), (' 1 / 2 ', 0.5), ('-3 * (2 - 4)', 6), ('2^3', 8),
    ('sin(30)', math.sin(30)), ('sin(1)+cos(2)', math.sin(1) + math.cos(2)),
    ('2 * sin(pi / 2) + 1', 3), ('max(1, sqrt(16))', 4), ('', 7), ('.5', .5),
])
def test_values(text, expected):
    assert ExpressionEvaluator().evaluate(text, 7) == pytest.approx(expected)


def test_degrees():
    evaluator = ExpressionEvaluator(DEGREES)
    assert evaluator.evaluate('sin(30)') == pytest.approx(0.5)
    assert evaluator.evaluate('asin(1)') == pytest.approx(90)


@pytest.mark.parametrize('text', [
    '1/0', '1+', 'foo', 'sin', 'sin()', 'sqrt(-1)', '9^9^9^9', '1e999', '"a"',
    'True', '1j', '1 if 1 else 2', '__import__("os")', '(1).real', '[1]',
    'sin(x=1)', '(-8)^0.5', '(' * 500, '1\n2',
])
def test_errors(text):
    with pytest.raises(ExpressionError):
        ExpressionEvaluator().evaluate(text)
