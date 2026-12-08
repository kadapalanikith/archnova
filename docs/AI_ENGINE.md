# AI Engine

Status: **Not started.** This document records the design constraints the
implementation must meet. Decision 2026-12-09 (ARCHITECTURE ADR-028): Phase 5
builds the provider interface and a scripted fake only. No real provider is
added until the evaluation below is done and a provider is chosen.

## Role of the LLM

| The LLM may | The LLM may not |
|---|---|
| Turn free-text requirements into structured fields (shown to the user to confirm) | Choose room coordinates or dimensions on its own authority |
| Translate a chat request into calls to operation tools | Replace or overwrite the design document |
| Explain designs, validation issues and Vastu results | Present Vastu as science or as a safety rule |
| Suggest alternatives, which the engine then validates | Skip validation or apply changes without user approval |

## Modification flow (Phase 8)

1. User message + compact design summary (ids, names, types, sizes, positions)
   go to the model with a fixed set of tools: `move_room`, `resize_room`,
   `add_room`, `remove_room`, `add_opening`, … matching the operation types.
2. Tool arguments are validated with Pydantic; references must name existing ids.
3. The geometry engine applies the operation to a copy and validates it.
4. The user sees a preview with a diff and any issues, then accepts or rejects.
5. Accepted operations create a new design version; undo reverts to the parent.

Ambiguous requests ("make it airier") are answered with a short list of concrete
proposed operations, never a silent rewrite.

## Provider layer

`backend/app/integrations/llm/` will expose one interface
(`complete(messages, tools, response_schema) -> result`) with one adapter per
provider. The provider and model are configuration (`ARCHNOVA_LLM_PROVIDER`,
`ARCHNOVA_LLM_MODEL`), and keys come only from the environment.

## Provider evaluation (to do before Phase 5)

Run the same evaluation set on each candidate (e.g. Gemini, OpenAI, Anthropic):
structured-output and tool-call reliability, accuracy on ~50 requirement and
modification prompts with expected operations, latency, cost per design session,
free-tier limits for development, and data-retention terms. Record the results here.

## Testing

Unit tests use a fake provider that returns scripted tool calls, so tests are
deterministic and free. A small, opt-in live test suite runs against the real
provider when a key is present.
