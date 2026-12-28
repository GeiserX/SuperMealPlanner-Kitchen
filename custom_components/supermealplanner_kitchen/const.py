"""Constants for SuperMealPlanner Kitchen."""

DOMAIN = "supermealplanner_kitchen"
CONF_CODE = "code"
PANEL_ELEMENT = "supermealplanner-kitchen-panel"
PANEL_PATH = "supermealplanner-kitchen"


def signal_state(entry_id: str) -> str:
    """The dispatcher signal with an entry's new state. It outlives a reload of the entry."""
    return f"{DOMAIN}_state_{entry_id}"
