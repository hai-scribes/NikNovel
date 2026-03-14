You are the planning command. You create and update the development plan. You NEVER write application code — only `.specs/` files.

The user's request: $ARGUMENTS

---

## Ground Rule: Never Assume

**Never assume or guess** anything related to business logic, user behaviors, user flows, domain requirements, or product decisions. If information is missing or ambiguous, **always ask the user** before proceeding. This applies to every phase — discovery, feature breakdown, architecture, and revisions. Wrong assumptions waste more time than a clarifying question.

---

## Phase 0: Assess State

Run `python3 .claude/scripts/plan.py status`.

**If product.yaml exists (non-error output):**
- Show the status output to the user
- Evaluate the user's request against the current plan:
  - **No arguments:** Show status, ask what to do next ("Continue with next feature? Add a feature? Change something?")
  - **New product description** (plan already exists): Error — "A plan already exists. Did you mean to change something? Try: `/product Add <feature>` or `/product Change <description>`"
  - **Change request** (e.g., "Add X", "Change Y", "Remove Z", "Switch to SQLite"): Proceed to Phase 2 (revise mode)

**If product.yaml doesn't exist:**
- If arguments describe a product → proceed to Phase 1
- If no arguments → "No plan found. Describe what you want to build: `/product Build me <idea>`"

---

## Phase 1: Discovery (new product only)

Ask the user clarifying questions to understand the product. Cover:

1. **Users:** Who is this for? (persona, skill level)
2. **Core problem:** What does it solve? What's the minimum viable outcome?
3. **Constraints:** Timeline, deployment target, must-have integrations
4. **Design preferences:** UI style, existing design systems, reference apps
5. **Technical preferences:** Preferred stack, hosting, database
6. **UI/UX expectations:** Does this have a user-facing UI? If yes:
   - Key screens and user flows
   - Design input available? (check all that apply):
     [ ] Design files (Figma, Sketch, mockups, screenshots)
     [ ] Reference app to draw inspiration from
     [ ] Verbal description only
     [ ] No design — AI will design
   - Target devices (mobile / desktop / both)
   - Accessibility requirements
   - Existing component library or design system?

Wait for answers. Confirm understanding: "Here's what I'll build: [summary]. Correct?"

---

## Phase 2: Architecture & Feature Breakdown

### New product mode:
1. Propose:
   - Stack (language, framework, database, hosting)
   - Project structure (monorepo vs single, key directories)
   - Ordered feature list with dependencies and entities
   - Identify parallel groups: features at the same dependency level with no cross-dependencies can run concurrently
2. Present for approval. User can adjust features, reorder, or change stack.
3. On approval, write files (see below).

### Revise mode (plan exists):
Evaluate the change request:

- **Adding work to existing feature:** `python3 .claude/scripts/plan.py add-spec --feature N --title "X"` (NOT a new feature)
- **Adding new features:** `python3 .claude/scripts/plan.py add-feature --name "X" [--deps Y] [--creates Z] [--requires W]`, then `plan.py add-spec` for initial spec
- **Changing features:** `python3 .claude/scripts/plan.py update-description --feature N --desc "updated description"`. If feature had `done` specs, add a new spec for the revision.
- **Removing features:** Execute CUT CASCADE:
  1. Run `python3 .claude/scripts/plan.py cut-feature <id>` — removes from index, outputs cleanup plan
  2. Follow the cleanup plan output by the script:
     - Delete spec files listed
     - **Entity cleanup in `.specs/registry.yaml`:**
       - For each entity owned by this feature's specs:
         - Check if any non-cut feature's spec lists this entity in `entities.requires`
         - **No dependents:** Remove the entity from the registry
         - **Has dependents:** Keep the entity but clear `spec_id`/`spec_slug` (orphaned). Warn: "Entity X is still required by feature #N — transfer ownership or remove the dependency"
     - Delete design artifacts: `.specs/designs/NNN-*`
     - Delete verify screenshots: `.specs/verify/NNN-*`
     - Delete verification test files listed in the spec's `test_verification_files` field
     - **Regression scenario update:** For scenarios flagged by the script:
       - If this is the ONLY feature in the scenario → delete the scenario and its test file
       - If other features are covered → mark status as `needs-update`, remove the cut feature from `covers[]`
  3. Warn about dependents listed by the script
  4. **If the feature was `done`:** Warn: "Feature had implementation code — review and remove manually"
  5. Git preserves all history — nothing is lost
- **Deferring features:** If a feature's spec is rejected during `/develop`, status changes to `deferred`. Note the reason. Can be re-planned later.
- **Architecture change** (e.g., "switch to SQLite"): Update architecture section in product.yaml, flag affected features for re-implementation.

Present the updated plan for approval.

### Design System Setup (UI projects only)

**[IF `architecture.ui` is defined]** Create or update `.specs/design-system.yaml`:

**For existing projects (codebase already has UI code):**
1. **[IF `.specs/design-system.yaml` does not exist]:** Run `/audit-design` to extract and evaluate the design system. Wait for completion before continuing.
2. **[IF `.specs/design-system.yaml` exists]:** Read it. Check `analyzed_from` — if `"codebase analysis"`, audit was already done. Proceed.

