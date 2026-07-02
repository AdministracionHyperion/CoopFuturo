"""Numero de telefono validado E.164. Soporta Colombia (+57) y NANP (+1)."""

from __future__ import annotations

import re
from dataclasses import dataclass


_E164_PATTERN = re.compile(r"^\+[1-9]\d{1,14}$")


@dataclass(frozen=True, slots=True)
class PhoneNumber:
    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip()
        if not normalized.startswith("+"):
            normalized = f"+{normalized}"
        if not _E164_PATTERN.match(normalized):
            raise ValueError(f"Numero E.164 invalido: {self.value}")
        object.__setattr__(self, "value", normalized)

    @property
    def country_code(self) -> str:
        """Codigo de pais: '57' para Colombia, '1' para NANP."""
        if self.value.startswith("+1"):
            return "1"
        if self.value.startswith("+57"):
            return "57"
        end = 2
        for i in range(2, min(5, len(self.value))):
            if self.value[i].isdigit():
                end = i + 1
            else:
                break
        return self.value[1:end]

    @property
    def is_colombian(self) -> bool:
        return self.value.startswith("+57")

    @property
    def area_code(self) -> str:
        """Area code: para NANP (+1) o indicativo Colombia (+57)."""
        if self.value.startswith("+1") and len(self.value) >= 5:
            return self.value[2:5]
        if self.value.startswith("+57") and len(self.value) >= 5:
            return self.value[3:5]
        return ""

    @property
    def is_mobile_co(self) -> bool:
        """Verifica si es un celular colombiano (3XX)."""
        if not self.is_colombian or len(self.value) < 6:
            return False
        return self.value[3] == "3"

    def __str__(self) -> str:
        return self.value

    def __eq__(self, other: object) -> bool:
        if isinstance(other, PhoneNumber):
            return self.value == other.value
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.value)
