"""Constants for the V-ZUG integration."""

from datetime import timedelta

DOMAIN = "vzug"

CONF_BASE_URL = "base_url"

# options (see 'config_flow.OptionsFlowHandler')
CONF_STATE_INTERVAL = "update_interval_state_seconds"
CONF_CONFIG_INTERVAL = "update_interval_config_minutes"

DEFAULT_STATE_INTERVAL = timedelta(seconds=30)
DEFAULT_CONFIG_INTERVAL = timedelta(minutes=5)

MIN_STATE_INTERVAL_SECONDS = 10
MAX_STATE_INTERVAL_SECONDS = 300
MIN_CONFIG_INTERVAL_MINUTES = 1
MAX_CONFIG_INTERVAL_MINUTES = 60

# the update coordinator polls rarely while idle and speeds up during an
# ongoing firmware update so progress stays responsive
UPDATE_COORD_IDLE_INTERVAL = timedelta(hours=6)
UPDATE_COORD_ACTIVE_INTERVAL = timedelta(seconds=5)
