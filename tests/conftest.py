"""Mocks de PySide6.QtCore para permitir testes dos models sem Qt instalado."""

from __future__ import annotations

import os
import sys
import types
from unittest.mock import MagicMock


def _install_qt_mocks():
    """Instala mocks de PySide6.QtCore e PySide6.QtQml no sys.modules."""
    # KPDV_QT_REAL=1 (job qml do CI): usa o PySide6 real para os testes em tests/qt/
    if os.environ.get("KPDV_QT_REAL") == "1":
        return
    if "PySide6" in sys.modules:
        return

    pyside6 = types.ModuleType("PySide6")
    qtcore = types.ModuleType("PySide6.QtCore")
    qtqml = types.ModuleType("PySide6.QtQml")

    class _BoundSignal:
        def __init__(self):
            self._callbacks = []

        def connect(self, callback):
            self._callbacks.append(callback)

        def emit(self, *args, **kwargs):
            for cb in self._callbacks:
                cb(*args, **kwargs)

    class _Signal:
        def __init__(self, *args, **kwargs):
            self._name = None

        def __set_name__(self, owner, name):
            self._name = name

        def __get__(self, obj, objtype=None):
            if obj is None:
                return self
            if not hasattr(obj, "_signals"):
                obj._signals = {}
            if self._name not in obj._signals:
                obj._signals[self._name] = _BoundSignal()
            return obj._signals[self._name]

    class _Slot:
        def __init__(self, *args, **kwargs):
            pass

        def __call__(self, func):
            return func

    class _Property:
        def __init__(self, *args, **kwargs):
            self._fget = None
            self._fset = None

        def __call__(self, func):
            self._fget = func
            return self

        def setter(self, func):
            self._fset = func
            return self

        def __get__(self, obj, objtype=None):
            if obj is None:
                return self
            if self._fget:
                return self._fget(obj)
            return None

        def __set__(self, obj, value):
            if self._fset:
                self._fset(obj, value)

    class _QAbstractListModel:
        dataChanged = _Signal()
        rowsInserted = _Signal()
        rowsRemoved = _Signal()
        modelReset = _Signal()

        def __init__(self, parent=None):
            self._parent = parent

        def beginResetModel(self):
            pass

        def endResetModel(self):
            pass

        def beginInsertRows(self, *args):
            pass

        def endInsertRows(self):
            pass

        def beginRemoveRows(self, *args):
            pass

        def endRemoveRows(self):
            pass

        def index(self, row, col):
            return _QModelIndex(row, col)

    class _QModelIndex:
        def __init__(self, row=-1, col=-1):
            self._row = row
            self._col = col

        def isValid(self):
            return self._row >= 0

        def row(self):
            return self._row

    class _Qt:
        class ItemDataRole:
            DisplayRole = 0
            UserRole = 256

    class _QTimer:
        def __init__(self, parent=None):
            pass

        def setSingleShot(self, v):
            pass

        def setInterval(self, v):
            pass

        @property
        def timeout(self):
            return MagicMock()

        def start(self):
            pass

    qtcore.Signal = _Signal
    qtcore.Slot = _Slot
    qtcore.Property = _Property
    qtcore.QAbstractListModel = _QAbstractListModel
    qtcore.QModelIndex = _QModelIndex
    qtcore.Qt = _Qt
    qtcore.QTimer = _QTimer
    qtcore.QObject = object
    qtcore.QThreadPool = MagicMock()
    qtcore.QRunnable = object

    def _qml_element(*args, **kwargs):
        # Usado como @QmlElement ou @QmlElement(name=...)
        if len(args) == 1 and isinstance(args[0], type):
            return args[0]  # @QmlElement sem parenteses

        def decorator(cls):
            return cls

        return decorator

    qtqml.QmlElement = _qml_element

    pyside6.QtCore = qtcore
    pyside6.QtQml = qtqml

    sys.modules["PySide6"] = pyside6
    sys.modules["PySide6.QtCore"] = qtcore
    sys.modules["PySide6.QtQml"] = qtqml


_install_qt_mocks()
