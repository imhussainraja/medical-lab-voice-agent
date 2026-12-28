"""Errors shared by all ports. Adapters raise these so callers never depend on vendor exceptions."""


class EndpointError(Exception):
    """An external endpoint (STT, TTS, intent model, business API) failed, timed out or broke its protocol."""
