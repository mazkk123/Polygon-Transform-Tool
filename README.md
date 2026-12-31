# Polygon Transform Tool

A dockable Maya panel for moving, rotating and scaling objects, faces, edges and
vertices by typing sums such as `1 + 2` or `sin(pi/6) * 2`, in local or world space.

![The panel with faces selected, an invalid entry, and nothing selected](images/panel.png)

## Installing

Needs Maya 2017 or later (Python 2.7 or 3, PySide2 or PySide6).

1. Copy this folder somewhere permanent on your machine.
2. Drag `install.py` from the folder into a Maya viewport.

This opens the tool and adds a button for it to the current shelf. To open it from
the Script Editor instead:

```python
import sys
sys.path.insert(0, r'C:\path\to\Polygon-Transform-Tool\src')
import polygon_transform
polygon_transform.show()          # or show('left'), 'bottom', 'channelBox', 'float'
```

If you used version 2, delete its old shelf button; `transform_2.0.py` is replaced by
this package.

## Using it

1. Select an object or mesh components. The panel shows what is selected.
2. Choose **Local space** or **World space**.
3. Type into any X, Y or Z field. The result appears under the field as you type.
4. Press Enter or **Apply**. Each Apply adds to the current position and is one undo.

| Selection | Local space | World space |
| --- | --- | --- |
| Objects | Each object's own axes | Scene axes (scale stays on the object's axes) |
| Faces, edges | Each one's own normal; Z points outwards | Scene axes, around the selection's centre |
| Vertices, or a mix | Move along normals (Z); rotate and scale on the object's axes | Scene axes, around the selection's centre |

- **Dock** moves the panel left, right or below the viewport, beside the Channel Box,
  or into a floating window. You can also drag its tab, like any Maya editor.
- **Match viewport gizmo** switches the axes of Maya's Move, Rotate and Scale tools to
  match Local or World.
- **Radians / Degrees** sets what `sin`, `cos` and `tan` expect. Radians is the default,
  as in version 2.
- **?** lists the operators and functions: `+ - * / // % ^`, `sin cos tan asin acos
  atan`, `sqrt pow abs min max round floor ceil`, `pi` and `e`.

## Code layout

| File in `src/polygon_transform` | Classes | Job |
| --- | --- | --- |
| `expressions.py` | `ExpressionEvaluator` | Works out typed sums safely, without `eval` |
| `scene.py` | `Selection`, `TransformApplier`, `Viewport`, `Settings` | All Maya scene access |
| `widgets.py` | `SegmentedControl`, `ExpressionField`, `TransformRow` | Reusable controls |
| `panel.py` | `TransformPanel`, `SpaceText` | Layout, labels and actions |
| `docking.py` | `DockManager` | Docking and following the selection |

The tests run without Maya: `pip install pytest PySide6`, then `python -m pytest`.

The clips in `Videos` show version 2.
