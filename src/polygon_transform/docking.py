"""Hosts the panel in a Maya workspace control, so it docks like any editor."""

import os

import maya.cmds as cmds
import maya.OpenMayaUI as omui

from polygon_transform.panel import TransformPanel
from polygon_transform.qt import QtWidgets, shiboken

CONTROL = 'polygonTransformWorkspaceControl'
TITLE = 'Polygon Transform'
DEFAULT_POSITION = 'right'

# key, menu label, workspaceControl flags
DOCK_POSITIONS = [
    ('left', 'Left of viewport', {'dockToMainWindow': ('left', False)}),
    ('right', 'Right of viewport', {'dockToMainWindow': ('right', False)}),
    ('bottom', 'Below viewport', {'dockToMainWindow': ('bottom', False)}),
    ('channelBox', 'Tab beside Channel Box',
     {'tabToControl': ('ChannelBoxLayerEditor', -1)}),
    ('float', 'Floating window', {'floating': True}),
]

# Maya runs this whenever it rebuilds the control, including at startup when a
# saved workspace contains it, so it must find the package by itself.
UI_SCRIPT = """
import sys
if {root!r} not in sys.path:
    sys.path.insert(0, {root!r})
from polygon_transform import docking
docking.DockManager().build()
""".format(root=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class DockManager(object):
    """Creates, moves and fills the workspace control."""

    # Holds the Python side of the panel for as long as Maya shows it.
    _panel = None

    def show(self, position=None):
        """Open the tool, or bring it back if it is already open."""
        if cmds.workspaceControl(CONTROL, exists=True):
            cmds.workspaceControl(CONTROL, edit=True, restore=True)
            if position:
                self.dock(position)
        else:
            flags = self._flags(position or DEFAULT_POSITION)
            cmds.workspaceControl(
                CONTROL, label=TITLE, retain=False, initialWidth=340,
                minimumWidth=300, uiScript=UI_SCRIPT, **flags)
        return DockManager._panel

    def dock(self, position):
        cmds.workspaceControl(CONTROL, edit=True, **self._flags(position))

    def build(self):
        """Put a new panel in the control. Called by Maya through UI_SCRIPT."""
        pointer = omui.MQtUtil.findControl(CONTROL)
        try:
            address = long(pointer)  # Python 2 on 64-bit Windows
        except NameError:
            address = int(pointer)
        host = shiboken.wrapInstance(address, QtWidgets.QWidget)
        panel = TransformPanel([(key, label) for key, label, _ in
                                DOCK_POSITIONS])
        panel.dock_requested.connect(self._on_dock_requested)
        host.layout().addWidget(panel)
        DockManager._panel = panel
        self._watch_scene(panel)
        return panel

    @staticmethod
    def _on_dock_requested(position):
        # Deferred: docking reparents the menu that is still handling a click.
        cmds.evalDeferred(lambda: DockManager().dock(position))

    @staticmethod
    def _watch_scene(panel):
        """Follow the scene. Maya ends these jobs when the control closes."""
        def refresh():
            if shiboken.isValid(panel):
                panel.refresh_selection()

        for event in ('SelectionChanged', 'NewSceneOpened', 'SceneOpened',
                      'linearUnitChanged', 'angularUnitChanged'):
            cmds.scriptJob(event=[event, refresh], parent=CONTROL)

    @staticmethod
    def _flags(position):
        for key, _label, flags in DOCK_POSITIONS:
            if key == position:
                return flags
        raise ValueError('Unknown dock position: {0}'.format(position))
