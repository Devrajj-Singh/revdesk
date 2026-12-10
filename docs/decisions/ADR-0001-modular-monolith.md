# ADR-0001: Modular monolith with separately deployed web and API

- **Status:** Accepted baseline
- **Decision:** Use one FastAPI backend organized by business domain, with a separate Next.js frontend. Do not start with microservices.

## Context

The project is being built by an individual developer for a portfolio and early client credibility. The product needs multiple business modules but not independent scaling or deployment of each module at the start.

## Consequences

- Lower operational complexity and easier local development.
- Domain boundaries remain explicit in Python packages.
- Scale the API and worker separately if real usage justifies it.
- Avoid cross-service distributed transactions in early releases.
