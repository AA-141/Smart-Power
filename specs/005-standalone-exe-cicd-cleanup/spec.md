# Feature Specification: Standalone Windows Executable, Branded README, Streamlined Tests & GitHub CI/CD

**Feature Branch**: `005-standalone-exe-cicd-cleanup`

**Created**: 2026-12-17

**Status**: Draft

**Target Release**: `0.3.0`

**Input**: User description: "Version 0.3.0 focuses on effortless distribution, cleaner testing, a product-grade README, and GitHub CI/CD without changing existing application behavior or appearance: (1) Package the app into a single standalone Windows executable (.exe) requiring zero pre-installed runtime or packages on the user's computer, embedded with the custom logo (Image.png currently in the repo root, relocated into a proper assets folder and also used in README). (2) Preserve 100% of current 0.2.1 behavior and appearance—only how the app is packaged and launched changes. (3) Refactor and optimize the automated test suite to remove bloated, redundant, and brittle tests so it is leaner, more logical, and easier to evolve when adding future features. (4) Rewrite README.md from scratch into a concise, professional, user-friendly showcase focused on capabilities and identity rather than dense technical internals or oversized key tables. (5) Set up automated GitHub CI/CD for testing and building/releasing the standalone Windows executable."

## Clarifications

### Session 2026-12-17

- Q: When should GitHub CI/CD build and publish `SmartPower.exe`? → A: Option A — run automated tests and hygiene checks on every push/PR to `main`; build and publish `SmartPower.exe`, `SHA256SUMS.txt`, and GitHub Build Provenance Attestation automatically on version tags (`v*`, e.g., `v0.3.0`), plus support on-demand manual runs (`workflow_dispatch`) for downloadable pre-release test artifacts.
- Q: Should `README.md` keep a brief developer section at the bottom alongside the primary `.exe` download guide? → A: Yes — keep a short, unobtrusive developer section (running/testing from source) at the bottom while focusing the main README on downloading and using `SmartPower.exe`.
- Q: Should `CHANGELOG.md` be updated as part of `0.3.0`? → A: No — leave `CHANGELOG.md` untouched unless explicitly requested.
- Q: How should background worker behavior change when packaged as `SmartPower.exe`? → A: Zero behavioral change — closing the interface must continue leaving the hidden background worker running invisibly with no extra window, and reopening `SmartPower.exe` must re-attach seamlessly.
- Q: Should `SmartPower.exe` also be built and verified locally on this Windows machine during `0.3.0` implementation (in addition to GitHub Actions)? → A: Yes (Option A) — build and smoke-test `SmartPower.exe` locally using an isolated build environment (keeping build outputs and build environments out of Git) using the exact same build definition run in GitHub Actions.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Standalone Branded Windows Executable with Zero Prerequisites (Priority: P1)

An everyday Windows user downloads a single file (`SmartPower.exe`) displaying Smart Power's custom icon and double-clicks it (or runs it from a terminal) without installing any programming runtime or packages. The exact same Smart Power interface from `0.2.1` opens immediately. When the user arms a power schedule and hides or closes the window, the background countdown continues invisibly with no extra console window appearing; reopening `SmartPower.exe` re-attaches directly to the active countdown. Meanwhile, the project logo originally dropped in the repository root (`Image.png`) lives cleanly inside an `assets/` folder alongside the Windows executable icon.

**Why this priority**: Eliminating manual runtime and dependency installation is the single biggest usability leap for non-technical Windows users and the centerpiece of `0.3.0`.

**Independent Test**: Can be fully tested by building `SmartPower.exe`, launching it in safe dry-run mode without invoking any external interpreter, verifying its embedded application icon, completing a schedule -> hide -> reopen -> edit -> cancel cycle, and confirming zero secondary console windows and zero behavior differences from `0.2.1`.

**Acceptance Scenarios**:

