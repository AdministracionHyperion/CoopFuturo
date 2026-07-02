"""Model trainer — trains or retrains the scheduler model."""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import cross_val_score
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)


class ModelTrainer:
    def __init__(self, model_path: Path):
        self._model_path = model_path

    def train(self, features: np.ndarray, targets: np.ndarray) -> dict[str, Any]:
        if len(features) < 10:
            raise ValueError("Need at least 10 samples to train")

        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(features)

        model = GradientBoostingRegressor(
            n_estimators=100, learning_rate=0.1, max_depth=4, random_state=42
        )

        scores = cross_val_score(model, X_scaled, targets, cv=min(5, len(features)), scoring="r2")
        model.fit(X_scaled, targets)

        self._model_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._model_path, "wb") as f:
            pickle.dump({"model": model, "scaler": scaler}, f)

        result = {
            "r2_mean": float(np.mean(scores)),
            "r2_std": float(np.std(scores)),
            "n_samples": len(features),
            "model_path": str(self._model_path),
        }
        logger.info("Model trained: %s", result)
        return result
