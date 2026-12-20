"""Conversation Relay TwiML. This is not a Say/Gather/Record menu."""

from __future__ import annotations

from xml.sax.saxutils import quoteattr

WELCOME = "Field desk. Name a demo lot and what you saw."
HINTS = "north demo,south demo,east demo,north field,south field,east field,weather,note,standing water,not,actually"


def conversation_relay_twiml(*, relay_url: str, action_url: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"<Connect action={quoteattr(action_url)}>"
        "<ConversationRelay "
        f"url={quoteattr(relay_url)} "
        f"welcomeGreeting={quoteattr(WELCOME)} "
        'interruptible="any" '
        'applicationReconnect="true" '
        'echoPromptFiltering="true" '
        'turnDetection="true" '
        'transcriptionLanguage="en-US" '
        'ttsLanguage="en-US" '
        f"hints={quoteattr(HINTS)} "
        "/>"
        "</Connect>"
        "</Response>"
    )


def hangup_twiml() -> str:
    return '<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>'