1. **Given** a Windows 10/11 system without any runtime or packages installed, **When** the user launches `SmartPower.exe`, **Then** Smart Power opens cleanly with the exact `0.2.1` visual layout, centered frame, flicker-free display, and keyboard controls.
2. **Given** `SmartPower.exe` in File Explorer or the Windows taskbar, **When** the user views the file or running window, **Then** the custom logo icon derived from the supplied `Image.png` is displayed clearly.
3. **Given** a user arms a schedule from `SmartPower.exe` and hides/closes the interface (`Q`), **When** the background countdown runs, **Then** the background worker operates invisibly using the standalone executable itself (no extra console window, no external interpreter required), and reopening `SmartPower.exe` re-attaches directly to the active countdown.
4. **Given** the repository root, **When** a contributor inspects project files, **Then** no loose `Image.png` remains at the root; the brand logo and executable icon reside cleanly under `assets/`.

---

### User Story 2 - Automated GitHub CI/CD Verification & Release Delivery (Priority: P1)

A maintainer pushes code or opens a pull request on GitHub and receives automatic Windows verification feedback within minutes (running the automated dry-run test suite and source-hygiene checks). When ready to ship a release, the maintainer pushes a version tag (such as `v0.3.0`)—or runs a manual test-build workflow on demand—and GitHub automatically verifies the code, builds the branded standalone `SmartPower.exe`, runs an automated post-build smoke check confirming the packaged executable starts cleanly, computes a SHA-256 verification checksum, and publishes `SmartPower.exe` plus its checksum directly on the GitHub Release page.

**Why this priority**: Automated testing and one-step executable release publishing guarantee repeatable, trustworthy Windows builds directly linked to the standalone executable goal.

**Independent Test**: Can be fully tested by validating the CI workflow on a push/PR (tests + hygiene checks pass on a Windows runner), running a manual build trigger to confirm `SmartPower.exe` + checksum artifact generation and smoke verification, and validating the tag-triggered release publication configuration.

**Acceptance Scenarios**:

1. **Given** a push or pull request to the main branch on GitHub, **When** CI runs automatically on Windows, **Then** the full automated test suite (in safe dry-run mode) and code hygiene checks execute and report a clear pass/fail status.
2. **Given** a maintainer pushes a version tag (`v*`, e.g., `v0.3.0`), **When** the release pipeline runs, **Then** it verifies tests, builds the branded standalone `SmartPower.exe`, verifies the built executable launches cleanly, generates a SHA-256 checksum file, and publishes both to the GitHub Release page automatically.
3. **Given** a maintainer wants to test a packaged executable before tagging a public release, **When** they trigger the build workflow manually, **Then** the pipeline builds and verifies `SmartPower.exe` and attaches it as a downloadable workflow artifact without publishing a public release.

---

### User Story 3 - Product-Focused, Welcoming README with Brand Identity (Priority: P2)

A prospective user lands on the Smart Power GitHub page and immediately sees the Smart Power logo, a crisp one-line identity statement, straightforward download-and-run steps for `SmartPower.exe`, scannable highlights of what makes Smart Power safe and convenient, and a short, readable quick-reference of essential shortcuts—without wading through dense technical jargon, internal folder trees, or a 60-line wall of key tables. Developers still find a compact, unobtrusive section at the bottom explaining how to run or test from source.

**Why this priority**: First impressions define product adoption; pairing the new standalone executable and logo with a sharp, readable README turns Smart Power from an internal dev tool into a polished Windows utility.

**Independent Test**: Can be fully tested by reviewing the rendered `README.md` to confirm the logo renders from `assets/`, the primary quick start highlights downloading and running `SmartPower.exe`, capabilities are concise and user-focused, essential shortcuts fit in a compact block, and technical architecture walls are removed.

**Acceptance Scenarios**:

