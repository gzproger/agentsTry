# Copilot Python Generation Guidelines

## Core Principles
- Strongly typed (use type hints everywhere; no implicit dynamic patterns unless unavoidable).
- camelCase for functions, variables, module-level helpers; PascalCase for classes; UPPER_SNAKE_CASE for constants.
- Modular: small focused functions, cohesive modules, no large monolithic scripts.
- Favor clarity and maintainability over brevity or “cleverness”.
- No hacky tricks or meta-programming unless explicitly justified.

## File & Module Structure
- One clear responsibility per module.
- Public API at top; internal helpers prefixed with a single leading underscore if needed.
- Avoid side effects at import time (guard runtime code with `if __name__ == "__main__":`).
- Prefer dependency injection over hardcoded globals.

## Typing Standards
- Always import: `from __future__ import annotations` (if Python <3.13 context requires forward refs).
- Use precise types: `list[str]` over `List[Any]`.
- Avoid `Any` unless absolutely necessary; justify in a comment.
- Use `TypedDict`, `Protocol`, `Enum`, `dataclass(slots=True)` where semantically helpful.
- Functions must have return type annotations (use `None` explicitly).
- Use `Final` for constants, `Literal` for constrained values, `NotRequired` in TypedDict where appropriate.

## Function & Class Design
- Keep functions <= ~40 lines; refactor earlier if complexity grows.
- Prefer pure functions; isolate I/O (filesystem, network, subprocess) behind clear adapters.
- Provide docstrings (Google or reST style) describing purpose, parameters, returns, raises, side effects.
- Use early returns to reduce nesting.
- No deep nesting (>3 levels); extract helpers.

## Naming
- Descriptive > short: `validateUserInput()` not `valInput()`.
- Booleans start with `is`, `has`, `should`, `can`.
- Async functions end with an action verb if it clarifies behavior (e.g., `fetchUserData()`).

## Error Handling & Logging
- Raise specific exceptions; create custom exceptions when domain-specific.
- No bare `except:`; catch the narrowest meaningful exception.
- Use logging (`logging.getLogger(__name__)`), not print, for operational messages.
- Propagate or wrap exceptions with context (`raise X from e`).

## Comments & Docs
- Explain “why”, not “what” (code already shows what).
- Inline comments only when intent is non-obvious.
- Keep TODOs actionable with owner or context: `# TODO(jd): add retry with backoff`.

## Testing Orientation
- Design for testability: no hardwired paths, random seeds, or network endpoints.
- Separate pure logic (unit-testable) from integration boundaries.

## Performance & Safety
- Do not prematurely micro-optimize; prefer clarity first.
- Avoid global mutable state.
- No reflection hacks (`inspect`, `sys._getframe`) unless required and documented.

## Prohibited / Discouraged Patterns
- No wildcard imports (`from x import *`).
- No dynamic `exec` / `eval`.
- No monkey-patching in production code.
- No multi-statement lambdas or comprehension abuse (readability first).
- No implicit mutation of passed-in collections without documenting it.
- No silent exception swallowing.
- Avoid returning heterogeneous tuple shapes; prefer typed dataclasses.

## Async / Concurrency
- Use `async` where I/O bound; keep CPU-bound work off event loop (delegate to executors).
- Always `await` tasks; no orphaned background tasks unless explicitly managed.
- Use `asyncio.create_task()` only with lifecycle tracking.

## Configuration & Constants
- Centralize configuration; avoid scattering literals (“magic numbers/strings”).
- Use environment variables via a config layer if needed; validate on load.

## Dependency Hygiene
- Standard library preferred where feasible.
- Justify external libraries in a top-of-file comment block if added.

## Output Requirements for Code Generation
When generating Python code:
1. Provide full type hints.
2. Use camelCase naming conventions as defined.
3. Include a module docstring and docstrings for all public functions/classes.
4. No extraneous cleverness (one-liners, dense comprehensions).
5. Provide minimal, readable imports (sorted, no unused).
6. Include a brief usage example in a comment where helpful.

## Example Skeleton

```python
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol, Iterable

logger = logging.getLogger(__name__)

class DataSource(Protocol):
    def fetchItems(self) -> list[str]: ...

@dataclass(slots=True)
class ProcessResult:
    processedItems: list[str]
    skippedCount: int

def processItems(source: DataSource) -> ProcessResult:
    """
    Process items from the given source.

    Args:
        source: Provider implementing DataSource protocol.

    Returns:
        ProcessResult: Result with processed items and skip count.
    """
    raw = source.fetchItems()
    processed: list[str] = []
    skipped = 0
    for item in raw:
        if not item:
            skipped += 1
            continue
        processed.append(item.strip())
    return ProcessResult(processedItems=processed, skippedCount=skipped)

def main() -> None:
    # Example placeholder; real implementation would inject a concrete source.
    pass

if __name__ == "__main__":
    main()
```

## Final Rule
If any requirement conflicts with clarity, choose clarity and explain briefly in a comment.
