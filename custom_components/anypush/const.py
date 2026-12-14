"""Constants for the anypush integration."""

import re
from typing import Final

DOMAIN: Final = "anypush"
VERSION: Final = "0.2.0"
USER_AGENT: Final = f"anypush-hass/{VERSION}"

# A channel address is https://anypush.app/h/<token>. The token is the secret.
CHANNEL_BASE_URL: Final = "https://anypush.app/h/"
TOKEN_PATTERN: Final = "[a-z2-7]{24,52}"
TOKEN_RE: Final = re.compile(TOKEN_PATTERN)
ADDRESS_RE: Final = re.compile(
    rf"(?i:https://anypush\.app)/h/(?P<token>{TOKEN_PATTERN})/?"
)

CONF_ADDRESS: Final = "address"
CONF_TOKEN: Final = "token"

PRIORITIES: Final = ("low", "normal", "high")
MAX_MESSAGE_LENGTH: Final = 4096
MAX_TITLE_LENGTH: Final = 256
MIN_CHOICES: Final = 2
MAX_CHOICES: Final = 8
MAX_CHOICE_LENGTH: Final = 32
MAX_WAIT: Final = 900
MIN_STATUS: Final = 0
MAX_STATUS: Final = 255
