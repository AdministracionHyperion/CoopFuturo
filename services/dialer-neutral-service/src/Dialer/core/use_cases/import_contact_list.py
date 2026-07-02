"""Use case: import contact list from Excel/CSV into the campaign."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import phonenumbers


@dataclass
class Contact:
    id: int
    phone: str
    phone_e164: str
    campaign_id: str = ""
    first_name: str = ""
    last_name: str = ""
    timezone: str = ""
    state: str = ""
    dynamic_vars: dict[str, Any] | None = None
    status: str = "pending"
    attempts: int = 0


class ImportContactListUseCase:
    def __init__(self, contact_repo: Any = None):
        self._repo = contact_repo

    def parse_file(self, file_path: str | Path, campaign_id: str) -> list[Contact]:
        path = Path(file_path)
        suffix = path.suffix.lower()
        if suffix in (".xlsx", ".xls"):
            return self._parse_excel(path, campaign_id)
        elif suffix == ".csv":
            return self._parse_csv(path, campaign_id)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

    def _parse_excel(self, path: Path, campaign_id: str) -> list[Contact]:
        import openpyxl

        wb = openpyxl.load_workbook(str(path), read_only=True)
        ws = wb.active
        contacts: list[Contact] = []
        headers: list[str] = []

        for idx, row in enumerate(ws.iter_rows(values_only=True)):
            if idx == 0:
                headers = [str(h).strip().lower() for h in row if h]
                continue
            row_dict = dict(zip(headers, row))
            contact = self._row_to_contact(row_dict, idx, campaign_id)
            if contact:
                contacts.append(contact)

        wb.close()
        return contacts

    def _parse_csv(self, path: Path, campaign_id: str) -> list[Contact]:
        import csv

        contacts: list[Contact] = []
        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, start=1):
                row_lower = {k.strip().lower(): v for k, v in row.items()}
                contact = self._row_to_contact(row_lower, idx, campaign_id)
                if contact:
                    contacts.append(contact)
        return contacts

    def _row_to_contact(
        self,
        row: dict[str, Any],
        idx: int,
        campaign_id: str = "",
    ) -> Contact | None:
        phone_raw = str(
            row.get("phone") or row.get("telefono") or row.get("number") or ""
        ).strip()
        if not phone_raw:
            return None

        phone_e164 = self._normalize_phone(phone_raw)
        if not phone_e164:
            return None

        dynamic_keys = {
            k: str(v)
            for k, v in row.items()
            if k not in ("phone", "telefono", "number", "first_name", "last_name", "nombre", "apellido")
            and v
        }

        return Contact(
            id=idx,
            campaign_id=campaign_id,
            phone=phone_raw,
            phone_e164=phone_e164,
            first_name=str(row.get("first_name") or row.get("nombre") or ""),
            last_name=str(row.get("last_name") or row.get("apellido") or ""),
            dynamic_vars=dynamic_keys or None,
        )

    @staticmethod
    def _normalize_phone(raw: str, default_region: str = "CO") -> str | None:
        try:
            parsed = phonenumbers.parse(raw, default_region)
            if phonenumbers.is_valid_number(parsed):
                return phonenumbers.format_number(
                    parsed, phonenumbers.PhoneNumberFormat.E164
                )
        except phonenumbers.NumberParseException:
            pass
        return None

    async def save_contacts(self, contacts: list[Contact], campaign_id: str) -> int:
        if self._repo is None:
            return len(contacts)
        return await self._repo.bulk_insert(contacts, campaign_id)
