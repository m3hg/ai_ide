"""Model picker widget for selecting AI models."""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from core.model_router import ModelCapability, ModelRouter
from core.puter_client import ModelInfo

logger = logging.getLogger(__name__)


class ModelPicker(QWidget):
    """Widget for selecting and managing AI models."""

    model_selected = Signal(str)

    def __init__(self, model_router: ModelRouter, parent=None) -> None:
        super().__init__(parent)
        self._router = model_router
        self._models: list[ModelInfo] = []
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(6)

        label = QLabel("Model:")
        label.setStyleSheet("color: #8b949e; font-size: 12px;")
        layout.addWidget(label)

        self._combo = QComboBox()
        self._combo.setMinimumWidth(180)
        self._combo.currentIndexChanged.connect(self._on_model_selected)
        layout.addWidget(self._combo)

        self._refresh_btn = QPushButton("↻")
        self._refresh_btn.setObjectName("icon_btn")
        self._refresh_btn.setFixedSize(28, 28)
        self._refresh_btn.setToolTip("Refresh models")
        self._refresh_btn.clicked.connect(self._refresh_models)
        layout.addWidget(self._refresh_btn)

    def load_models(self, capability_filter: str | None = None) -> None:
        """Load available models into the combo box."""
        try:
            if capability_filter and capability_filter != "All":
                cap_map = {
                    "Coding": ModelCapability.CODING,
                    "Reasoning": ModelCapability.REASONING,
                    "Speed": ModelCapability.SPEED,
                    "Cheap": ModelCapability.CHEAP,
                }
                cap = cap_map.get(capability_filter)
                self._models = self._router.get_available_models(cap)
            else:
                self._models = self._router.get_available_models()

            self._combo.clear()
            for model in self._models:
                display = f"{model.name}"
                if model.provider:
                    display += f" ({model.provider})"
                self._combo.addItem(display, model.id)

            if self._models:
                self._combo.setCurrentIndex(0)

        except Exception as exc:
            logger.error("Failed to load models: %s", exc)
            self._combo.clear()
            self._combo.addItem("Failed to load models", "")

    def get_selected_model(self) -> str | None:
        """Get the currently selected model ID."""
        idx = self._combo.currentIndex()
        if idx >= 0 and idx < len(self._models):
            return self._models[idx].id
        return None

    def set_model(self, model_id: str) -> None:
        """Set the selected model by ID."""
        for i, model in enumerate(self._models):
            if model.id == model_id:
                self._combo.setCurrentIndex(i)
                return

    def _on_model_selected(self, index: int) -> None:
        if 0 <= index < len(self._models):
            model_id = self._models[index].id
            self._router.set_manual_override(model_id)
            self.model_selected.emit(model_id)

    def _refresh_models(self) -> None:
        self.load_models()
