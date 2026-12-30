# 1. One application with separate modules

**Status:** accepted, stage 1

## Situation

Aasan will grow to eight parts, such as catalogue, booking and payment. We must decide how to divide them before there is much code. One person builds it, and nobody knows yet which part will need to grow first.

## Decision

We build one application, divided into modules. Each module owns its tables. Another module may use them only through the first module's code.

- `identity` and `catalogue` never import each other. `catalogue` says what it needs in a small interface, `OrganiserDirectory`, and `main.py` connects the two.
- Business rules never import FastAPI, SQLAlchemy or Redis.
- `lint-imports` checks both rules on every pull request.

## Other options

| Option | Why not now |
| --- | --- |
| A service for each part | Calls over a network can fail halfway, and one database transaction could no longer cover a change. We would pay that price before having the problem it solves |
| One application without modules | Quick to start, but the parts grow together, and splitting them later means a rewrite |

## What follows

- One transaction can cover a whole request, so there are no half-finished changes between modules.
- All parts are released together, and a crash in one stops them all.
- Stage 8 moves payment and notification into services of their own. If the borders hold, their business rules should not need to change. That is the test of this decision.
