# Fresh-session orchestration handout

Read [AGENTS.md](../../AGENTS.md) and the whole [implementation plan](implementation-plan.md). The numbered steps give the implementation order and the checks for each result.

## Role and workflow

The root session orchestrates only: write prompts, read reports, triage findings, perform light verification and talk to the user. Delegate production code, tests and spec/plan edits.

Follow the [ladder](implementation-plan.md) in order. A request for the whole ladder includes every remaining step. A request for the next step selects the first remaining one. For a named step, implement that step. Reuse proven code and tests selectively; neither prototype defines feature parity. Build the smallest complete learner workflow rather than an infrastructure foundation. For each coherent deliverable:

1. Delegate implementation to a fresh session.
2. Delegate independent review to another fresh session.
3. Triage findings and return accepted fixes to the original implementer.
4. Ask the independent reviewer for targeted re-review of substantive findings and their regressions.

Use one implementer and one independent reviewer per coherent deliverable, reusing them for fixes and targeted re-review.
Use the root orchestrator's CLI for implementation, fixes, independent review and targeted re-review. A Codex orchestrator uses Sol at high effort inside Codex for all four roles. A Claude Code orchestrator uses Opus at high effort inside Claude Code for all four roles. Keep delegated sessions in the same host as the root session.
Supply enough context for agents with no prior conversation. Do not delegate further subagents. Implementers and fixers work on `main`; reviewers use a fresh scratch clone and do not modify the main tree.

Run one session at a time; avoid competing writes and concurrent gates. After interruption, inspect agent status, Git state and outstanding checks, then resume existing work instead of duplicating it. Do not claim a running gate passed or substitute a different model after a usage limit.

Continue through implementation, review, fixes and verification without asking the user to restate these rules. For a whole-ladder request, continue from each verified step to the next.

## Prompts and review

In delegated prompts, state the observed branch, HEAD and working-tree changes, exact plan slice, acceptance criteria, required reading and applicable permissions. Preserve unrelated changes. Give reviewers the delivered commit range and requirements as they stood before implementation, obtainable with `git show <base>:specs/plan/implementation-plan.md`.

Require concrete findings with severity, file/line, governing rule, failure scenario and minimal fix. Review coverage, correctness, architecture and gate honesty; reject speculative additions or scope expansion. Send accepted findings in full to the fixer, with any narrowing explained. Re-review fixes and regressions, then the stage for blockers and majors; unrelated minors count only if introduced by the fixes.

Completion requires an independent review with no unresolved blocker or major; ordinary fixes do not require a chain of fresh implementers and reviewers. Fresh semantic review of actual model-result measurements remains required by AGENTS.md. If reviews fail to converge, stop, explain the cause and propose one concrete requirement or invariant to simplify or remove. **Wait for the user's confirmation** before changing it. Bring product choices to the user with visible consequences and one recommendation.

## Completion and boundaries

Prove each step in the working app. Report unverified content, listening and device checks explicitly. For a whole-ladder request, check the final learner workflow with the rebuilt bank.

Delegate verification under the complete-change [done gate](../../AGENTS.md#done-gate), including the full prescribed gates for implementation/mixed changes and documentation checks for prose-only changes. Inspect complete results before reporting completion; keep model/content, native and actual-device acceptance separate from software conformance.

Require implementers to delete completed stage entries and their detailed plans, preserve unresolved acceptance and keep lasting decisions in focused specs. Keep this handout stable and compact. Do not add completed-stage logs, implementation inventories, commit histories, test-count audits, incident narratives or temporary runtime details to specs; Git preserves history.

Follow the [standing delivery authorization](../../AGENTS.md#git-secrets-and-deployment): commit authorized work to `main`, push after the local gate passes and verify CI before delivery. Publishing releases and deployment require separate explicit authorization. Follow AGENTS.md and the focused specs for provider measurements, privacy, read-only sources and effective permissions. Report actual blocks rather than bypassing approvals or promising automatic quota recovery. Finish with a concise report of commits, checks, unresolved acceptance and material deviations.
