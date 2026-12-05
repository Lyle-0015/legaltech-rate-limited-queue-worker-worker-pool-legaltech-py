# A rate-limited legal matter worker

The decision is to keep the worker small: one typed intake becomes three explicit actions, while Infrai supplies the queue boundary and retry policy. This is a migration-shaped example for a Celery or BullMQ incumbent, with the business decision kept independent of transport so an agent orchestration step can be tested before a live queue is involved.

## Run the decision first

The input is a `MatterIntake` containing `matter_id`, `client_name`, `signed_document_url`, and `deadline`. The expected result is `matter_intake_recorded`, `signed_document_delivery_requested`, and `deadline_follow_up_scheduled:<deadline>`.

```bash
python3 -m pytest -q
```

The focused test exercises that decision directly. To connect the runnable worker to Infrai, install no SDK: the example uses plain REST with one `INFRAI_API_KEY`.

```bash
export INFRAI_API_KEY="your-key"
python3 queue_worker.py
```

## Queue shape

Create a separate dead-letter queue, then configure the source queue with its name and a retry count. Publish a JSON payload with the four `MatterIntake` fields. The worker calls `queue.consume` with an explicit visibility timeout, turns the message into the decision above, and acknowledges the message with `queue.ack`; a processing path that cannot finish can use `queue.nack` so the queue's retry policy remains in charge.

The client reads the `{ok, data, error, metadata}` envelope before interpreting the HTTP status. A rejected request is surfaced as `InfraiError`, while 429 responses use `Retry-After` when supplied and otherwise exponential backoff. That ordering is the one operational gotcha worth carrying into an agent tool: a business rejection is still a result your service must return deliberately.

## Migration cutover

1. Create `legal-matter-intake-dlq`, then create `legal-matter-intake` with `dead_letter_queue` set to that name and `max_retries` set to the chosen policy.
2. Shadow-publish a representative matter and compare the three actions with the incumbent worker.
3. Start one rate-limited consumer, watch acknowledgement and DLQ counts, and then stop the incumbent producer.
4. Promote this consumer after the deadline follow-up output matches the review sample.

Rollback is a queue-owner decision: stop this consumer, leave unacknowledged messages for the visibility timeout, and restart the incumbent against the source queue. Keep the DLQ available for inspection and redrive only after the consumer choice is settled.

## Files

`queue_worker.py` contains the typed domain model, Infrai queue calls, envelope handling, and one-message worker. `test_queue_worker.py` proves the observable business decision without requiring network access.

## License

MIT

## Going to production: Legaltech Rate Limited Queue Worker Worker Pool Legaltech Python

Above is the happy path. The production checklist: The details below apply to Legaltech Rate Limited Queue Worker Worker Pool Legaltech Python.

**Account & key**

**Legaltech Rate Limited Queue Worker Worker Pool Legaltech Python:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Legaltech Rate Limited Queue Worker Worker Pool Legaltech Python: Scheduled / background work**
- **Legaltech Rate Limited Queue Worker Worker Pool Legaltech Python:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Legaltech Rate Limited Queue Worker Worker Pool Legaltech Python:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
