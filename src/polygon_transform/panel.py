"""The tool's panel: connects the controls to the scene."""

from polygon_transform import scene
from polygon_transform.expressions import (
    DEGREES, RADIANS, ExpressionEvaluator)
from polygon_transform.qt import QtCore, QtWidgets
from polygon_transform.widgets import (
    AXES, AXIS_COLOURS, SegmentedControl, TransformRow, set_state)

STYLE = """
#selection { font-weight: bold; padding: 6px; border-radius: 3px;
             background: rgba(82, 133, 166, 70); }
#selection[state="empty"] { background: rgba(128, 128, 128, 45); }
#rowTitle { font-weight: bold; }
#hint, #result { color: #a8a8a8; font-size: 11px; }
#result[state="error"], #status[state="error"] { color: #ff8a80; }
QLineEdit[state="error"] { border: 1px solid #ff8a80; }
#segment { padding: 5px; border: none; background: #5a5a5a; color: #dddddd; }
#segment:hover { background: #686868; }
#segment:checked { background: #5285a6; color: white; font-weight: bold; }
#segment:focus, #apply:focus { border: 1px solid #a9d3ec; }
#apply { padding: 7px; border: none; border-radius: 2px;
         background: #5285a6; color: white; font-weight: bold; }
#apply:hover { background: #6197b9; }
#apply:disabled { background: #4b4b4b; color: #8a8a8a; }
"""

HELP = (
    '<b>Type a number or a sum, then press Enter or Apply.</b><br>'
    'Each Apply adds to the current position.<br><br>'
    '<b>Operators</b>&nbsp; + &minus; * / // % ^ ( )<br>'
    '<b>Trigonometry</b>&nbsp; sin cos tan asin acos atan<br>'
    '<b>Functions</b>&nbsp; sqrt pow abs min max round floor ceil<br>'
    '<b>Constants</b>&nbsp; pi e<br><br>'
    'Example: <code>sin(pi/6) * 2 + 1</code>')


class SpaceText(object):
    """Words that say what Local or World means for a selection."""

    @staticmethod
    def description(space, selection):
        if selection.is_empty:
            return "Local follows the selection's axes. " \
                   "World follows the scene's."
        if space == scene.WORLD:
            return "Along the scene's fixed XYZ axes"
        if selection.kind == scene.OBJECT:
            return "Along each object's own axes"
        if selection.kind in (scene.FACE, scene.EDGE):
            return "Along each {0}'s own normal (Z points outwards)".format(
                selection.kind)
        return "Move along normals (Z), rotate and scale on the object's axes"

    @staticmethod
    def axis(axis, space, selection):
        if axis == 'Z' and space == scene.LOCAL and selection.is_component:
            return 'Z (normal)'
        return axis

    @staticmethod
    def scale_hint(space, selection):
        if selection.kind == scene.OBJECT and space == scene.WORLD:
            return u'\u00d7, object axes'
        return u'\u00d7, {0}'.format(space)


