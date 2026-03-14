# Code Patterns

<!-- Living document — auto-appended by /develop retrospectives. Keep under 50 lines per section. -->

## Code Anti-Patterns
- No `any` types — use `unknown` and narrow
- No default exports (except framework requirements)
- No mutation of shared state outside designated actions
- No secrets in source code
