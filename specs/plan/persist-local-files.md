# Save local Phrase Gym evidence and keys

Status: waiting for confirmation. Nothing below has been done. This file is itself uncommitted.

## Problem
- **`.env`** (API keys and the deploy host) is ignored by Git and exists only locally.
- **`.phrase-gym-coach/`** (9.5 GB, about 197,000 files) is ignored too. The specs name 10 of its folders as evidence for Coach quality decisions or as evaluation inputs, about 290 MB in total. After a fresh clone those references lead nowhere.
- `hint-contrast-trial-20261207/candidate` inside it is a Git worktree with 5 uncommitted changes: the trial's patch.
- **`stash@{0}`** only bumps the version from 0.2.0 to 0.3.0 for a failed release. Releases have since reached v1.1.0, so it is obsolete.
- The learner's library is safe: it is archived nightly, most recently on 2027-01-02.

Folders named in the specs: `cloze-puzzles-20261225`, `coach-cards-20261226`, `coach-cards-20261226b`, `compare-20261125`, `german-step-20261126`, `hint-contrast-trial-20261207`, `quality-regression-20261206`, `quality-verification-20261210`, `quality-verification-20261210-resume1337`, `restricted-20261129`.

## Options
- **Archive the 10 named folders to OneDrive:** the evidence behind the decisions survives.
- **Archive all 9.5 GB:** old trials, voice models and build files survive too.
- **Leave as is:** the decisions remain in the specs, without their evidence.

| Situation | 10 named folders | Everything | Leave as is |
|---|---|---|---|
| Re-checking a Coach decision | Possible | Possible | Not possible |
| Repeating the English or German evaluation | Inputs available | Inputs available | Inputs lost |
| Cost | About 290 MB before compression | 9.5 GB and a long upload | None |

## Recommendation
Archive **the 10 named folders**, save `.env` in Bitwarden and drop the stash. The large remaining folders are mostly voice models and trials that no spec mentions. The repository is public, so the evidence should not be committed without a privacy review.

## Steps after confirmation
1. You save `.env` as a Bitwarden secure note.
2. Save the worktree's changes as `candidate.patch` (`git diff HEAD --binary`, plus any untracked files) in the trial folder.
3. Create `phrase-gym-coach-evidence-<date>.tar.zst` in the OneDrive backup folder from the 10 folders, without virtual environments and caches.
4. Verify: list the archive, compare file counts, and test-extract one folder.
5. Mention the archive name in `specs/decision-coach-quality.md`.
6. `git stash drop stash@{0}` after checking that it still contains only the version bump.

## Confirm
Archive the 10 named folders to OneDrive, and drop the obsolete stash?
