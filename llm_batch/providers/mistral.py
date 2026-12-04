"""Mistral provider, implemented with the official ``mistralai`` SDK."""

import json
import logging

try:  # mistralai < 3 exposes Mistral at the top level
    from mistralai import Mistral
except ImportError:  # mistralai >= 3
    from mistralai.client import Mistral

from .. import conf
from .base import BaseProvider, BatchInfo, ProviderFileInfo

logger = logging.getLogger(__name__)


class MistralProvider(BaseProvider):
    name = "mistral"

    def __init__(self, api_key=None, client=None):
        self.api_key = api_key or conf.get_setting("LLM_BATCH_MISTRAL_API_KEY")
        # ``client`` is injectable to keep tests free of network access.
        self.client = client or Mistral(api_key=self.api_key)

    def upload_file(self, fileobj, filename, purpose="batch") -> ProviderFileInfo:
        if hasattr(fileobj, "seek"):
            fileobj.seek(0)
        uploaded = self.client.files.upload(
            file={"file_name": filename, "content": fileobj},
            purpose=purpose,
        )
        return ProviderFileInfo(
            file_id=uploaded.id,
            filename=uploaded.filename,
            purpose=uploaded.purpose,
            bytes=getattr(uploaded, "size_bytes", 0) or 0,
        )

    def create_batch(self, input_file_id, metadata=None) -> BatchInfo:
        job = self.client.batch.jobs.create(
            input_files=[input_file_id],
            endpoint=conf.get_setting("LLM_BATCH_BATCH_ENDPOINT"),
            metadata=metadata or {},
        )
        return self._to_batch_info(job)

    def get_batch(self, batch_id) -> BatchInfo:
        return self._to_batch_info(self.client.batch.jobs.get(batch_id=batch_id))

    def download_file(self, file_id) -> bytes:
        downloaded = self.client.files.download(file_id=file_id)
        return downloaded.read()

    def chat(self, model, messages, response_schema=None, **kwargs) -> dict:
        request = {"model": model, "messages": messages, **kwargs}
        if response_schema is not None:
            request["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "response",
                    "schema": response_schema,
                    "strict": True,
                },
            }
        completion = self.client.chat.complete(**request)
        content = completion.choices[0].message.content
        if isinstance(content, list):  # content-part responses
            content = "".join(
                part.text for part in content if getattr(part, "type", None) == "text"
            )
        return json.loads(content)

    @staticmethod
    def _to_batch_info(job) -> BatchInfo:
        status = str(getattr(job, "status", "")).upper()
        if status == "SUCCEEDED":
            status = "COMPLETED"
        return BatchInfo(
            batch_id=job.id,
            status=status,
            input_file_id=str(getattr(job, "input_file_id", "") or ""),
            output_file_id=str(getattr(job, "output_file_id", "") or ""),
            error=str(getattr(job, "error", "") or ""),
        )
