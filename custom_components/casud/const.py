"""CASUD defaults, independent of any household."""
DOMAIN = "casud"
DEFAULT_OPTIONS = {
    "types": ["OM", "CS"],
    "reminders": True,
    "evening": "19:00:00",
    "morning": "07:30:00",
    "targets": [],
    "skip_completed": True,
    "ics_enabled": False,
    "ics_completion": False,
}
KINDS_EN = {"OM": "Green bin", "CS": "Yellow bin", "DV": "Garden waste", "EN": "Bulky waste"}
KINDS_FR = {"OM": "Poubelle verte", "CS": "Poubelle jaune", "DV": "Déchets végétaux", "EN": "Encombrants"}
def options(entry):
    return {**DEFAULT_OPTIONS, **entry.options}

