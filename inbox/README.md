# Inbox

A drop zone for unorganized files and quick captures that need routing into the right module.

Drop anything here — a note, a downloaded doc, a screenshot, a "remember this" markdown file — and let an agent (e.g. via a `/process-inbox` skill) interpret the intent and propose where it belongs (a contact, a follow-up, a knowledge entry, a task).

## Conventions

- **Transient by design.** Items here are pending triage, not durable storage. Once routed, the original is moved or deleted.
- **No fixed format.** Free-form markdown is fine; the routing step reads intent dynamically.
- **Client task CRUD.** A markdown file describing a create/update/complete/defer action on a client task can be dropped here for an agent to interpret and propose follow-up writes.
