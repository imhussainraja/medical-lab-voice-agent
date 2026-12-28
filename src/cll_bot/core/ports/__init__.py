"""Ports: the contracts every module talks through.

Each adapter implements one port and talks to other modules only through ports. To replace a
module (LiveKit, Postgres, RAG, Jev, STT, TTS, a business API, the conversation), write a new
adapter for the same port and switch it in config. Nothing else changes.
"""

from cll_bot.core.ports.business_api import BusinessApi
from cll_bot.core.ports.call_control import CallControl
from cll_bot.core.ports.call_feed import CallFeed
from cll_bot.core.ports.call_log import CallLog
from cll_bot.core.ports.conversation import Conversation
from cll_bot.core.ports.doctors import DoctorWriter
from cll_bot.core.ports.home_sampling import HomeSampling
from cll_bot.core.ports.knowledge import KnowledgeBase
from cll_bot.core.ports.lab_tests import LabTestWriter
from cll_bot.core.ports.patient_records import PatientAddressWriter, PatientWriter
from cll_bot.core.ports.patients import PatientLookup
from cll_bot.core.ports.requests import RequestStore
from cll_bot.core.ports.retriever import Retriever
from cll_bot.core.ports.sms import SmsSender
from cll_bot.core.ports.stt import SpeechToText
from cll_bot.core.ports.tts import TextToSpeech

__all__ = [
    "BusinessApi",
    "CallControl",
    "CallFeed",
    "CallLog",
    "Conversation",
    "DoctorWriter",
    "HomeSampling",
    "KnowledgeBase",
    "LabTestWriter",
    "PatientAddressWriter",
    "PatientLookup",
    "PatientWriter",
    "RequestStore",
    "Retriever",
    "SmsSender",
    "SpeechToText",
    "TextToSpeech",
]
