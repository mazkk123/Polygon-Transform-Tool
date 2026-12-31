import pytest

from polygon_transform import scene

ZERO, ONE = (0, 0, 0), (1, 1, 1)


def apply(maya, selected, space, translate=ZERO, rotate=ZERO, scale=ONE):
    maya.selected = selected
    return scene.TransformApplier().apply(
        scene.Selection.current(), space, translate, rotate, scale)


@pytest.mark.parametrize('selected, kind, count, description', [
    ([], scene.NOTHING, 0, 'Nothing selected'),
    (['pCube1'], scene.OBJECT, 1, '1 object: pCube1'),
    (['a', '|g|b'], scene.OBJECT, 2, '2 objects: a + 1 more'),
    (['|g|b.f[1]'], scene.FACE, 1, '1 face on b'),
    (['a.vtx[0:4]', 'a.vtx[9]'], scene.VERTEX, 6, '6 vertices on a'),
    (['a.vtx[*]'], scene.VERTEX, 382, '382 vertices on a'),
    (['a.e[2]', 'b.f[3]'], scene.MIXED, 2, '2 components on a + 1 more'),
    (['pCubeShape1'], scene.OBJECT, 1, '1 object: pCube1'),
    (['curve1.cv[0]'], scene.NOTHING, 0, 'Nothing selected'),
    (['a.map[0]'], scene.NOTHING, 0, 'Nothing selected'),
])
def test_selection(maya, selected, kind, count, description):
    maya.selected = selected
    selection = scene.Selection.current()
    assert (selection.kind, selection.count) == (kind, count)
    assert selection.description == description


@pytest.mark.parametrize('space, flag', [
    (scene.WORLD, 'worldSpace'), (scene.LOCAL, 'objectSpace')])
def test_objects(maya, space, flag):
    assert apply(maya, ['a', 'b'], space, (1, 2, 3), (0, 45, 0),
                 (2, 2, 2)) == ['translate', 'rotate', 'scale']
    move, rotate, scale = maya.named('move', 'rotate', 'scale')
    assert move[1] == (1, 2, 3, ['a', 'b']) and move[2][flag]
    assert rotate[1] == (0, 45, 0, ['a', 'b']) and rotate[2][flag]
    assert scale[1] == (2, 2, 2, ['a', 'b'])
    assert all(call[2]['relative'] for call in (move, rotate, scale))


def test_world_components_share_a_pivot(maya):
    apply(maya, ['a.f[0]', 'b.f[1]'], scene.WORLD, rotate=(0, 9, 0),
          scale=(2, 1, 1))
    rotate, scale = maya.named('rotate', 'scale')
    assert rotate[2]['pivot'] == scale[2]['pivot'] == [1.0, 2.0, 3.0]
    assert scale[2]['worldSpace']


@pytest.mark.parametrize('component, command', [
    ('f', 'polyMoveFacet'), ('e', 'polyMoveEdge')])
def test_local_scale_scales(maya, component, command):
    """Version 2 passed the scale values to the rotate flags."""
    items = ['a.{0}[0]'.format(component), 'b.{0}[1]'.format(component)]
    apply(maya, items, scene.LOCAL, scale=(2, 2, 2))
    calls = maya.named(command)
    assert [call[1] for call in calls] == [([items[0]],), ([items[1]],)]
    assert calls[0][2] == {
        'constructionHistory': True, 'localScale': (2, 2, 2)}


def test_local_vertices(maya):
    apply(maya, ['a.vtx[0]'], scene.LOCAL, (0, 0, 1), scale=(2, 2, 2))
    assert maya.named('polyMoveVertex')[0][2]['localTranslate'] == (0, 0, 1)
    assert maya.named('scale')[0][2]['objectSpace']
    assert not maya.named('move')


def test_one_undo_step_and_selection_kept(maya):
    apply(maya, ['a.f[0]'], scene.LOCAL, (1, 0, 0), (1, 0, 0), (2, 1, 1))
    assert maya.calls[0][2]['openChunk']
    assert maya.calls[-1][2]['closeChunk']
    assert maya.calls[-2] == ('select', (['a.f[0]'],), {'replace': True})


def test_no_change_leaves_scene_alone(maya):
    assert apply(maya, ['a'], scene.WORLD) == []
    assert maya.calls == []


def test_failure_closes_undo_step(maya):
    maya.fail['move'] = 'translateX is locked'
    with pytest.raises(scene.TransformError, match='locked'):
        apply(maya, ['a'], scene.WORLD, (1, 0, 0))
    assert maya.calls[-1][2]['closeChunk']
