import pytest

from polygon_transform import docking, scene
from polygon_transform.panel import TransformPanel
from polygon_transform.qt import QtWidgets, shiboken


@pytest.fixture
def panel(app, maya):
    maya.selected = ['pCube1.f[0:2]']
    return TransformPanel([('left', 'Left')])


def test_labels_follow_space(panel):
    assert 'normal' in panel.space_label.text()
    assert panel.axis_labels['Z'].text() == 'Z (normal)'
    assert panel.apply_button.text() == 'Apply to 3 faces (local)'
    panel.space_buttons._buttons[scene.WORLD].click()
    assert 'scene' in panel.space_label.text()
    assert panel.axis_labels['Z'].text() == 'Z'
    assert panel.translate_row.hint.text() == 'cm, world'
    assert panel.apply_button.text() == 'Apply to 3 faces (world)'


def test_labels_follow_selection(panel, maya):
    maya.selected = []
    panel.refresh_selection()
    assert not panel.apply_button.isEnabled()
    maya.selected = ['pCube1']
    panel.refresh_selection()
    assert panel.apply_button.text() == 'Apply to 1 object (local)'


def test_typed_values_survive_selection_change(panel, maya):
    panel.translate_row.fields[0].edit.setText('1+2')
    maya.selected = ['pSphere1']
    panel.refresh_selection()
    assert panel.translate_row.values() == (3, 0, 0)


def test_enter_applies(panel, maya):
    panel.space_buttons._buttons[scene.WORLD].click()
    field = panel.translate_row.fields[1]
    field.edit.setText('1+2')
    assert field.result.text() == '= 3'
    field.edit.returnPressed.emit()
    assert maya.named('move')[0][1][:3] == (0, 3, 0)
    assert 'Translate applied to 3 faces' in panel.status_label.text()


def test_invalid_field_blocks_apply(panel, maya):
    field = panel.rotate_row.fields[2]
    field.edit.setText('sin(')
    assert not panel.apply_button.isEnabled()
    assert panel.status_label.text().startswith('Rotate Z:')
    field.edit.returnPressed.emit()
    assert not maya.named('rotate')
    panel.reset()
    assert panel.apply_button.isEnabled()
    assert panel.status_label.text() == ''


def test_choices_are_remembered(panel, maya):
    panel.space_buttons._buttons[scene.WORLD].click()
    panel.angle_buttons._buttons['degrees'].click()
    panel.gizmo_check.click()
    again = TransformPanel()
    assert again.space == scene.WORLD
    assert again.evaluator.angle_unit == 'degrees'
    assert not again.gizmo_check.isChecked()


def test_gizmo_only_moves_when_asked(panel, maya):
    assert not maya.named('manipMoveContext')
    panel.space_buttons._buttons[scene.WORLD].click()
    assert len(maya.named('manipMoveContext')) == 1
    panel.gizmo_check.click()
    panel.space_buttons._buttons[scene.LOCAL].click()
    assert len(maya.named('manipMoveContext')) == 1


def test_docking(app, maya, monkeypatch):
    host = QtWidgets.QWidget()
    QtWidgets.QVBoxLayout(host)
    util = type('MQtUtil', (), {'findControl': staticmethod(
        lambda name: shiboken.getCppPointer(host)[0])})
    monkeypatch.setattr(docking.omui, 'MQtUtil', util, raising=False)
    manager = docking.DockManager()
    manager.show()
    created = maya.named('workspaceControl')[-1][2]
    assert created['dockToMainWindow'] == ('right', False)

    exec(created['uiScript'], {})
    panel = docking.DockManager._panel
    assert panel.parent() is host
    jobs = maya.named('scriptJob')
    assert all(job[2]['parent'] == docking.CONTROL for job in jobs)

    panel.dock_requested.emit('float')
    assert maya.named('workspaceControl')[-1][2] == {
        'edit': True, 'floating': True}
    manager.show()
    assert maya.named('workspaceControl')[-1][2]['restore']

    maya.selected = ['pCube1']
    jobs[0][2]['event'][1]()
    assert panel.selection.count == 1
    shiboken.delete(panel)
    jobs[0][2]['event'][1]()


def test_local_gizmo_follows_selection_type(panel, maya):
    maya.selected = ['pCube1']
    panel.refresh_selection()
    assert maya.named('manipMoveContext')[-1][2]['mode'] == 0
    maya.selected = ['pCube1.f[0]']
    panel.refresh_selection()
    assert maya.named('manipMoveContext')[-1][2]['mode'] == 10