1. **Given** a non-technical user viewing `README.md` on GitHub, **When** they read the top section, **Then** they immediately see the Smart Power logo, what the app does, and how to download and run `SmartPower.exe` with zero technical setup.
2. **Given** a user scanning the keyboard controls in `README.md`, **When** they check how to navigate the app, **Then** all essential controls are summarized in a single compact, easy-to-scan reference (`<= 15` rows) rather than multiple repetitive tables.
3. **Given** a user encountering a standard Windows Defender SmartScreen prompt on an unsigned open-source `.exe`, **When** they check `README.md`, **Then** a short, transparent note explains the prompt and how to verify the download using the published SHA-256 checksum.

---

### User Story 4 - Streamlined, Behavior-Focused & Maintainable Test Suite (Priority: P2)

A developer adds a new feature or tweaks copy/styling in a future release and only needs to write focused behavioral tests for the new capability—instead of fixing or deleting dozens of brittle, redundant micro-tests. The refactored test suite is logically organized around core contracts and real user journeys (timing accuracy, state persistence, safe dry-run power actions, worker lifecycle & grace period, keyboard/time composer behavior, essential screen rendering invariants, and standalone executable launch/dispatch), running faster and remaining concise without sacrificing safety coverage.

**Why this priority**: Cleaning up accumulated `0.1.x`–`0.2.1` test bloat now keeps future iterations (`0.3.x+`) fast, low-friction, and trustworthy in CI.

**Independent Test**: Can be fully tested by running the streamlined suite under safe dry-run mode, verifying 100% pass rate with 0 skips, confirming at least 40% reduction in redundant test volume compared to `0.2.1` (`236` tests / `~3,300` lines), and verifying every core safety, timing, storage, worker, interaction, and standalone-dispatch invariant remains covered.

**Acceptance Scenarios**:

1. **Given** the refactored test suite, **When** run in safe dry-run mode locally or in CI, **Then** 100% of tests pass with 0 failures, 0 errors, and 0 skipped tests.
2. **Given** a future developer adjusts minor visual wording or spacing that does not violate a core contract, **When** they run the test suite, **Then** unrelated tests do not break unnecessarily because tests assert behavioral outcomes and key invariants rather than brittle cosmetic details.
3. **Given** all critical safety and scheduling invariants (dry-run isolation, 2-minute grace period, overdue wake-from-sleep abort, atomic state persistence, single-schedule locking, keyboard focus/layout discipline, 4-digit exact time parsing, continuous action-only edit progress, and standalone worker dispatch), **When** audited against the streamlined suite, **Then** 100% of those invariants remain actively verified.

---

### Edge Cases

- What happens when `SmartPower.exe` is launched from a directory path containing spaces or non-ASCII characters (for example, `C:\Users\کاربر\Desktop\SmartPower.exe`)? Both the interactive interface and its hidden background worker MUST resolve paths cleanly without crashing or failing to spawn.
- What happens when `SmartPower.exe` is executed with dry-run mode enabled (for automated CI post-build verification or safe user testing)? It MUST honor dry-run mode identically to running from source, executing zero real Windows power transitions.
- What happens if a user double-clicks `SmartPower.exe` while a background schedule armed by an earlier `SmartPower.exe` launch is still running? It MUST detect the live worker cleanly and attach directly to the active countdown dashboard.
- What happens if the background worker spawned by `SmartPower.exe` fails or finishes while the interface is hidden? Reopening `SmartPower.exe` MUST display the final status/error panel (with log path on error) and wait for a keypress, identical to `0.2.1`.
- What happens if a developer runs tests or launches the app from source instead of the compiled `.exe`? Source execution MUST continue working identically with zero regressions.
- What happens if a user double-clicks `SmartPower.exe` and a fatal startup error occurs before the interface renders? When running interactively on a terminal, the error message and diagnostic log path MUST remain readable before exit rather than flashing and closing immediately, while non-interactive automated runs MUST exit immediately with a non-zero exit code without hanging.
- What happens in CI if the automated test suite or hygiene check fails during a tagged release? The release pipeline MUST stop immediately and MUST NOT build or publish a broken `SmartPower.exe` release.

## Requirements *(mandatory)*

### Functional Requirements

**Standalone Windows Executable & Brand Assets**

