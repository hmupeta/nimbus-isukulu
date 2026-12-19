"""API speaks camelCase (what JavaScript expects); Python code stays snake_case."""
import re

from rest_framework.parsers import JSONParser
from rest_framework.renderers import JSONRenderer

_under = re.compile(r"_([a-z0-9])")
_hump = re.compile(r"([a-z0-9])([A-Z])")


def to_camel(s):
    return _under.sub(lambda m: m.group(1).upper(), s)


def to_snake(s):
    return _hump.sub(r"\1_\2", s).lower()


def convert(obj, fn):
    if isinstance(obj, dict):
        return {(fn(k) if isinstance(k, str) else k): convert(v, fn) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [convert(i, fn) for i in obj]
    return obj


class CamelCaseJSONRenderer(JSONRenderer):
    def render(self, data, accepted_media_type=None, renderer_context=None):
        return super().render(convert(data, to_camel), accepted_media_type, renderer_context)


class CamelCaseJSONParser(JSONParser):
    def parse(self, stream, media_type=None, parser_context=None):
        return convert(super().parse(stream, media_type, parser_context), to_snake)
