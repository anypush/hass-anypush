"""Config flow for anypush: one entry per channel."""

from typing import Any

import probatio

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import channel_id, parse_token
from .const import CONF_ADDRESS, CONF_TOKEN, DOMAIN

STEP_USER_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_NAME): TextSelector(),
        # The address is a secret, so the field is masked like a password.
        probatio.Required(CONF_ADDRESS): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)


class AnypushConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add an anypush channel.

    The address is only checked for shape; setup sends nothing to the channel.
    """

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a name and the channel address."""
        errors: dict[str, str] = {}

        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            token = parse_token(user_input[CONF_ADDRESS])
            if not name:
                errors[CONF_NAME] = "name_required"
            if token is None:
                errors[CONF_ADDRESS] = "invalid_address"
            if token is not None and not errors:
                # The unique ID is a hash: the token stays out of the registry.
                await self.async_set_unique_id(channel_id(token))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=name, data={CONF_TOKEN: token})

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_SCHEMA, user_input or {CONF_NAME: "anypush"}
            ),
            errors=errors,
        )