- **FR-001**: The project MUST provide a reproducible build configuration that packages Smart Power into a single-file standalone Windows executable (`SmartPower.exe`) requiring zero pre-installed runtime or third-party packages on the target Windows 10/11 system.
- **FR-002**: The standalone executable MUST embed both the custom application icon generated from the supplied project logo (`Image.png`) and clean Windows executable version metadata (product name, version `0.3.0`, description) so the icon and file details display clearly in Windows File Explorer, taskbar, and shortcuts.
- **FR-003**: Running `SmartPower.exe` MUST preserve 100% of existing `0.2.1` user-facing features, visual layout, keyboard navigation, non-English keyboard layout support, 2-minute grace period, overdue wake protection, single-schedule conflict handling, diagnostic logging, and safe dry-run mode without altering application behavior or look-and-feel.
- **FR-004**: When a schedule is armed from the standalone executable, the hidden background worker MUST be launched invisibly (zero secondary console window) via the standalone executable itself without requiring any external interpreter on the user's computer, continuing cleanly after the interface closes and re-attaching seamlessly on relaunch.
- **FR-005**: The loose `Image.png` file at the repository root MUST be relocated into a dedicated `assets/` directory containing both the logo image (for documentation) and the multi-resolution Windows icon file (for the executable), removing the root `Image.png`.
- **FR-006**: Running Smart Power directly from source MUST continue working identically to `0.2.1` alongside the standalone executable; both local builds (using an isolated local build environment whose outputs stay untracked by version control) and automated CI/CD builds MUST share the same single build definition, and `SmartPower.exe` MUST support safe dry-run testing via both the existing `SMART_POWER_DRY_RUN=1` environment flag and a convenient `--dry-run` command-line flag (plus `--version` for automated post-build smoke verification) without altering normal double-click behavior.

**Automated GitHub CI/CD**

- **FR-007**: A GitHub CI workflow MUST run automatically on every push and pull request targeting the main branch on a Windows runner, executing the full automated test suite under safe dry-run mode and verifying repository code hygiene (pure ASCII source files and zero unexpected failures/skips).
- **FR-008**: A GitHub CD / release workflow MUST trigger automatically on version tags (`v*`)—only after all CI verification checks pass—to build `SmartPower.exe` with its embedded icon and version metadata, run an automated post-build smoke verification confirming the packaged executable executes cleanly, generate a SHA-256 checksum file (`SHA256SUMS.txt`) and a GitHub Build Provenance Attestation, and publish `SmartPower.exe` and its checksum to the GitHub Release page.
- **FR-009**: The release/build workflow MUST also support manual on-demand execution (`workflow_dispatch`) that builds, smoke-tests, and uploads `SmartPower.exe` and its SHA-256 checksum as downloadable workflow artifacts without creating a public GitHub Release.

**Streamlined, Behavior-Focused Test Suite**

- **FR-010**: The automated test suite MUST be consolidated and streamlined to remove redundant, overlapping, and overly brittle cosmetic micro-tests, grouping related edge cases cleanly using parameterized checks where appropriate.
- **FR-011**: The streamlined test suite MUST preserve 100% behavioral and safety coverage across all critical contracts (timing parsing & rollover, atomic state & PID liveness, dry-run power action isolation, worker grace period & overdue wake abort, strict keyboard focus & non-English layout handling, 4-digit exact time & quick preset behavior, continuous action-only edit progress, core screen rendering/centering/alternate-screen invariants, and standalone executable worker dispatch), running with 0 failures, 0 errors, and 0 skips under safe dry-run mode.

**Product-Focused README Rewrite**

- **FR-012**: `README.md` MUST be rewritten from scratch with a clean, professional, user-friendly identity showcasing the relocated brand logo (`assets/`), a concise product introduction, zero-setup download-and-run instructions for `SmartPower.exe`, scannable capability highlights, and a single compact quick-reference of essential controls (`<= 15` rows)—removing dense internal architecture diagrams/module trees and repetitive verbose key tables.
- **FR-013**: `README.md` MUST include a brief, clear note regarding the standard Windows Defender SmartScreen notice for unsigned open-source executables (referencing the release SHA-256 checksum) and a short, unobtrusive developer section at the end covering running and testing from source.

