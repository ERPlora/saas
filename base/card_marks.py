"""The marks a schema puts on a datum for the card of the panel's assistant, in its ``json_schema_extra``. Plain data, so
any app's schemas import them; ``base.assistant_names`` reads them."""

from live.assistant import REFERS

#: A code said by the name the panel's screens give it (``base.assistant_names.NAMERS``).
BUSINESS_TYPE = "business_type"
COUNTRY = "country"
TIME_ZONE = "time_zone"
WEB_ADDRESS = "web_address"
#: A row whose id is no UUID, said as the read that listed it said it.
LISTED = "listed"

#: The mark of a datum the write needs and the card leaves out: it tells the person nothing they do not already read.
OFF_CARD = "off_card"


def said_as(kind: str) -> dict:
    """The mark of a datum the card says as ``kind``."""
    return {REFERS: {"kind": kind}}
