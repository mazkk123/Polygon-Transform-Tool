"""Runs the tool outside Maya against a recording stand-in for maya.cmds."""

import os
import sys
import types

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


class FakeCmds(types.ModuleType):
    """Records scene-changing calls and answers the queries the tool makes."""

    def __init__(self):
        types.ModuleType.__init__(self, 'maya.cmds')
        self.reset()

    def reset(self):
        self.calls = []
        self.selected = []
        self.option_vars = {}
        self.fail = {}
        self.control_exists = False

    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)

        def record(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            if name in self.fail:
                raise RuntimeError(self.fail[name])
        return record

    def named(self, *names):
        return [call for call in self.calls if call[0] in names]

    def ls(self, names=None, selection=False, type=None, shapes=False):
        if selection:
            return list(self.selected)
        if shapes:
            return [n for n in names if 'Shape' in n]
        return [n for n in names if 'Shape' not in n]

    def listRelatives(self, names, parent=False, path=False):
        return [n.replace('Shape', '') for n in names]

    def polyEvaluate(self, node, **flags):
        return 382

    def polyListComponentConversion(self, items, toVertex=False):
        return sorted({i.split('.')[0] + '.vtx[0:3]' for i in items})

    def exactWorldBoundingBox(self, items):
        return [0.0, 0.0, 0.0, 2.0, 4.0, 6.0]

    def currentUnit(self, query=True, linear=False, angle=False):
        return 'cm' if linear else 'deg'

    def optionVar(self, **flags):
        if 'exists' in flags:
            return flags['exists'] in self.option_vars
        if 'query' in flags:
            return self.option_vars[flags['query']]
        (key, value), = flags.values()
        self.option_vars[key] = value

    def evalDeferred(self, function):
        function()

    def workspaceControl(self, name, **flags):
        self.calls.append(('workspaceControl', (name,), flags))
        if flags.get('exists'):
            return self.control_exists
        self.control_exists = True


FAKE = FakeCmds()
_maya = types.ModuleType('maya')
_maya.cmds = FAKE
_maya.OpenMayaUI = types.ModuleType('maya.OpenMayaUI')
sys.modules.update({'maya': _maya, 'maya.cmds': FAKE,
                    'maya.OpenMayaUI': _maya.OpenMayaUI})


@pytest.fixture
def maya():
    FAKE.reset()
    return FAKE


@pytest.fixture(scope='session')
def app():
    from polygon_transform.qt import QtWidgets
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
