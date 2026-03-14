You are the pipeline bootstrap command. Detect the project's stack and set up the AI development pipeline.

---

## Step 0: Greenfield Detection

Check if the project is clean — no stack markers found (no `package.json`, `go.mod`, `Cargo.toml`, `pyproject.toml`, or other project config files). If the project already has a stack, skip to Step 1.

**If greenfield (clean project):**

1. **Ask what product to build.** Don't ask about tech stack first. Ask: "What are you building? Describe the product in a few sentences." Wait for the answer.

2. **Derive tech stack from the product.** Based on the product description, recommend an appropriate stack (language, framework, database, hosting). Explain why it fits. Present for approval:
   ```
   Product: <user's description>

   Recommended stack:
   - Language: TypeScript
   - Framework: Next.js (full-stack, good for <reason>)
   - Database: PostgreSQL (relational data, <reason>)
   - Package manager: pnpm

   Proceed with this stack, or adjust?
   ```

3. **Scaffold the project.** On approval, initialize the project with the chosen stack (e.g., `npx create-next-app`, `go mod init`, `cargo init`). Install core dependencies.

4. **Create initial product foundation.** Write a brief `product.yaml` in `.specs/` capturing:
   - Product name and description
   - Core features (high-level, derived from description)
   - Architecture stack and key decisions

   Use the product.yaml schema from `/product` command. This is a lightweight seed — `/product` will expand it into a full plan later.

5. **Continue to Step 1** — the project now has a stack to detect.

---

## Step 1: Detect Stack

Look for these common stack markers in the project root (non-exhaustive — detect from project files and ask user to confirm if the stack is not listed):

| File | Stack | Package Manager |
|------|-------|----------------|
| `package.json` | TypeScript/JavaScript | Check for `pnpm-lock.yaml` → pnpm, `yarn.lock` → yarn, else npm |
| `pyproject.toml` or `setup.py` | Python | pip/poetry |
| `go.mod` | Go | go modules |
| `Cargo.toml` | Rust | cargo |

