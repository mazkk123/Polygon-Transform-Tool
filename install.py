"""Drag this file into a Maya viewport to add the tool to the current shelf."""

import os
import sys

import maya.cmds as cmds
import maya.mel as mel

LAUNCH = """import sys
if {root!r} not in sys.path:
    sys.path.insert(0, {root!r})
import polygon_transform
polygon_transform.show()
"""


def onMayaDroppedPythonFile(*_args):
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
    command = LAUNCH.format(root=root)
    shelves = mel.eval('$polygonTransformTmp = $gShelfTopLevel')
    shelf = cmds.shelfTabLayout(shelves, query=True, selectTab=True)
    cmds.shelfButton(
        parent=shelf, label='Polygon Transform', annotation='Polygon Transform',
        image='commandButton.png', imageOverlayLabel='Poly',
        sourceType='python', command=command)
    if root not in sys.path:
        sys.path.insert(0, root)
    import polygon_transform
    polygon_transform.show()
