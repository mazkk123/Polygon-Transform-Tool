"""One import point for Qt: PySide6 (Maya 2025+) or PySide2 (2017 to 2024)."""

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    import shiboken6 as shiboken
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    import shiboken2 as shiboken

__all__ = ['QtCore', 'QtGui', 'QtWidgets', 'shiboken']
