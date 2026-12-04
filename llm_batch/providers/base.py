"""Provider abstraction.

To support another AI provider, subclass :class:`BaseProvider`, implement the
abstract methods, and point ``LLM_BATCH_PROVIDER`` (or ``Job.provider``) at the
subclass's dotted path.
"""

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ProviderFileInfo:
    file_id: str
    filename: str
    purpose: str
    bytes: int = 0


@dataclass
class BatchInfo:
    batch_id: str
    status: str
    input_file_id: str = ""
    output_file_id: str = ""
    error: str = ""


@dataclass
class BatchResult:
    """One parsed line of a batch results file."""

    custom_id: str
    response: dict | None = None
    error: str = ""
    extra: dict = field(default_factory=dict)


class BaseProvider(ABC):
    """Interface every LLM provider must implement."""

    name = "base"

    @abstractmethod
    def upload_file(self, fileobj, filename, purpose="batch") -> ProviderFileInfo:
        """Upload a file to the provider's file library."""

    @abstractmethod
    def create_batch(self, input_file_id, metadata=None) -> BatchInfo:
        """Create a batch job from an uploaded input file."""

    @abstractmethod
    def get_batch(self, batch_id) -> BatchInfo:
        """Fetch the current status of a batch job."""

    @abstractmethod
    def download_file(self, file_id) -> bytes:
        """Download the raw contents of a file from the provider's library."""

    @abstractmethod
    def chat(self, model, messages, response_schema=None, **kwargs) -> dict:
        """Send a one-off chat request and return the parsed JSON response."""

    def parse_batch_results(self, content: bytes) -> list[BatchResult]:
        """Parse a batch results file (JSONL) into BatchResult objects."""
        results = []
        for line in content.decode("utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            results.append(self.parse_batch_result_line(line))
        return results

    def parse_batch_result_line(self, line: str) -> BatchResult:
        """Parse a single line of a batch results file. Providers may override."""
        data = json.loads(line)
        custom_id = data.get("custom_id", "")
        if "error" in data and data["error"]:
            return BatchResult(custom_id=custom_id, error=str(data["error"]))
        body = data.get("response", {}).get("body", {})
        content = body.get("choices", [{}])[0].get("message", {}).get("content", "")
        return BatchResult(
            custom_id=custom_id, response=json.loads(content), extra=data
        )
