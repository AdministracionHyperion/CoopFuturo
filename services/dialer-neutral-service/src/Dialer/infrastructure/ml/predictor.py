"""Predictor — wraps the trained ML model for inference."""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Optional

import numpy as np


class SchedulerPredictor:
    def __init__(self, model_path: Path):
        self._model = None
        self._scaler = None
        self._loaded = False
        self._model_path = model_path
        self._try_load()

    def _try_load(self) -> None:
        if self._model_path.exists():
            try:
                with open(self._model_path, "rb") as f:
                    data = pickle.load(f)
                    self._model = data["model"]
                    self._scaler = data["scaler"]
                    self._loaded = True
            except Exception:
                pass

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def predict_contact_rate(self, features: list[float]) -> Optional[float]:
        if not self._loaded:
            return None
        try:
            scaled = self._scaler.transform([features])
            return float(self._model.predict(scaled)[0])
        except Exception:
            return None

    def predict_batch(self, features_list: list[list[float]]) -> list[float]:
        if not self._loaded:
            return [0.2] * len(features_list)
        try:
            scaled = self._scaler.transform(features_list)
            return [float(v) for v in self._model.predict(scaled)]
        except Exception:
            return [0.2] * len(features_list)
