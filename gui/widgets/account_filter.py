"""Window-wide account filter: a button whose menu ticks accounts on and off.

Sits beside the main tabs so it is visible from all of them. Nothing ticked
means every account. The choice is saved, but it only takes effect for
accounts that exist: if every saved account is gone (an older backup was
restored, say) the filter shows everything rather than an empty app.
"""
from __future__ import annotations

import json
from typing import Iterable, Optional

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QAction, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QMenu, QToolButton

from gui.settings_keys import ACCOUNTS_SELECTED

NO_ACCOUNT_LABEL = "No account"


def account_label(account: str) -> str:
    return account or NO_ACCOUNT_LABEL


class _StickyMenu(QMenu):
    """Stays open while checkable items are toggled, so several accounts can
    be picked in one visit."""

    def _toggle_active(self) -> bool:
        action = self.activeAction()
        if action is None or not action.isCheckable():
            return False
        action.trigger()
        return True

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if not self._toggle_active():
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return,
                           Qt.Key.Key_Enter) and self._toggle_active():
            return
        super().keyPressEvent(event)


class AccountFilterButton(QToolButton):
    """Emits ``selection_changed`` when the user changes which accounts show."""

    selection_changed = Signal()

    def __init__(self, settings: Optional[QSettings] = None, parent=None):
        super().__init__(parent)
        self.setObjectName("AccountFilter")
        self._settings = settings
        self._available: list[str] = []
        self._wanted: set[str] = self._load()
        self._menu = _StickyMenu(self)
        self.setMenu(self._menu)
        self._rebuild_menu()
        self.setVisible(False)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._update_text()

    # ---- public API --------------------------------------------------------

    def selected(self) -> Optional[list[str]]:
        """Accounts to show, or None for all of them."""
        active = [a for a in self._available if a in self._wanted]
        return active or None

    def available(self) -> list[str]:
        return list(self._available)

    def set_available(self, accounts: Iterable[str]) -> None:
        """Refresh the choices. Keeps the selection; emits nothing."""
        accounts = list(accounts)
        if accounts == self._available:
            return
        self._available = accounts
        # With only account-less trades there is nothing to choose between.
        self.setVisible(any(self._available))
        self._rebuild_menu()
        self._update_text()

    def set_selected(self, accounts: Optional[Iterable[str]]) -> None:
        self._wanted = set(accounts or ())
        self._save()
        self._sync_checks()
        self._update_text()
        self.selection_changed.emit()

    # ---- internals ---------------------------------------------------------

    def _rebuild_menu(self) -> None:
        self._menu.clear()
        self._act_all = QAction("All accounts", self._menu, checkable=True)
        self._act_all.triggered.connect(lambda: self.set_selected(None))
        self._menu.addAction(self._act_all)
        self._menu.addSeparator()
        self._account_actions: dict[str, QAction] = {}
        for account in self._available:
            # "&" marks a shortcut letter in Qt menus; double it to show it.
            act = QAction(
                account_label(account).replace("&", "&&"), self._menu,
                checkable=True,
            )
            act.triggered.connect(
                lambda _checked=False, a=account: self._toggle(a)
            )
            self._menu.addAction(act)
            self._account_actions[account] = act
        self._sync_checks()

    def _toggle(self, account: str) -> None:
        # Start from what is in effect, so accounts that no longer exist
        # drop out of the saved choice once the user changes it.
        self.set_selected(set(self.selected() or ()) ^ {account})

    def _sync_checks(self) -> None:
        chosen = set(self.selected() or ())
        self._act_all.setChecked(not chosen)
        for account, act in self._account_actions.items():
            act.setChecked(account in chosen)

    def _update_text(self) -> None:
        chosen = self.selected()
        if chosen is None:
            text = "All accounts"
        elif len(chosen) == 1:
            text = f"Account: {account_label(chosen[0])}"
        else:
            text = f"{len(chosen)} of {len(self._available)} accounts"
        self.setText(text.replace("&", "&&"))
        self.setToolTip(
            "Show every tab for all accounts, or only the ones you tick."
            + ("" if chosen is None else
               "\nShowing: " + ", ".join(account_label(a) for a in chosen))
        )

    def _load(self) -> set[str]:
        if self._settings is None:
            return set()
        try:
            saved = json.loads(self._settings.value(ACCOUNTS_SELECTED, "[]"))
        except (TypeError, ValueError):
            return set()
        if not isinstance(saved, list):
            return set()
        return {a for a in saved if isinstance(a, str)}

    def _save(self) -> None:
        if self._settings is not None:
            self._settings.setValue(
                ACCOUNTS_SELECTED, json.dumps(sorted(self._wanted)),
            )
