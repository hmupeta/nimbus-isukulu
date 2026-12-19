"""The only file that talks to WhatsApp. To use another provider later, replace send_template()."""
import json
import os
import urllib.error
import urllib.request


class ProviderError(Exception):
    def __init__(self, message, permanent):
        super().__init__(message)
        self.permanent = permanent  # True: retrying cannot help (bad number, template not approved, bad token)


def api_base():
    return os.environ.get("WHATSAPP_API_BASE", "https://graph.facebook.com/v21.0").rstrip("/")


def send_template(phone_number_id, access_token, to, template, language, params):
    """Send one pre-approved template message. Returns WhatsApp's message id."""
    body = {"messaging_product": "whatsapp", "to": to, "type": "template",
            "template": {"name": template, "language": {"code": language},
                         "components": [{"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}]}}
    req = urllib.request.Request(f"{api_base()}/{phone_number_id}/messages", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())["messages"][0]["id"]
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read())["error"]
            msg = f"{err.get('code', e.code)}: {err.get('message', 'error')}"
        except Exception:
            msg = f"HTTP {e.code}"
        if e.code == 401:
            msg += " (the access token is invalid or has expired: enter a new one in WhatsApp setup)"
        raise ProviderError(msg[:290], permanent=400 <= e.code < 500 and e.code not in (408, 429))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ProviderError(f"Could not reach WhatsApp: {e}"[:290], permanent=False)
    except (KeyError, IndexError, ValueError):
        raise ProviderError("WhatsApp gave an unexpected reply.", permanent=False)
