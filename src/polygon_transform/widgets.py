"""Reusable Qt controls. These know nothing about Maya."""

from polygon_transform.expressions import ExpressionError
from polygon_transform.qt import QtCore, QtWidgets

AXES = ('X', 'Y', 'Z')
AXIS_COLOURS = {'X': '#e57373', 'Y': '#81c784', 'Z': '#64b5f6'}


def set_state(widget, state):
    """Set the 'state' property that the stylesheet selects on."""
    if widget.property('state') != state:
        widget.setProperty('state', state)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


class SegmentedControl(QtWidgets.QWidget):
    """A row of joined buttons, exactly one of which is on."""

    changed = QtCore.Signal(str)

    def __init__(self, options, parent=None):
        """options: list of (value, label, tooltip)."""
        super(SegmentedControl, self).__init__(parent)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        self._group = QtWidgets.QButtonGroup(self)
        self._buttons = {}
        for value, label, tooltip in options:
            button = QtWidgets.QPushButton(label)
            button.setObjectName('segment')
            button.setCheckable(True)
            button.setToolTip(tooltip)
            button.clicked.connect(
                lambda _checked=False, v=value: self.changed.emit(v))
            self._group.addButton(button)
            self._buttons[value] = button
            layout.addWidget(button, 1)

    def value(self):
        for value, button in self._buttons.items():
            if button.isChecked():
                return value
        return None

    def set_value(self, value):
        """Select without emitting ``changed``."""
        self._buttons[value].setChecked(True)


class ExpressionField(QtWidgets.QWidget):
    """A text field with its calculated value shown underneath."""

    edited = QtCore.Signal()
    submitted = QtCore.Signal()

    def __init__(self, name, default, evaluator, parent=None):
        super(ExpressionField, self).__init__(parent)
        self.name = name
        self._default = default
        self._evaluator = evaluator
        self.error = None

        self.edit = QtWidgets.QLineEdit(default)
        self.edit.setPlaceholderText(default)
        self.edit.setAccessibleName(name)
        self.edit.setMinimumWidth(48)
        self.result = QtWidgets.QLabel()
        self.result.setObjectName('result')
        # Long results are clipped rather than widening the whole panel.
        self.result.setSizePolicy(QtWidgets.QSizePolicy.Ignored,
                                  QtWidgets.QSizePolicy.Fixed)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        layout.addWidget(self.edit)
        layout.addWidget(self.result)

        self.edit.textChanged.connect(self._on_text_changed)
        self.edit.returnPressed.connect(self.submitted)
        self.refresh()

    def value(self):
        """The calculated number; raises ExpressionError if invalid."""
        return self._evaluator.evaluate(self.edit.text(), float(self._default))

    def reset(self):
        self.edit.setText(self._default)

    def refresh(self):
        """Recalculate, e.g. after the angle unit changed."""
        try:
            value = self.value()
        except ExpressionError as error:
            self.error = str(error)
            self.result.setText('invalid')
            self.edit.setToolTip(self.error)
        else:
            self.error = None
            self.result.setText('= {0:.5g}'.format(value))
            self.edit.setToolTip('{0} = {1!r}'.format(self.name, value))
        state = 'error' if self.error else ''
        set_state(self.edit, state)
        set_state(self.result, state)

    def _on_text_changed(self):
        self.refresh()
        self.edited.emit()


class TransformRow(QtCore.QObject):
    """A label, three axis fields and a reset button in a shared grid."""

    def __init__(self, title, default, evaluator, grid, row, parent=None):
        super(TransformRow, self).__init__(parent)
        self.title = title
        heading = QtWidgets.QLabel(title)
        heading.setObjectName('rowTitle')
        self.hint = QtWidgets.QLabel()
        self.hint.setObjectName('hint')
        labels = QtWidgets.QVBoxLayout()
        labels.setSpacing(1)
        labels.addWidget(heading)
        labels.addWidget(self.hint)
        grid.addLayout(labels, row, 0)

        self.fields = []
        for column, axis in enumerate(AXES, 1):
            field = ExpressionField(
                '{0} {1}'.format(title, axis), default, evaluator)
            self.fields.append(field)
            grid.addWidget(field, row, column)

        reset = QtWidgets.QToolButton()
        reset.setText(u'\u21ba')
        reset.setAutoRaise(True)
        reset.setToolTip('Reset {0} to {1}'.format(title.lower(), default))
        reset.clicked.connect(lambda *_: self.reset())
        grid.addWidget(reset, row, 4, QtCore.Qt.AlignTop)

    def values(self):
        return tuple(field.value() for field in self.fields)

    def reset(self):
        for field in self.fields:
            field.reset()
