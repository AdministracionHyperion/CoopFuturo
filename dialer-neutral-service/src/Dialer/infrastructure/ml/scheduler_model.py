"""MLScheduler Colombia — aprende cuando subir/bajar el CPS.

Horarios Colombia (Ley 2300):
  L-V: 07:00-19:00 COT (12 horas)
  Sab: 08:00-15:00 COT (7 horas)
  Dom/Festivos: PROHIBIDO

Baseline de contact rate Colombia (investigacion):
  Lunes: arranque lento, mejora 10-12h
  Martes-Miercoles: mejor contactacion de la semana
  Jueves: buen dia, especialmente 14-18h
  Viernes: manana bien, tarde cae (gente sale temprano)
  Sabado: 9-12 AM buena contactacion

Modelo: HistGradientBoostingRegressor (10x mas rapido que GBR clasico).
Retrain cada 6h con datos de las ultimas 24h.
"""

from __future__ import annotations

import asyncio
import logging
import pickle
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import numpy as np

logger = logging.getLogger(__name__)

# CPS base por (hora, dia_semana) para Colombia
# Lunes=0, Sabado=5, Domingo=6 (prohibido)
COLOMBIA_CPS_SCHEDULE: dict[tuple[int, int], int] = {
    # Lunes (arranque lento)
    (7, 0): 15, (8, 0): 20, (9, 0): 25, (10, 0): 30,
    (11, 0): 35, (12, 0): 20, (13, 0): 25, (14, 0): 35,
    (15, 0): 40, (16, 0): 45, (17, 0): 40, (18, 0): 30,
    # Martes (peak)
    (7, 1): 20, (8, 1): 30, (9, 1): 40, (10, 1): 50,
    (11, 1): 55, (12, 1): 25, (13, 1): 30, (14, 1): 50,
    (15, 1): 60, (16, 1): 65, (17, 1): 55, (18, 1): 40,
    # Miercoles (peak)
    (7, 2): 20, (8, 2): 35, (9, 2): 45, (10, 2): 55,
    (11, 2): 60, (12, 2): 25, (13, 2): 30, (14, 2): 55,
    (15, 2): 65, (16, 2): 70, (17, 2): 60, (18, 2): 45,
    # Jueves
    (7, 3): 18, (8, 3): 28, (9, 3): 38, (10, 3): 48,
    (11, 3): 50, (12, 3): 22, (13, 3): 28, (14, 3): 48,
    (15, 3): 58, (16, 3): 60, (17, 3): 50, (18, 3): 35,
    # Viernes (cae en la tarde)
    (7, 4): 15, (8, 4): 25, (9, 4): 35, (10, 4): 42,
    (11, 4): 45, (12, 4): 20, (13, 4): 22, (14, 4): 38,
    (15, 4): 40, (16, 4): 35, (17, 4): 25, (18, 4): 18,
    # Sabado (8-15)
    (8, 5): 30, (9, 5): 40, (10, 5): 50, (11, 5): 55,
    (12, 5): 45, (13, 5): 35, (14, 5): 25,
}

# Baseline contact rate Colombia
COLOMBIA_CONTACT_RATE: dict[tuple[int, int], float] = {
    (7, 0): 0.08, (8, 0): 0.12, (9, 0): 0.14, (10, 0): 0.17,
    (11, 0): 0.18, (12, 0): 0.13, (13, 0): 0.12, (14, 0): 0.16,
    (15, 0): 0.19, (16, 0): 0.20, (17, 0): 0.18, (18, 0): 0.15,
    (7, 1): 0.10, (8, 1): 0.16, (9, 1): 0.20, (10, 1): 0.25,
    (11, 1): 0.26, (12, 1): 0.14, (13, 1): 0.13, (14, 1): 0.22,
    (15, 1): 0.28, (16, 1): 0.30, (17, 1): 0.27, (18, 1): 0.20,
    (7, 2): 0.11, (8, 2): 0.17, (9, 2): 0.22, (10, 2): 0.27,
    (11, 2): 0.28, (12, 2): 0.15, (13, 2): 0.14, (14, 2): 0.24,
    (15, 2): 0.30, (16, 2): 0.32, (17, 2): 0.29, (18, 2): 0.22,
    (7, 3): 0.10, (8, 3): 0.15, (9, 3): 0.20, (10, 3): 0.24,
    (11, 3): 0.25, (12, 3): 0.13, (13, 3): 0.12, (14, 3): 0.21,
    (15, 3): 0.27, (16, 3): 0.29, (17, 3): 0.26, (18, 3): 0.19,
    (7, 4): 0.09, (8, 4): 0.14, (9, 4): 0.19, (10, 4): 0.22,
    (11, 4): 0.23, (12, 4): 0.12, (13, 4): 0.11, (14, 4): 0.19,
    (15, 4): 0.22, (16, 4): 0.20, (17, 4): 0.16, (18, 4): 0.12,
    (8, 5): 0.18, (9, 5): 0.22, (10, 5): 0.24, (11, 5): 0.25,
    (12, 5): 0.22, (13, 5): 0.18, (14, 5): 0.12,
}

MIN_CPS = 5
MAX_CPS = 70


