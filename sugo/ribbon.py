"""Szalag (Office 2007-szerű eszköztár): Fájl gomb lenyíló menüvel + fülek + gombok.

A Pénzügyi Napló RibbonBar-jából átvéve (Qt6-ra igazítva). A gombok QAction-ökre kötődnek
(setDefaultAction), ezért a menüsor, az eszköztár és a szalag ugyanazokat a műveleteket és
állapotokat (engedélyezett / bejelölt) osztja meg. A fülsorra dupla kattintva a szalag
tartalma összecsukható / kinyitható.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QSizePolicy, QStackedWidget, QTabBar, QToolButton, QVBoxLayout, QWidget,
)


class RibbonBar(QWidget):
    toggled = Signal(bool)          # True = kinyitva, False = összecsukva

    EXPANDED_HEIGHT = 118
    ICON_SIZE = 28
    COLLAPSED_EXTRA = 8

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ribbonBar")

        # Fájl gomb (a Fájl lenyíló menüt a hívó állítja be: file_btn.setMenu)
        self.file_btn = QToolButton(self)
        self.file_btn.setObjectName("ribbonFileButton")
        self.file_btn.setText("Fájl")
        self.file_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.file_btn.setToolTip("Fájl: adatbázis-műveletek, beállítások, kilépés")

        self.tabbar = QTabBar(self)
        self.tabbar.setObjectName("ribbonTabs")
        self.tabbar.setExpanding(False)
        self.tabbar.setMovable(False)
        self.tabbar.setDrawBase(False)
        self.tabbar.setToolTip("Dupla kattintással a szalag összecsukható / kinyitható")

        self.stack = QStackedWidget(self)
        self.stack.setObjectName("ribbonStack")

        top_row = QWidget(self)
        top_row.setObjectName("ribbonTopRow")
        top = QHBoxLayout(top_row)
        top.setContentsMargins(6, 4, 6, 0)
        top.setSpacing(6)
        top.addWidget(self.file_btn, 0)
        top.addWidget(self.tabbar, 1)

        line_top = QFrame(self)
        line_top.setObjectName("ribbonLineTop")
        line_top.setFrameShape(QFrame.Shape.HLine)
        line_top.setFrameShadow(QFrame.Shadow.Sunken)
        line_bottom = QFrame(self)
        line_bottom.setObjectName("ribbonLineBottom")
        line_bottom.setFrameShape(QFrame.Shape.HLine)
        line_bottom.setFrameShadow(QFrame.Shadow.Sunken)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(top_row)
        root.addWidget(line_top)
        root.addWidget(self.stack)
        root.addWidget(line_bottom)

        self.tabbar.currentChanged.connect(self.stack.setCurrentIndex)
        self.tabbar.tabBarDoubleClicked.connect(self._toggle_collapse)

        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._expanded = True
        self.setFixedHeight(self.EXPANDED_HEIGHT)

    # ------------------------------------------------------------------
    def add_tab(self, title: str) -> QWidget:
        """Új fül; a visszaadott oldalra kerülnek a gombok."""
        index = self.tabbar.addTab(title)
        page = QWidget(self)
        lay = QHBoxLayout(page)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(8)
        lay.addStretch(1)
        self.stack.insertWidget(index, page)
        if self.tabbar.count() == 1:
            self.tabbar.setCurrentIndex(0)
            self.stack.setCurrentIndex(0)
        return page

    def add_action_button(self, tab_page: QWidget, action) -> QToolButton:
        lay = tab_page.layout()
        btn = QToolButton(tab_page)
        btn.setDefaultAction(action)
        btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        btn.setIconSize(QSize(self.ICON_SIZE, self.ICON_SIZE))
        btn.setAutoRaise(False)
        btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        lay.insertWidget(lay.count() - 1, btn)          # a záró stretch elé
        return btn

    def add_separator(self, tab_page: QWidget, spacing: int = 8) -> None:
        lay = tab_page.layout()
        lay.insertSpacing(lay.count() - 1, spacing)
        sep = QFrame(tab_page)
        sep.setObjectName("ribbonSeparator")
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        sep.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        lay.insertWidget(lay.count() - 1, sep)
        lay.insertSpacing(lay.count() - 1, spacing)

    def tab_titles(self) -> list[str]:
        return [self.tabbar.tabText(i) for i in range(self.tabbar.count())]

    def tab_actions(self) -> set:
        """A szalag fülein lévő gombok QAction-jei (a Fájl menü nélkül)."""
        actions = set()
        for i in range(self.stack.count()):
            for btn in self.stack.widget(i).findChildren(QToolButton):
                if btn.defaultAction() is not None:
                    actions.add(btn.defaultAction())
        return actions

    @property
    def expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = expanded
        self.stack.setVisible(expanded)
        self.setFixedHeight(self.EXPANDED_HEIGHT if expanded
                            else self.tabbar.sizeHint().height() + self.COLLAPSED_EXTRA + 4)
        self.toggled.emit(expanded)

    def _toggle_collapse(self, _index: int) -> None:
        self.set_expanded(not self._expanded)
