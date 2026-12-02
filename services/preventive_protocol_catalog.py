"""Consultas del catálogo preventivo opcional de cada instalación."""
import unicodedata

try:
    from services._institutional_preventive_protocol_catalog import _ALIASES, _SECTIONS, _SERVICES
except ModuleNotFoundError as exc:
    if exc.name != "services._institutional_preventive_protocol_catalog":
        raise
    _ALIASES, _SECTIONS, _SERVICES = {}, {}, {}


def normalize(value: str) -> str:
    return " ".join("".join(
        c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c)
    ).split())


def protocol_for_service(name: str) -> str | None:
    number = _SERVICES.get(normalize(name))
    return f"PT-GBIO-{number}" if number else None


def documented_equipment(name: str) -> list[str]:
    protocol = protocol_for_service(name)
    sections = _SECTIONS.get(protocol[-2:]) if protocol else None
    return sections.split("|") if sections else []


def canonical_type(value: str) -> str:
    key = normalize(value)
    return _ALIASES.get(key, key)


def documented_type(name: str, service_name: str) -> bool:
    return canonical_type(name) in {canonical_type(item) for item in documented_equipment(service_name)}


def protocol_for_equipment_type(equipment_type_name: str, service_name: str) -> str | None:
    return protocol_for_service(service_name) if documented_type(equipment_type_name, service_name) else None