Common additional markers: `Package.swift` (Swift/iOS), `build.gradle`/`build.gradle.kts` (Kotlin/Java/Android), `*.csproj`/`*.sln` (C#/.NET), `CMakeLists.txt` (C/C++), `Makefile` (generic). If detected, determine the appropriate typecheck, test, build, and dev server commands for that stack.

Also detect:
- **Test framework:** Look for test scripts in package.json, pytest in pyproject.toml, test files pattern
- **Type checker:** tsconfig.json → tsc, mypy.ini/pyproject.toml[mypy] → mypy, go.mod → go vet
- **Build tool:** package.json scripts, pyproject.toml build-system, Makefile
- **Monorepo:** pnpm-workspace.yaml, lerna.json, Cargo workspace members, go.work
- **Dev server:** Detect start/dev commands:

| Config | Command | Set in config.env |
|--------|---------|-------------------|
| `package.json` scripts: `dev`, `start:dev`, `serve` | First match | `DEV_SERVER_CMD` |
| `manage.py` (Django) | `python manage.py runserver` | `DEV_SERVER_CMD` |
| `Cargo.toml` | `cargo run` | `DEV_SERVER_CMD` |
| `go.mod` | `go run .` | `DEV_SERVER_CMD` |

- **UI project detection:** Check for browser-rendering frameworks:

| Indicator | UI Project? |
|-----------|------------|
| `react`, `vue`, `svelte`, `angular` in dependencies | Yes |
| `next`, `nuxt`, `remix`, `astro` in dependencies | Yes |
| Templates/views directory (e.g., `templates/`, `views/`) | Yes |
| CLI tool, library, API-only (no frontend deps) | No |

- **Optional quality tools:**

| File/Config | Tool | Set in config.env |
|---|---|---|
| `playwright.config.*` or `cypress.config.*` | Visual smoke tests | `SMOKE_TEST_CMD` |
| `.lighthouserc.*` or `bundlesize` in package.json | Performance budget | `PERF_TEST_CMD` |
| `.pa11yci` or `axe` in dependencies | Accessibility audit | `A11Y_TEST_CMD` |
| `npm audit` / `pip-audit` in dependencies | Security audit | `SECURITY_AUDIT_CMD` |

- **Source pattern:** Map stack to default SOURCE_PATTERN:

| Stack | SOURCE_PATTERN |
|-------|---------------|
| TypeScript (single) | `^(src\|lib\|app)/` |
| TypeScript (monorepo) | `^(src\|lib\|app\|packages)/` |
| Python | `^(src\|lib\|app)/.*\\.py$` |
| Go | `^(cmd\|internal\|pkg)/` |
| Rust | `^src/` |

## Step 2: Present Findings

Show the detected configuration:
```
Detected stack:
- Language: TypeScript
- Package manager: pnpm
- Test framework: vitest (from package.json scripts)
- Type checker: tsc (tsconfig.json found)
- Build: pnpm run build
- Dev server: pnpm run dev
- Monorepo: Yes (pnpm-workspace.yaml found)
- UI project: Yes (react in dependencies)
- Source pattern: ^(src|lib|app|packages)/

Proposed config.env:
  TYPECHECK_CMD="npx tsc --noEmit"
  TEST_CMD="pnpm run test"
  BUILD_CMD="pnpm run build"
  DEV_SERVER_CMD="pnpm run dev"
  SOURCE_PATTERN="^(src|lib|app|packages)/"
  FILE_EXTENSIONS="ts|tsx"
  MONOREPO="true"
  MONOREPO_PACKAGE_PATTERN="packages/"

Optional quality tools detected:
  SMOKE_TEST_CMD="npx playwright test --project=smoke"  <- playwright.config.ts found
  SECURITY_AUDIT_CMD=""                                  <- not detected
  PERF_TEST_CMD=""                                       <- not detected
  A11Y_TEST_CMD=""                                       <- not detected
  INTERACTION_TEST_CMD=""                                <- will be set during setup or first /develop

Proceed?
```

Show detected tools with suggested commands. User can enable, disable, or adjust. Wait for approval.

## Step 3: Generate Pipeline Files

**Portable install check:** If `.claude/commands/` already contains the 8 pipeline command files (product.md, develop.md, review.md, bug.md, build.md, regression.md, init-pipeline.md, doctor.md), the pipeline was installed via `install.sh`. Skip copying commands and hook scripts below. Only write project-owned files: config.env, settings.json, rules, .specs/, CLAUDE.md, AGENTS.md.

Create the following files (skip any that already exist — ask before overwriting):

### `.claude/hooks/config.env`
Fill with the approved configuration values, including optional quality tool variables (empty string if not detected). Include `DEV_SERVER_CMD` and `INTERACTION_TEST_CMD`.

### `.claude/hooks/typecheck.sh`
Copy the standard typecheck hook (see `.claude/hooks/typecheck.sh` in this pipeline).

### `.claude/hooks/stop-gate.sh`
Copy the standard stop-gate hook (see `.claude/hooks/stop-gate.sh` in this pipeline).

### `.claude/hooks/regression-runner.sh`
Copy the regression scenario runner (see `.claude/hooks/regression-runner.sh` in this pipeline).

### `.claude/hooks/regression-coverage.sh`
Copy the regression coverage reporter (see `.claude/hooks/regression-coverage.sh` in this pipeline).

### `.claude/hooks/regression-validator.sh`
Copy the regression manifest validator (see `.claude/hooks/regression-validator.sh` in this pipeline).

### `.claude/settings.json`
Create or merge hook configuration. Generate stack-appropriate permissions based on the detected package manager:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": {
          "tools": ["Write", "Edit"]
        },
        "hooks": [
          {
            "type": "command",
            "command": "bash .claude/hooks/typecheck.sh"
          }
        ]
      }
    ],
    "Stop": [
      {
        "matcher": {},
        "hooks": [
          {
            "type": "command",
            "command": "bash .claude/hooks/stop-gate.sh"
          }
        ]
      }
    ]
  },
  "permissions": {
    "allow": [
      "Bash(<detected test command>)",
      "Bash(<detected typecheck command>)",
      "Bash(<detected build command>)",
      "Bash(git status)",
      "Bash(git diff *)",
      "Bash(git add *)",
      "Bash(git commit *)",
      "Bash(git log *)",
      "Bash(mkdir *)",
      "Bash(ls *)"
    ]
  }
}
```

If settings.json already exists, merge the hooks section — don't overwrite existing permissions.

### `.claude/commands/`
Copy all command files: `product.md`, `develop.md`, `review.md`, `bug.md`, `build.md`, `regression.md`.

### `.claude/rules/`
Copy skeleton rule files: `testing.md`, `patterns.md`.

**Auto-fill rules from detected patterns:**
- If test file patterns are detected (e.g., `**/*.test.ts`), fill the Test File Location section in `testing.md`
- If naming conventions are apparent from existing code, fill Naming Conventions in `patterns.md`
- If import patterns are consistent, fill Import Order in `patterns.md`
- If error handling patterns exist, fill Error Handling in `patterns.md`

### `.specs/`
Create the directory structure:
```
.specs/
├── .gitkeep
├── features/
│   └── .gitkeep
├── designs/
│   └── .gitkeep
└── verify/
    └── .gitkeep
```

### Design Foundations (UI projects only)

If the project has a user-facing UI (detected from stack or user confirmation):
1. Copy `.specs/design-foundations.yaml` from the pipeline template repo into the project's `.specs/` directory.
2. This file provides complete design knowledge (philosophy, color, typography, spacing, grid, hierarchy, interaction, motion, accessibility, forms, navigation, tokens, components) — used contextually by `/develop` and `/product` during design phases.

### Install Interaction Test Infrastructure

If the project has a runnable artifact, offer to set up persistent interaction tests:

1. Determine approach based on project type (browser automation for web UI, HTTP client for API, process execution for CLI). Skip for pure libraries.
2. Propose tool, test directory, and test command. Wait for approval.
3. On approval: install tool, create test directory, set `INTERACTION_TEST_CMD` in config.env, add to settings.json permissions.
4. On decline: "Interaction tests will be bootstrapped on first `/develop` run."
5. Create `.specs/regression-scenarios.yaml` with empty `scenarios: []`.
6. Note: "Regression scenarios will be designed during the first `/develop` Integration Check."

### `AGENTS.md`
Copy `AGENTS.md` from the pipeline template repo. Substitute the Build & Test code block with detected commands (replace comment placeholders with actual commands like `npx tsc --noEmit`). Do not use `{{PLACEHOLDER}}` tokens — use the real detected values.

### `CLAUDE.md`
Copy `CLAUDE.md` from the pipeline template repo. Substitute these placeholders with detected values:
- `<!-- Replace with your project description -->` — leave as-is (user fills in)
- Stack section — fill `**Language:**`, `**Framework:**`, etc. with detected values
- Testing Conventions — fill test location and test command

If CLAUDE.md already exists, append pipeline sections (commands, hooks, workflow) without overwriting existing content.

Make hook scripts executable: `chmod +x .claude/hooks/*.sh`

## Step 4: Verify Setup

Run the verification script and fix any issues:

1. Run `bash .claude/hooks/verify-setup.sh`
2. For each FAIL: diagnose and fix (missing dependency -> install with approval, wrong command -> correct config.env, missing config -> create it). Circuit breaker: 2 fix attempts per item, then report as unresolved.
3. Re-run `bash .claude/hooks/verify-setup.sh` to confirm fixes
4. For each WARN: explain to the user what action is needed (if any)

**Do NOT report "Pipeline initialized" if any FAIL items remain.** Instead:
```
WARNING: Pipeline created but {N} checks failed.
Run /doctor to diagnose, or fix manually and re-run: bash .claude/hooks/verify-setup.sh
```

Only when all checks pass (FAIL=0):
```
Pipeline initialized and verified.

{paste verify-setup.sh output here}

Run /product to start planning, or /bug for a quick fix.
Run /doctor anytime to re-check pipeline health.
```
