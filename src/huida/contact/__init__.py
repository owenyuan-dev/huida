"""联系表单 AI 分诊与通知。"""

from huida.contact.service import process_contact_request
from huida.contact.triage import ContactTriage, TriageResult

__all__ = ["ContactTriage", "TriageResult", "process_contact_request"]
