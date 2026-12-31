"""Evaluates the maths typed into the fields. Has no Maya or Qt dependency."""

import ast
import math
import operator

RADIANS = 'radians'
DEGREES = 'degrees'


class ExpressionError(ValueError):
    """The expression is not valid. The message is written for the artist."""


class ExpressionEvaluator(object):
    """Turns text such as ``sin(30) * 2 + 1`` into a float.

    The text is parsed and only arithmetic is walked, so nothing typed into a
    field can run as Python code. All numbers are floats, so ``1/2`` is 0.5 on
    Python 2 as well.
    """

    CONSTANTS = {'pi': math.pi, 'e': math.e}

    _BINARY = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: math.pow,
    }
    _UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    def __init__(self, angle_unit=RADIANS):
        self.angle_unit = angle_unit

    @property
    def functions(self):
        return {
            'sin': lambda a: math.sin(self._to_radians(a)),
            'cos': lambda a: math.cos(self._to_radians(a)),
            'tan': lambda a: math.tan(self._to_radians(a)),
            'asin': lambda v: self._from_radians(math.asin(v)),
            'acos': lambda v: self._from_radians(math.acos(v)),
            'atan': lambda v: self._from_radians(math.atan(v)),
            'sqrt': math.sqrt,
            'pow': math.pow,
            'abs': abs,
            'min': min,
            'max': max,
            'round': round,
            'floor': math.floor,
            'ceil': math.ceil,
        }

    def evaluate(self, text, default=0.0):
        """Return the value of ``text``; blank text gives ``default``."""
        text = text.strip()
        if not text:
            return float(default)
        try:
            tree = ast.parse(text.replace('^', '**'), mode='eval')
            value = float(self._visit(tree.body))
        except ExpressionError:
            raise
        except ZeroDivisionError:
            raise ExpressionError('Cannot divide by zero')
        except OverflowError:
            raise ExpressionError('The result is too large')
        except (SyntaxError, RuntimeError, MemoryError):
            raise ExpressionError('Incomplete or invalid expression')
        except (TypeError, ValueError):
            raise ExpressionError('A function was given a value it cannot use')
        if math.isnan(value) or math.isinf(value):
            raise ExpressionError('The result is not a finite number')
        return value

    def _to_radians(self, angle):
        return math.radians(angle) if self.angle_unit == DEGREES else angle

    def _from_radians(self, angle):
        return math.degrees(angle) if self.angle_unit == DEGREES else angle

    def _visit(self, node):
        kind = type(node).__name__
        # Python 2 and 3.7 parse numbers to Num, later versions to Constant.
        if kind in ('Num', 'Constant'):
            value = node.n if kind == 'Num' else node.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ExpressionError('Only numbers can be used')
            return float(value)
        if kind == 'BinOp' and type(node.op) in self._BINARY:
            return self._BINARY[type(node.op)](
                self._visit(node.left), self._visit(node.right))
        if kind == 'UnaryOp' and type(node.op) in self._UNARY:
            return self._UNARY[type(node.op)](self._visit(node.operand))
        if kind == 'Name':
            if node.id in self.CONSTANTS:
                return self.CONSTANTS[node.id]
            if node.id in self.functions:
                raise ExpressionError(
                    '{0} needs brackets, e.g. {0}(30)'.format(node.id))
            raise ExpressionError("Unknown name '{0}'".format(node.id))
        if kind == 'Call':
            return self._call(node)
        raise ExpressionError('Only numbers, + - * / % ^ and functions work')

    def _call(self, node):
        name = getattr(node.func, 'id', None)
        if name not in self.functions:
            raise ExpressionError(
                "Unknown function '{0}'".format(name or 'expression'))
        if node.keywords:
            raise ExpressionError('Only numbers can be used')
        return self.functions[name](*[self._visit(arg) for arg in node.args])
