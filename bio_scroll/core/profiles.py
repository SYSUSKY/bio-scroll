"""Experiment profile resolution."""
from __future__ import annotations


def resolve_profile(profiles: dict, type_name: str) -> tuple[str, dict]:
    """Resolve an experiment type or alias to a profile key and profile."""
    if not type_name.strip():
        return "default", profiles.get("default", {})
    if type_name in profiles:
        return type_name, profiles[type_name]
    low = type_name.strip().lower()
    for key, prof in profiles.items():
        if key.lower() == low:
            return key, prof
        for alias in prof.get("aliases", []):
            if alias.lower() == low:
                return key, prof
    for key, prof in profiles.items():
        if key != "default" and (key in type_name or type_name in key):
            return key, prof
    return "default", profiles.get("default", {"sections": []})
