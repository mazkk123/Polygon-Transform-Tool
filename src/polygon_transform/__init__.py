"""Polygon Transform Tool: type maths to move, rotate and scale a selection.

    import polygon_transform
    polygon_transform.show()
"""

__version__ = '3.0.0'


def show(position=None):
    """Open the tool. See docking.DOCK_POSITIONS for the position names."""
    from polygon_transform import docking
    return docking.DockManager().show(position)
