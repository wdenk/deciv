"""Regionsprofil: welche Module und Quellen der aktuellen Karte aktiv sind.

Gerüst aus P1 (Entwurf §6.1, Übersicht §5.1); P2a ergänzt die übrigen Felder.
Das Profil wird über die Umgebungsvariable EUCIV_PROFILE gewählt (Standard "de").
Abgeschaltete Module und Quellen werden von der Discovery übersprungen,
bevor sie importiert werden, und nicht gelöscht.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

ENV = "EUCIV_PROFILE"


@dataclass(frozen=True)
class Profile:
    id: str
    disabled: tuple[str, ...]
    disabled_sources: tuple[str, ...]


DE = Profile(
    id="de",
    disabled=("cityView", "advisors", "citizens", "districts", "military", "trade", "disasters", "wonders"),
    disabled_sources=(
        "acs", "bea_gdp", "bls_qcew", "cbsa_delineation", "cdc_places", "census_boundaries",
        "census_gazetteer", "dmdc", "eia_860m", "eia_coal", "eia_shale_plays", "faf5", "ipeds",
        "mirta", "msha_mines", "nlcd", "noaa_billion", "nps", "nps_visits", "nrhp_nhl", "nsf_herd",
        "oldcc", "openfema", "pep", "transport_hubs", "usrc_2020",
    ),
)

PROFILES: dict[str, Profile] = {"de": DE}


def get(profile_id: str | None = None) -> Profile:
    """Profil nach id; None liest EUCIV_PROFILE (Standard "de"). Unbekannt: ValueError."""
    pid = os.environ.get(ENV, "de") if profile_id is None else profile_id
    try:
        return PROFILES[pid]
    except KeyError:
        raise ValueError(f"unbekanntes Profil {pid!r} (bekannt: {', '.join(sorted(PROFILES))})") from None


def is_disabled(name: str) -> bool:
    return name in get().disabled


def is_disabled_source(name: str) -> bool:
    return name in get().disabled_sources
