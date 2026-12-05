"""Small Infrai queue client and a legal-tech worker decision."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


class InfraiQueue:
    """A tiny, explicit-method REST client for the queue calls used here."""

    def __init__(self, key: str | None = None, base_url: str = "https://api.infrai.cc") -> None:
        self.key = key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        raw = json.dumps(body).encode() if body is not None else None
        request = Request(
            f"{self.base_url}{path}",
            data=raw,
            method=method,
            headers={
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
            },
        )
        for attempt in range(4):
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    envelope = json.loads(response.read())
            except HTTPError as response:
                status = response.code
                envelope = json.loads(response.read())
            except URLError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
                continue

            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status == 429:
                retry_after = response.headers.get("Retry-After") if hasattr(response, "headers") else None
                time.sleep(float(retry_after) if retry_after else 2**attempt)
                continue
            if status >= 500:
                if attempt == 3:
                    raise InfraiError("SERVER_RESPONSE", envelope, status)
                time.sleep(2**attempt)
                continue
            return envelope.get("data") or {}
        raise InfraiError("RETRY_LIMIT", {}, 429)

    def create_queue(self, name: str, dead_letter_queue: str | None = None, max_retries: int = 3) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name, "max_retries": max_retries}
        if dead_letter_queue is not None:
            body["dead_letter_queue"] = dead_letter_queue
        return self._request("POST", "/v1/queue/create", body)

    def delete_queue(self, name: str) -> dict[str, Any]:
        return self._request("DELETE", f"/v1/queue/delete/{name}")

    def publish(self, queue: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/v1/queue/publish", {"queue": queue, "payload": payload})

    def consume(self, queue: str, max_messages: int = 1, visibility_timeout: int = 30) -> dict[str, Any]:
        return self._request("POST", "/v1/queue/consume", {
            "queue": queue,
            "max_messages": max_messages,
            "visibility_timeout": visibility_timeout,
        })

    def ack(self, queue: str, message_id: str) -> dict[str, Any]:
        return self._request("POST", "/v1/queue/ack", {"queue": queue, "message_id": message_id})

    def nack(self, queue: str, message_id: str) -> dict[str, Any]:
        return self._request("POST", "/v1/queue/nack", {"queue": queue, "message_id": message_id})


@dataclass(frozen=True)
class MatterIntake:
    matter_id: str
    client_name: str
    signed_document_url: str
    deadline: str


@dataclass(frozen=True)
class WorkerDecision:
    matter_id: str
    actions: tuple[str, ...]


def decide_matter_work(item: MatterIntake) -> WorkerDecision:
    """Turn one intake into the three observable legal-tech follow-up actions."""
    return WorkerDecision(
        matter_id=item.matter_id,
        actions=(
            "matter_intake_recorded",
            "signed_document_delivery_requested",
            f"deadline_follow_up_scheduled:{item.deadline}",
        ),
    )


def run_once(client: InfraiQueue, queue: str) -> WorkerDecision | None:
    # queue.consume is the Infrai capability used for the worker intake.
    messages = client.consume(queue, max_messages=1, visibility_timeout=30).get("messages", [])
    if not messages:
        return None
    message = messages[0]
    item = MatterIntake(**message["payload"])
    decision = decide_matter_work(item)
    client.ack(queue, message["message_id"])
    return decision


if __name__ == "__main__":
    client = InfraiQueue()
    suffix = uuid.uuid4().hex[:12]
    queue = f"legal-matter-intake-{suffix}"
    dead_letter_queue = f"legal-matter-intake-dlq-{suffix}"
    created: list[str] = []
    try:
        client.create_queue(dead_letter_queue)
        created.append(dead_letter_queue)
        client.create_queue(queue, dead_letter_queue=dead_letter_queue, max_retries=3)
        created.append(queue)
        client.publish(queue, {"matter_id": f"demo-{suffix}", "client_name": "Aster Legal",
                               "signed_document_url": "https://docs.example/signed/demo",
                               "deadline": "2026-11-05"})
        decision = run_once(client, queue)
        print(decision)
    finally:
        for name in reversed(created):
            client.delete_queue(name)
