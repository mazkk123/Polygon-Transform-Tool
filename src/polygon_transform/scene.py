"""Everything that reads or changes the Maya scene. Has no Qt dependency."""

from contextlib import contextmanager
import re

import maya.cmds as cmds

LOCAL = 'local'
WORLD = 'world'

NOTHING = 'nothing'
OBJECT = 'object'
VERTEX = 'vertex'
EDGE = 'edge'
FACE = 'face'
MIXED = 'mixed'

NO_CHANGE = {
    'translate': (0.0, 0.0, 0.0),
    'rotate': (0.0, 0.0, 0.0),
    'scale': (1.0, 1.0, 1.0),
}


class TransformError(RuntimeError):
    """A transform could not be applied. The message is for the artist."""


class Selection(object):
    """What is selected, reduced to the parts this tool can transform."""

    _KINDS = {'vtx': VERTEX, 'e': EDGE, 'f': FACE, 'vtxFace': VERTEX}
    _COUNT_FLAGS = {VERTEX: 'vertex', EDGE: 'edge', FACE: 'face'}
    _NOUNS = {
        OBJECT: ('object', 'objects'),
        VERTEX: ('vertex', 'vertices'),
        EDGE: ('edge', 'edges'),
        FACE: ('face', 'faces'),
        MIXED: ('component', 'components'),
    }
    _COMPONENT = re.compile(r'^(?P<node>[^.]+)\.(?P<type>\w+)(?P<index>\[.+\])$')

    def __init__(self, kind=NOTHING, items=(), count=0, nodes=()):
        self.kind = kind
        self.items = list(items)
        self.count = count
        self.nodes = list(nodes)

    @classmethod
    def current(cls):
        """Read the live selection. Components win over whole objects."""
        selected = cmds.ls(selection=True) or []
        components, nodes, kinds, count = [], [], set(), 0
        for item in selected:
            match = cls._COMPONENT.match(item)
            kind = cls._KINDS.get(match.group('type')) if match else None
            if kind is None:
                continue
            components.append(item)
            kinds.add(kind)
            count += cls._count(match, kind)
            if match.group('node') not in nodes:
                nodes.append(match.group('node'))
        if components:
            kind = kinds.pop() if len(kinds) == 1 else MIXED
            return cls(kind, components, count, nodes)

        objects = cls._transforms([i for i in selected if '.' not in i])
        if objects:
            return cls(OBJECT, objects, len(objects), objects)
        return cls()

    @staticmethod
    def _transforms(names):
        """Transforms among the names, plus the parents of selected shapes."""
        if not names:
            return []
        found = cmds.ls(names, type='transform') or []
        shapes = cmds.ls(names, shapes=True) or []
        if shapes:
            parents = cmds.listRelatives(shapes, parent=True, path=True) or []
            found += [p for p in parents if p not in found]
        return found

    @classmethod
    def _count(cls, match, kind):
        """Count from the index text; flattening is slow on dense meshes."""
        total = 1
        for index in re.findall(r'\[([^\]]+)\]', match.group('index')):
            if index == '*':
                flag = {cls._COUNT_FLAGS[kind]: True}
                return cmds.polyEvaluate(match.group('node'), **flag)
            if ':' in index:
                first, last = index.split(':')
                total *= int(last) - int(first) + 1
        return total

    @property
    def is_empty(self):
        return self.kind == NOTHING

    @property
    def is_component(self):
        return self.kind not in (NOTHING, OBJECT)

    @property
    def noun(self):
        """'face' or 'faces', to match the count."""
        return self._NOUNS[self.kind][0 if self.count == 1 else 1]

    @property
    def description(self):
        if self.is_empty:
            return 'Nothing selected'
        name = self.nodes[0].split('|')[-1]
        if len(self.nodes) > 1:
            name += ' + {0} more'.format(len(self.nodes) - 1)
        return '{0} {1} on {2}'.format(self.count, self.noun, name) \
            if self.is_component else \
            '{0} {1}: {2}'.format(self.count, self.noun, name)


