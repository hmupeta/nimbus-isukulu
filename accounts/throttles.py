from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class LoginThrottle(AnonRateThrottle):
    """Slows down password guessing: limited attempts per address (rate set by LOGIN_RATE, default 10/min)."""
    scope = "login"


class PayThrottle(UserRateThrottle):
    """Stops a stuck browser or a bad actor from firing off dozens of payment requests (PAY_RATE, default 10/min)."""
    scope = "pay"