class MLScheduler:
    """Scheduler ML para Colombia con baseline de contactacion."""

    def __init__(self, model_path: Path, repo: Any = None):
        self._model_path = model_path
        self._repo = repo
        self._model = None
        self._scaler = None
        self._current_cps = 35
        self._is_trained = False
        self._cps_override: Optional[int] = None
        self._recent_rates: dict[int, list[float]] = {}
        self._load_or_init_model()

    def _load_or_init_model(self) -> None:
        if self._model_path.exists():
            try:
                with open(self._model_path, "rb") as f:
                    data = pickle.load(f)
                    self._model = data["model"]
                    self._scaler = data["scaler"]
                    self._is_trained = True
                    logger.info("Modelo ML cargado desde %s", self._model_path)
            except Exception:
                logger.warning("Fallo al cargar modelo ML, usando baseline Colombia")
                self._init_fresh_model()
        else:
            self._init_fresh_model()

    def _init_fresh_model(self) -> None:
        from sklearn.ensemble import HistGradientBoostingRegressor
        from sklearn.preprocessing import StandardScaler

        self._model = HistGradientBoostingRegressor(
            max_iter=200, learning_rate=0.05, max_depth=6,
            l2_regularization=0.1, early_stopping=True,
            validation_fraction=0.1, n_iter_no_change=20,
            random_state=42,
        )
        self._scaler = StandardScaler()

    def get_current_cps(self) -> int:
        """Retorna CPS recomendado para AHORA en Colombia."""
        if self._cps_override is not None:
            return self._cps_override

        import pytz
        cot = pytz.timezone("America/Bogota")
        now = datetime.now(cot)
        hour = now.hour
        weekday = now.weekday()

        if not self._is_trained:
            return COLOMBIA_CPS_SCHEDULE.get((hour, weekday), 20)

        try:
            features = self._build_features(now)
            features_scaled = self._scaler.transform([features])
            predicted_rate = float(self._model.predict(features_scaled)[0])
            cps = int(MIN_CPS + (predicted_rate * (MAX_CPS - MIN_CPS)))
            cps = max(MIN_CPS, min(MAX_CPS, cps))
            self._current_cps = cps
            return cps
        except Exception:
            return COLOMBIA_CPS_SCHEDULE.get((hour, weekday), 20)

    def get_base_contact_rate(self, hour: int, weekday: int) -> float:
        """Tasa de contactacion base para este horario Colombia."""
        return COLOMBIA_CONTACT_RATE.get((hour, weekday), 0.05)

    def set_cps_override(self, cps: Optional[int]) -> None:
        self._cps_override = cps

    def _build_features(self, dt: datetime) -> list[float]:
        return [
            float(dt.hour),
            float(dt.weekday()),
            float(dt.month),
            self._get_recent_contact_rate(dt.hour),
            self._get_avg_duration(dt.hour),
            self._get_voicemail_rate(dt.hour),
            self._get_no_answer_rate(dt.hour),
        ]

    def _get_recent_contact_rate(self, hour: int) -> float:
        rates = self._recent_rates.get(hour, [])
        return float(np.mean(rates)) if rates else 0.2

    def _get_avg_duration(self, hour: int) -> float:
        return 45.0

    def _get_voicemail_rate(self, hour: int) -> float:
        return 0.3

    def _get_no_answer_rate(self, hour: int) -> float:
        return 0.4

    def record_outcome(
        self, hour: int, contact_rate: float, avg_duration: float, voicemail_rate: float
    ) -> None:
        if hour not in self._recent_rates:
            self._recent_rates[hour] = []
        self._recent_rates[hour].append(contact_rate)
        if len(self._recent_rates[hour]) > 100:
            self._recent_rates[hour] = self._recent_rates[hour][-100:]

    async def retrain(self) -> None:
        """Reentrenar con datos de las ultimas 24h."""
        if self._repo is None:
            logger.warning("Sin repo configurado, omitiendo retrain")
            return

        try:
            import pandas as pd
            from sklearn.preprocessing import StandardScaler

            outcomes = await self._repo.get_outcomes_last_24h()
            if not outcomes or len(outcomes) < 1000:
                logger.info("Datos insuficientes para retrain (%d)", len(outcomes) if outcomes else 0)
                return

            df = pd.DataFrame(outcomes)
            hourly = df.groupby("hour").agg(
                total=("status", "count"),
                answered=("status", lambda x: (x == "answered").sum()),
                avg_duration=("duration_sec", "mean"),
                voicemail=("status", lambda x: (x == "voicemail").sum()),
                no_answer=("status", lambda x: (x == "no_answer").sum()),
            ).reset_index()

            hourly["contact_rate"] = hourly["answered"] / hourly["total"].clip(lower=1)
            hourly["voicemail_rate"] = hourly["voicemail"] / hourly["total"].clip(lower=1)
            hourly["no_answer_rate"] = hourly["no_answer"] / hourly["total"].clip(lower=1)
            hourly["weekday"] = 2.0
            hourly["month"] = float(datetime.now().month)

            feature_cols = [
                "hour", "weekday", "month", "contact_rate",
                "avg_duration", "voicemail_rate", "no_answer_rate",
            ]
            X = hourly[feature_cols].values
            y = hourly["contact_rate"].values

            self._scaler = StandardScaler()
            X_scaled = self._scaler.fit_transform(X)
            self._model.fit(X_scaled, y)
            self._is_trained = True

            self._model_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._model_path, "wb") as f:
                pickle.dump({"model": self._model, "scaler": self._scaler}, f)

            logger.info("Modelo ML reentrenado con %d slots horarios", len(hourly))

        except Exception:
            logger.exception("Retrain ML fallo")

    async def start_retraining_loop(self, interval_hours: float = 6.0) -> None:
        while True:
            await asyncio.sleep(interval_hours * 3600)
            await self.retrain()
