"""User-Agent parsing and bot detection utilities."""

from dataclasses import dataclass

from user_agents import parse as parse_ua

_BOT_TOKENS = (
    "bot",
    "crawler",
    "spider",
    "slurp",
    "bingpreview",
    "facebookexternalhit",
    "whatsapp",
    "telegrambot",
    "discordbot",
    "curl/",
    "wget/",
    "python-requests",
    "httpx",
    "headlesschrome",
)


@dataclass(frozen=True)
class ParsedUserAgent:
    device_type: str
    browser: str
    operating_system: str
    is_bot: bool


def parse_user_agent_header(user_agent: str | None) -> ParsedUserAgent:
    """Parse HTTP User-Agent string into normalized analytics dimensions."""
    if not user_agent or not user_agent.strip():
        return ParsedUserAgent(
            device_type="Unknown",
            browser="Unknown",
            operating_system="Unknown",
            is_bot=False,
        )

    lowered = user_agent.lower()
    ua = parse_ua(user_agent)
    is_bot = bool(ua.is_bot or any(token in lowered for token in _BOT_TOKENS))

    if ua.is_mobile:
        device_type = "Mobile"
    elif ua.is_tablet:
        device_type = "Tablet"
    elif ua.is_pc:
        device_type = "Desktop"
    else:
        device_type = "Unknown"

    browser = ua.browser.family or "Unknown"
    if browser == "Other":
        browser = "Unknown"

    operating_system = ua.os.family or "Unknown"
    if operating_system == "Other":
        operating_system = "Unknown"

    return ParsedUserAgent(
        device_type=device_type,
        browser=browser[:64],
        operating_system=operating_system[:64],
        is_bot=is_bot,
    )
