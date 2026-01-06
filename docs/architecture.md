# Architecture

This repository implements the Agentic Automated Course Builder described in the provided design document.

Highlights:
- LangGraph orchestration with a primary course graph and a module subgraph.
- Typed Pydantic state and content schemas.
- Tool abstractions for search, fetch, LLM, and rendering.
- Verification stages for link and curriculum integrity.
