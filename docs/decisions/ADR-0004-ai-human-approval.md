# ADR-0004: AI features are advisory and human-approved

- **Status:** Accepted baseline
- **Decision:** AI can summarize a lead and draft a follow-up, but cannot send communications or mutate important CRM records without explicit user action.

## Context

The AI feature must provide value while controlling hallucination, prompt injection, and unwanted external side effects.

## Consequences

- AI context includes only records the user is authorized to access.
- Prompts treat CRM content as untrusted data.
- Outputs use structured schemas and are shown as suggestions.
- The product remains usable when the model provider is unavailable.
