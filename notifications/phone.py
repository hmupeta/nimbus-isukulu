import re


def to_whatsapp_number(raw, country="260"):
    """Digits only, with country code, no plus sign (what WhatsApp expects). None if it cannot be a real number."""
    d = re.sub(r"\D", "", raw or "")
    if not d:
        return None
    if d.startswith("00"):
        d = d[2:]
    if d.startswith("0"):
        d = country + d[1:]
    elif d.startswith(country) and 11 <= len(d) <= 15:
        pass
    elif len(d) == 9 and d[0] in "79":          # local number typed without its leading 0
        d = country + d
    return d if 10 <= len(d) <= 15 else None
