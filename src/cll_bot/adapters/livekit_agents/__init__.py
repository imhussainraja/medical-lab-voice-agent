"""Conversation port run by LiveKit Agents: an LLM drives the call through an agent and its tools.

`cll/` builds a call's agent and state (CLL's home sampling and doctor appointment on the forms
design); `conversation.AgentConversation` runs it. Text in, text out: one AgentSession per call,
with no room, audio or speech models; the voice worker speaks the replies through the TTS port.
"""
