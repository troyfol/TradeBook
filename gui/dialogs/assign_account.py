"""Ask which account some trades belong to."""
from __future__ import annotations

from typing import Iterable, Optional

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QLabel, QMessageBox, QVBoxLayout,
)

from ingest.tradestation_parser import normalize_account


def make_account_combo(
    accounts: Iterable[str], current: str = "", parent=None,
) -> QComboBox:
    """Editable list of known accounts — pick one or type a new one."""
    combo = QComboBox(parent)
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    combo.addItems([a for a in accounts if a])
    combo.setCurrentText(current)
    combo.lineEdit().setPlaceholderText("Account name or number")
    combo.lineEdit().setMaxLength(64)
    # Qt completes case-insensitively by default, which would silently turn
    # a typed "sim2" into an existing "SIM2".
    combo.setCompleter(None)
    return combo


class AssignAccountDialog(QDialog):
    def __init__(
        self,
        message: str,
        accounts: Iterable[str],
        *,
        current: str = "",
        allow_blank: bool = False,
        reject_label: Optional[str] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Assign account")
        self.setMinimumWidth(420)
        self._allow_blank = allow_blank

        label = QLabel(message, self)
        label.setWordWrap(True)
        self.combo = make_account_combo(accounts, current, self)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        self.buttons.button(
            QDialogButtonBox.StandardButton.Ok
        ).setText("Assign")
        if reject_label:
            self.buttons.button(
                QDialogButtonBox.StandardButton.Cancel
            ).setText(reject_label)
        self.buttons.accepted.connect(self._on_accept)
        self.buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(label)
        layout.addWidget(self.combo)
        layout.addWidget(self.buttons)

    def account(self) -> str:
        return normalize_account(self.combo.currentText())

    def _on_accept(self) -> None:
        if not self.account() and not self._allow_blank:
            QMessageBox.information(
                self, "Account required", "Enter an account name or number.",
            )
            return
        self.accept()