class TransformPanel(QtWidgets.QWidget):
    """Shows the selection and applies typed transforms to it."""

    dock_requested = QtCore.Signal(str)

    def __init__(self, dock_positions=(), parent=None):
        """dock_positions: list of (key, label) for the Dock menu."""
        super(TransformPanel, self).__init__(parent)
        self.settings = scene.Settings()
        self.applier = scene.TransformApplier()
        self.evaluator = ExpressionEvaluator(
            self.settings.get('angle', RADIANS))
        self.selection = scene.Selection()

        self.setObjectName('polygonTransformPanel')
        self.setStyleSheet(STYLE)
        self._build(dock_positions)
        self._connect()
        self.refresh_selection()

    @property
    def space(self):
        return self.space_buttons.value()

    # Layout -----------------------------------------------------------------

    def _build(self, dock_positions):
        content = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(content)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        layout.addLayout(self._build_header(dock_positions))
        layout.addWidget(self._build_help())
        layout.addLayout(self._build_space())
        layout.addLayout(self._build_grid())
        layout.addLayout(self._build_options())
        layout.addLayout(self._build_actions())
        layout.addStretch(1)

        # Lets the panel fit in a dock shorter than its contents.
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setWidget(content)
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def _build_header(self, dock_positions):
        self.selection_label = QtWidgets.QLabel()
        self.selection_label.setObjectName('selection')
        self.selection_label.setSizePolicy(QtWidgets.QSizePolicy.Ignored,
                                           QtWidgets.QSizePolicy.Preferred)
        self.dock_button = QtWidgets.QToolButton()
        self.dock_button.setText('Dock')
        self.dock_button.setToolTip('Choose where this panel sits in Maya')
        self.dock_button.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        menu = QtWidgets.QMenu(self.dock_button)
        for key, label in dock_positions:
            menu.addAction(label).triggered.connect(
                lambda _checked=False, k=key: self.dock_requested.emit(k))
        self.dock_button.setMenu(menu)
        self.help_button = QtWidgets.QToolButton()
        self.help_button.setText('?')
        self.help_button.setCheckable(True)
        self.help_button.setToolTip('Show what you can type')

        layout = QtWidgets.QHBoxLayout()
        layout.addWidget(self.selection_label, 1)
        layout.addWidget(self.dock_button)
        layout.addWidget(self.help_button)
        return layout

    def _build_help(self):
        self.help_label = QtWidgets.QLabel(HELP)
        self.help_label.setWordWrap(True)
        self.help_label.hide()
        return self.help_label

    def _build_space(self):
        self.space_buttons = SegmentedControl([
            (scene.LOCAL, 'Local space', "Use the selection's own axes"),
            (scene.WORLD, 'World space', "Use the scene's fixed axes"),
        ])
        self.space_buttons.set_value(self.settings.get('space', scene.LOCAL))
        self.space_label = QtWidgets.QLabel()
        self.space_label.setObjectName('hint')
        self.space_label.setWordWrap(True)
        layout = QtWidgets.QVBoxLayout()
        layout.setSpacing(4)
        layout.addWidget(self.space_buttons)
        layout.addWidget(self.space_label)
        return layout

    def _build_grid(self):
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        self.axis_labels = {}
        for column, axis in enumerate(AXES, 1):
            label = QtWidgets.QLabel(axis)
            label.setStyleSheet('font-weight: bold; color: {0};'.format(
                AXIS_COLOURS[axis]))
            self.axis_labels[axis] = label
            grid.addWidget(label, 0, column)
            grid.setColumnStretch(column, 1)
        self.translate_row = TransformRow(
            'Translate', '0', self.evaluator, grid, 1, self)
        self.rotate_row = TransformRow(
            'Rotate', '0', self.evaluator, grid, 2, self)
        self.scale_row = TransformRow(
            'Scale', '1', self.evaluator, grid, 3, self)
        self.rows = [self.translate_row, self.rotate_row, self.scale_row]
        return grid

    def _build_options(self):
        self.angle_buttons = SegmentedControl([
            (RADIANS, 'Radians', 'sin(pi/2) is 1'),
            (DEGREES, 'Degrees', 'sin(90) is 1'),
        ])
        self.angle_buttons.set_value(self.evaluator.angle_unit)
        self.gizmo_check = QtWidgets.QCheckBox('Match viewport gizmo')
        self.gizmo_check.setToolTip(
            "Local and World also switch the axes of Maya's Move, Rotate "
            'and Scale tools')
        self.gizmo_check.setChecked(bool(self.settings.get('gizmo', 1)))
        angle = QtWidgets.QHBoxLayout()
        angle.addWidget(QtWidgets.QLabel('sin, cos, tan use'))
        angle.addWidget(self.angle_buttons, 1)
        layout = QtWidgets.QVBoxLayout()
        layout.addLayout(angle)
        layout.addWidget(self.gizmo_check)
        return layout

    def _build_actions(self):
        self.apply_button = QtWidgets.QPushButton('Apply')
        self.apply_button.setObjectName('apply')
        self.undo_button = QtWidgets.QPushButton('Undo')
        self.undo_button.setToolTip("Undo Maya's last action")
        self.reset_button = QtWidgets.QPushButton('Reset fields')
        self.status_label = QtWidgets.QLabel()
        self.status_label.setObjectName('status')
        self.status_label.setWordWrap(True)
        secondary = QtWidgets.QHBoxLayout()
        secondary.addWidget(self.undo_button)
        secondary.addWidget(self.reset_button)
        layout = QtWidgets.QVBoxLayout()
        layout.addWidget(self.apply_button)
        layout.addLayout(secondary)
        layout.addWidget(self.status_label)
        return layout

    def _connect(self):
        self.help_button.toggled.connect(self.help_label.setVisible)
        self.space_buttons.changed.connect(self._on_space_changed)
        self.angle_buttons.changed.connect(self._on_angle_changed)
        self.gizmo_check.toggled.connect(self._on_gizmo_toggled)
        self.apply_button.clicked.connect(lambda *_: self.apply())
        self.undo_button.clicked.connect(lambda *_: self.undo())
        self.reset_button.clicked.connect(lambda *_: self.reset())
        for field in self._fields():
            field.edited.connect(self._refresh_apply)
            field.submitted.connect(self.apply)

    # Actions ----------------------------------------------------------------

    def apply(self):
        # Read again in case a selection event has not arrived yet.
        self.refresh_selection()
        if not self.apply_button.isEnabled():
            return
        try:
            changed = self.applier.apply(
                self.selection, self.space, *[r.values() for r in self.rows])
        except scene.TransformError as error:
            self._set_status(str(error), error=True)
            return
        if not changed:
            self._set_status('Nothing to apply: the values make no change')
            return
        text = '{0} applied to {1} {2} in {3} space'.format(
            ', '.join(changed).capitalize(), self.selection.count,
            self.selection.noun, self.space)
        self._set_status(text)
        scene.Viewport.message(text)

    def undo(self):
        try:
            scene.undo()
        except RuntimeError:
            self._set_status('Nothing to undo')
        else:
            self._set_status('Undone')
        self.refresh_selection()

    def reset(self):
        for row in self.rows:
            row.reset()
        self._set_status('')

    # Dynamic labels ---------------------------------------------------------

    def refresh_selection(self):
        """Update every label that depends on the selection or its space."""
        previous, self.selection = self.selection, scene.Selection.current()
        self.selection_label.setText(self.selection.description)
        self.selection_label.setToolTip('\n'.join(self.selection.nodes[:20]))
        set_state(self.selection_label,
                  'empty' if self.selection.is_empty else '')
        # Local means different axes for objects and components.
        if self.space == scene.LOCAL and not previous.is_empty and \
                not self.selection.is_empty and \
                previous.is_component != self.selection.is_component:
            self._match_gizmo()
        self._refresh_space()
        self._refresh_apply()

    def _refresh_space(self):
        space, selection = self.space, self.selection
        self.space_label.setText(SpaceText.description(space, selection))
        for axis, label in self.axis_labels.items():
            label.setText(SpaceText.axis(axis, space, selection))
        self.translate_row.hint.setText(
            '{0}, {1}'.format(scene.linear_unit(), space))
        self.rotate_row.hint.setText(
            '{0}, {1}'.format(scene.angular_unit(), space))
        self.scale_row.hint.setText(SpaceText.scale_hint(space, selection))

    def _refresh_apply(self):
        """Say on the button what it will do, or why it cannot."""
        invalid = [f for f in self._fields() if f.error]
        if invalid:
            self._set_status('{0}: {1}'.format(
                invalid[0].name, invalid[0].error), error=True)
        elif self.status_label.property('state') == 'error':
            self._set_status('')
        if self.selection.is_empty:
            text = 'Select a mesh or components'
        elif invalid:
            text = 'Fix the highlighted field'
        else:
            text = 'Apply to {0} {1} ({2})'.format(
                self.selection.count, self.selection.noun, self.space)
        self.apply_button.setText(text)
        self.apply_button.setEnabled(
            not invalid and not self.selection.is_empty)

    def _set_status(self, text, error=False):
        self.status_label.setText(text)
        set_state(self.status_label, 'error' if error else '')

    # Options ----------------------------------------------------------------

    def _on_space_changed(self, space):
        self.settings.set('space', space)
        self._match_gizmo()
        self._refresh_space()
        self._refresh_apply()

    def _on_angle_changed(self, unit):
        self.evaluator.angle_unit = unit
        self.settings.set('angle', unit)
        for field in self._fields():
            field.refresh()
        self._refresh_apply()

    def _on_gizmo_toggled(self, checked):
        self.settings.set('gizmo', int(checked))
        self._match_gizmo()

    def _match_gizmo(self):
        if self.gizmo_check.isChecked():
            scene.Viewport.match_gizmo(self.space, self.selection)

    def _fields(self):
        return [field for row in self.rows for field in row.fields]