class TransformApplier(object):
    """Applies relative transforms to a Selection as one undo step."""

    def apply(self, selection, space, translate, rotate, scale):
        """Return the names of the channels that changed the scene."""
        if selection.is_empty:
            raise TransformError('Select an object or mesh components first')
        values = {'translate': tuple(translate), 'rotate': tuple(rotate),
                  'scale': tuple(scale)}
        # Skipping no-ops stops every Apply adding needless history nodes.
        changes = {name: value for name, value in values.items()
                   if value != NO_CHANGE[name]}
        if not changes:
            return []

        original = cmds.ls(selection=True)
        with self._undo_step():
            try:
                self._dispatch(selection, space, changes)
            except (RuntimeError, ValueError) as error:
                raise TransformError(str(error).strip())
            finally:
                cmds.select(original, replace=True)
        return [n for n in ('translate', 'rotate', 'scale') if n in changes]

    def _dispatch(self, selection, space, changes):
        if selection.kind == OBJECT:
            self._apply_to_objects(selection.items, space, changes)
        elif space == WORLD:
            self._apply_to_components(selection.items, space, changes)
        elif selection.kind == FACE:
            self._apply_along_normals(
                cmds.polyMoveFacet, selection, changes)
        elif selection.kind == EDGE:
            self._apply_along_normals(
                cmds.polyMoveEdge, selection, changes)
        else:
            self._apply_to_local_vertices(selection, changes)

    @staticmethod
    def _apply_to_objects(objects, space, changes):
        space_flag = TransformApplier._space_flag(space)
        if 'translate' in changes:
            x, y, z = changes['translate']
            cmds.move(x, y, z, objects, relative=True,
                      worldSpaceDistance=True, **space_flag)
        if 'rotate' in changes:
            x, y, z = changes['rotate']
            cmds.rotate(x, y, z, objects, relative=True,
                        forceOrderXYZ=True, **space_flag)
        if 'scale' in changes:
            # An object's scale channels always follow its own axes.
            x, y, z = changes['scale']
            cmds.scale(x, y, z, objects, relative=True)

    @staticmethod
    def _apply_to_components(components, space, changes):
        """Transform components together, around their shared centre."""
        space_flag = TransformApplier._space_flag(space)
        if 'translate' in changes:
            x, y, z = changes['translate']
            cmds.move(x, y, z, components, relative=True,
                      worldSpaceDistance=True, **space_flag)
        if 'rotate' not in changes and 'scale' not in changes:
            return
        box = cmds.exactWorldBoundingBox(components)
        pivot = [(box[i] + box[i + 3]) / 2.0 for i in range(3)]
        if 'rotate' in changes:
            x, y, z = changes['rotate']
            cmds.rotate(x, y, z, components, relative=True, pivot=pivot,
                        forceOrderXYZ=True, **space_flag)
        if 'scale' in changes:
            x, y, z = changes['scale']
            cmds.scale(x, y, z, components, relative=True, pivot=pivot,
                       **space_flag)

    @staticmethod
    def _apply_along_normals(command, selection, changes):
        """Give each face or edge the transform in its own normal's frame."""
        flags = {'local' + name.capitalize(): value
                 for name, value in changes.items()}
        for components in TransformApplier._by_mesh(selection.items):
            command(components, constructionHistory=True, **flags)

    def _apply_to_local_vertices(self, selection, changes):
        """Move along normals; a lone point has no frame to turn or scale in,
        so rotate and scale use the object's axes."""
        vertices = cmds.polyListComponentConversion(
            selection.items, toVertex=True)
        rest = dict(changes)
        translate = rest.pop('translate', None)
        if translate:
            for components in self._by_mesh(vertices):
                cmds.polyMoveVertex(components, constructionHistory=True,
                                    localTranslate=translate)
        if rest:
            self._apply_to_components(vertices, LOCAL, rest)

    @staticmethod
    def _space_flag(space):
        return {'worldSpace': True} if space == WORLD else {'objectSpace': True}

    @staticmethod
    def _by_mesh(components):
        """The poly commands take the components of one mesh at a time."""
        groups, order = {}, []
        for component in components:
            node = component.split('.')[0]
            if node not in groups:
                groups[node] = []
                order.append(node)
            groups[node].append(component)
        return [groups[node] for node in order]

    @staticmethod
    @contextmanager
    def _undo_step():
        cmds.undoInfo(openChunk=True, chunkName='polygonTransform')
        try:
            yield
        finally:
            cmds.undoInfo(closeChunk=True)


class Viewport(object):
    """Feedback in the viewport itself."""

    # Axis modes of Maya's own Move, Rotate and Scale tools.
    _OBJECT_AXES = {'Move': 0, 'Rotate': 0, 'Scale': 0}
    _COMPONENT_AXES = {'Move': 10, 'Rotate': 10, 'Scale': 10}
    _WORLD_AXES = {'Move': 2, 'Rotate': 1, 'Scale': 2}

    @classmethod
    def match_gizmo(cls, space, selection):
        """Point Maya's manipulators along the axes the tool will use."""
        if space == WORLD:
            modes = cls._WORLD_AXES
        elif selection.is_component:
            modes = cls._COMPONENT_AXES
        else:
            modes = cls._OBJECT_AXES
        cmds.manipMoveContext('Move', edit=True, mode=modes['Move'])
        cmds.manipRotateContext('Rotate', edit=True, mode=modes['Rotate'])
        cmds.manipScaleContext('Scale', edit=True, mode=modes['Scale'])

    @staticmethod
    def message(text):
        cmds.inViewMessage(assistMessage=text, position='topCenter', fade=True)


class Settings(object):
    """Choices remembered between Maya sessions."""

    _PREFIX = 'polygonTransform_'

    def get(self, name, default):
        key = self._PREFIX + name
        return cmds.optionVar(query=key) if cmds.optionVar(exists=key) \
            else default

    def set(self, name, value):
        flag = 'stringValue' if not isinstance(value, int) else 'intValue'
        cmds.optionVar(**{flag: (self._PREFIX + name, value)})


def linear_unit():
    return cmds.currentUnit(query=True, linear=True)


def angular_unit():
    return cmds.currentUnit(query=True, angle=True)


def undo():
    cmds.undo()