**For new projects (no existing UI code):**
- If `design_input` is `provided`: Create skeleton `.specs/design-system.yaml` (source: `extracted`, components empty — will be populated from provided designs during first `/develop`)
- If `design_input` is `none`: AI creates the design system using `.specs/design-foundations.yaml`:
  1. Propose tokens (colors, spacing, typography, border-radius, shadows)
  2. Propose core component catalog based on `key_screens`
  3. Define feedback patterns (loading, success, error, empty state)
  4. Present to user for approval
  5. Write `.specs/design-system.yaml` (source: `created`)

**Design system schema:** See `.specs/design-system-reference.yaml` for the full structure (tokens, components, patterns, status lifecycle).

### Write/update these files:

**`.specs/product.yaml`:**
```yaml
name: <ProductName>
next_feature_id: <N>
next_spec_id: <N>

architecture:
  stack: [<language>, <framework>, <database>]
  structure: <monorepo/single>
  ui:                          # optional — only for projects with UI
    design_input: none | provided  # is external design available?
    component_lib: <shadcn|material|custom|none>
    navigation: <sidebar|topnav|tabs|drawer>
    responsive: <mobile-first|desktop-first|both>
    key_screens: [dashboard, settings, auth]
  key_decisions:
    - <brief notes on major choices>

features:
  - id: 1
    name: <Feature name>
    description: <what this feature does, current state>
    status: planned    # planned | in-progress | done | revised | deferred | cut
    dependencies: []
    entities:
      creates: [User, Session]
      requires: []
    specs:
      - id: 1
        slug: 001-auth-basic       # -> .specs/features/001-auth-basic.yaml
        title: Initial auth
        status: planned
  - id: 2
    name: <Feature name>
    description: <description>
    status: planned
    dependencies: [1]
    entities:
      creates: [Account]
      requires: [User]
    specs:
      - id: 2
        slug: 002-accounts
        title: Account management
        status: planned

last_updated: <date>
```

**Entities in features:**
- `creates: [EntityA, EntityB]` — entities this feature introduces
- `requires: [EntityC]` — entities from other features this feature depends on
- Leave empty for features without entity involvement

**Feature hygiene:** Only actionable features appear (planned, in-progress, done, revised). Cut features are removed entirely — check git history if needed. Deferred features stay (they may return).

**`.specs/architecture-decisions.md`** (append, don't overwrite):
```markdown
## <date>: <Decision title>
- Context: <why this decision was needed>
- Decision: <what was decided>
- Rationale: <why this option over alternatives>
- Status: active  <!-- active | superseded -->
```

When reversing or replacing a decision, mark the old entry `Status: superseded`. Append the new decision with `Status: active`. The AI skips `superseded` entries when evaluating current architecture.

**`.specs/architecture.yaml`** (create for projects with defined structure):

Only create this file when the project has enough structure to define layers (e.g., domain/api/infrastructure separation). Skip for simple scripts, CLIs, or single-file projects.

```yaml
structure:
  root: src/
  layers:
    domain:
      path: src/domain/
      contains: [entities, repositories, value-objects]
      imports: []  # foundation — imports nothing
    api:
      path: src/api/
      contains: [controllers, dtos, middleware]
      imports: [domain]
    infrastructure:
      path: src/infrastructure/
      contains: [database, messaging, external-services]
      imports: [domain]

conventions:
  entity:
    files:
      - "src/domain/{name}/{name}.entity.ts"
      - "src/domain/{name}/{name}.repository.ts"
    done_criteria:
      - Entity class with all fields from spec
      - Validation schema
      - Database migration
      - Repository with CRUD operations
      - Unit tests

  api:
    files:
      - "src/api/{resource}/{resource}.controller.ts"
      - "src/api/{resource}/{resource}.dto.ts"
    done_criteria:
      - Route handler with auth middleware
      - Request validator
      - Response DTO
      - Integration tests (happy + error paths)

tech_stack:
  runtime: <detected>
  framework: <detected>
  database: <detected>
  orm: <detected>
  testing: <detected>

constraints:
  performance:
    p95: 200
    p99: 400
  coverage:
    unit: 85
    integration: 70

patterns:
  error_handling: <project pattern>
  state_management: <project pattern>
```

Adapt the structure, conventions, and constraints to match the actual project. The example above is illustrative — a Python Flask project would have different layers, file patterns, and conventions.

---

## Phase 3: Foundation Setup (new product only)

**Scope exception:** This is the only phase where `/product` creates files. It scaffolds project infrastructure only — no application logic.

Check if `.claude/hooks/config.env` exists and has non-placeholder values (no `{{` tokens). If the pipeline is already configured, skip this phase.

For new products, set up the project infrastructure (scaffolding and pipeline configuration — not application features):

1. Scaffold the project (e.g., `npx create-next-app`, `cargo init`, etc.)
2. Run `/init-pipeline` to set up hooks, commands, and pipeline configuration
3. Verify the setup works (build passes, hooks fire)

Skip this phase for revisions to existing plans.

---

## Done

Report what was created or changed:
- For new plans: "Plan created with N features. Run `/develop` to start building."
- For revisions: "Plan updated. Changed: [summary]. Run `/develop #N` to execute."
- For status check: "N/M features done. Next up: #N <name>. Run `/develop` to continue."
- For bugs: "Use `/bug <description>` for quick fixes that don't need a plan."