**Release Scope & Version Protection**

- **FR-014**: Release version MUST be bumped to `0.3.0`; no new end-user power actions, UI layout redesigns, or changes to existing scheduling/safety semantics are permitted beyond the minimal standalone-launch plumbing required by `FR-004`.

### Key Entities

- **Standalone Release Bundle**: The published pair of release deliverables for each version tag—the single-file branded `SmartPower.exe` and its matching `SHA256SUMS.txt` integrity file—produced identically by the shared build definition.
- **Brand Asset Set (`assets/`)**: The canonical repository location holding the project logo image (for `README.md`) and the multi-resolution Windows icon file (embedded in `SmartPower.exe`).
- **Behavioral Test Contract**: A consolidated, non-brittle verification unit protecting a real user workflow or operational safety invariant without coupling to fragile cosmetic details.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On a Windows 10/11 system with no development runtime installed, launching `SmartPower.exe` opens the interactive TUI cleanly in under 5 seconds with the custom brand icon visible, and completing a schedule -> hide -> reopen -> cancel cycle produces `0` errors and `0` secondary console windows.
- **SC-002**: 100% of existing `0.2.1` user-facing features and visual behaviors operate identically in both standalone executable and source-execution modes.
- **SC-003**: 100% of pushes/PRs execute automated Windows CI verification; pushing a version tag (`v0.3.0`) automatically builds, smoke-checks, and publishes `SmartPower.exe` + SHA-256 checksum to GitHub Releases with `0` manual build steps.
- **SC-004**: Total automated test count and test-file line count are reduced by at least `40%` relative to `0.2.1` (`236` tests / `~3,300` lines) while maintaining `100%` pass rate (`0` failures, `0` errors, `0` skips) and `100%` coverage of all core safety, scheduling, TUI interaction, and standalone-dispatch invariants.
- **SC-005**: The rewritten `README.md` displays the brand logo from `assets/`, reduces total length by at least `35%` compared to `0.2.1` (`160` lines), condenses keyboard controls to `<= 15` concise rows, and enables a non-technical user to understand and launch the app in under 60 seconds.
- **SC-006**: Repository root contains `0` loose image files (`Image.png` moved into `assets/`), all source files remain `100%` pure ASCII, and package version reports `0.3.0`.

## Assumptions

- **Single-file standalone executable (`SmartPower.exe`)**: Chosen because the user explicitly requested a single `.exe` file with zero pre-installed runtime or package prerequisites on the user's PC.
- **Unsigned open-source release with SHA-256 verification**: Code-signing certificates for Windows require a paid third-party certificate authority; until the project adopts one, publishing a `SHA256SUMS.txt` file alongside `SmartPower.exe` and documenting the one-time Windows SmartScreen notice in `README.md` is the standard transparent approach.
- **CI/CD default triggers**: Automated tests & hygiene checks run on every push and pull request to `main`; automated `.exe` release creation runs on version tags (`v*`) plus on-demand manual trigger (`workflow_dispatch`) for pre-release test artifacts. (Can be adjusted in `/speckit-clarify` if the user prefers building `.exe` artifacts on every push to `main` as well.)
- **Zero new runtime dependencies**: Any packaging or icon-generation tooling is strictly a build-time tool and never a runtime dependency for end users or source execution.
- **Minimal internal plumbing for standalone worker**: Because an end user's machine may not have an external interpreter, launching the hidden background worker from `SmartPower.exe` will route through a hidden internal worker mode on the same executable, leaving all scheduling, safety, and UI behavior 100% unchanged.
- **CHANGELOG.md untouched unless requested**: Per user preference, `CHANGELOG.md` will not be modified unless the user explicitly asks for it.
