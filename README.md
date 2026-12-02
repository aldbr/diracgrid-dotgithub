# DIRACGrid `.github`

Organization-level GitHub configuration for [DIRACGrid](https://github.com/DIRACGrid).

## What lives here

| Path | Purpose |
|---|---|
| `renovate-config.json` | The shared [Renovate](https://docs.renovatebot.com/) preset extended by the DIRACGrid repositories: digest-pinned GitHub Actions, grouped updates, a 7-day release-age cooldown, lock file maintenance, and no CI interpreter bumps |
| `rulesets/`, `scripts/rulesets.py` | The branch and tag rulesets every repository should have, and the script that compares them with GitHub or applies them |
| `teams.toml`, `scripts/teams.py` | The areas and the maintainer teams of each area, and the script that compares them with GitHub or applies them. [MAINTAINERS.md](MAINTAINERS.md) explains the teams |
| `profile/` | The organization profile shown on https://github.com/DIRACGrid |
| `.github/workflows/` | Workflows of this repository: pre-commit, Renovate config validation, PR review reminders for the diracx repositories, and the weekly [drift check](#drift-check) |
| `CONTRIBUTING.md`, `SECURITY.md` | Default community health files inherited by repositories without their own |

## Adopting the Renovate preset

Add a `renovate.json` to your repository:

```json
{
  "$schema": "https://docs.renovatebot.com/renovate-schema.json",
  "extends": ["local>DIRACGrid/.github//renovate-config"]
}
```

Repositories with maintained release branches also set `baseBranchPatterns`, e.g. `["$default", "/^rel-/"]`.

CI validates the preset on every change: a broken preset would break Renovate for the whole organization at once.

## Repository rulesets

Every repository gets the same rulesets, defined in `rulesets/`:

- `branches`: the protected branches only change through a reviewed pull request with signed commits.
- `fork-only`: nobody creates or pushes other branches in the repository, so pull requests come from forks. Renovate is the exception.
- `tags` or `no tags`: only release managers create tags, or nobody does.
- `required-checks` (where `repos.toml` lists checks): the named CI jobs must pass before a merge. Only results reported by GitHub Actions count, so a status with the same name posted by a token or another app is ignored. Repository admins can bypass it when merging a pull request ("Merge without waiting for requirements"), and only then: a security advisory's pull requests come from a temporary private fork where GitHub Actions does not run, so their checks never report.

The `branches` ruleset also asks for the approval of a code owner. This only has an effect in repositories with a `CODEOWNERS` file; a one-line file such as `/.github/ @DIRACGrid/dirac-release-manager` makes every workflow change go through a release manager.

What differs per repository (protected branches, whether it has releases, required checks) is in `rulesets/repos.toml`. The same file names the accounts the templates refer to (`[actors]`: Renovate, the release managers' team, GitHub Actions, the repository admin role). A template lists an actor by name, or as `{"actor": name, "bypass_mode": "pull_request"}` for a bypass that only applies when merging a pull request..

```bash
scripts/rulesets.py                              # show what differs on GitHub, for every repository
scripts/rulesets.py diff --repo diracx
scripts/rulesets.py apply --repo diracx --yes    # create or update the rulesets
```

`diff` only reads and exits with 1 when something differs. `apply` needs admin rights on the repository; add `--prune` to also delete rulesets that are not in the template. Both need the `gh` CLI. The `fork-only` ruleset can only be applied where the Renovate app is installed.

To change the rules, edit the template or `repos.toml` in a pull request, then run `apply` once it is merged. Organization-level rulesets would replace this script, but they need a paid GitHub plan.

## Maintainer teams

`teams.toml` lists the areas, and the maintainer and reviewer teams: their area, their members and the repositories they have access to. [MAINTAINERS.md](MAINTAINERS.md) explains what the teams are for and how to join one. Its area table is written from `teams.toml` by a pre-commit hook (`scripts/teams.py docs`).

```bash
scripts/teams.py                                       # show what differs on GitHub
scripts/teams.py diff --team diracx-core-maintainers
scripts/teams.py codeowners                            # only check the CODEOWNERS files
scripts/teams.py apply --yes                           # create or update the teams
```

`diff` only reads and exits with 1 when something differs. It compares three things with `teams.toml`:

- the teams: members, parent, repository access;
- the options of the `Area` field of the planning board, which must be the areas;
- the `CODEOWNERS` file of each repository: it must only name teams of `teams.toml`, with write access, and no reviewers team.

It needs a member of the organization, with the `read:org` and `read:project` scopes (`gh auth refresh -s read:org,read:project`). The options of the board are changed by hand, in the settings of the project.

`apply` must be run by an owner of the organization, with the `admin:org` scope (`gh auth refresh -s admin:org`). It creates the missing teams as visible teams, adds the missing members and gives access to the listed repositories (write access for maintainers). It does not remove anything unless `--prune` is given: then it also removes the members and the repository access that are not in the file. It never deletes a team, and never touches a team that is not in the file.

To change a team, edit `teams.toml` in a pull request, then run `apply` once it is merged.

A team is only requested for review where a `CODEOWNERS` file names it. The `branches` ruleset requires the approval of a code owner, so the day a repository's `CODEOWNERS` names a team, the approval of one of its members becomes required there.

## Drift check

Nothing applies these files automatically, so GitHub can drift from them: an `apply` that was forgotten after a merge, or a change made by hand on GitHub. The `Configuration drift` workflow compares the two every Monday. When they differ it opens an issue named `Configuration drift`, or updates it, and it closes the issue once they agree again.

The workflow has no secret: it uses its own token, which only sees what is public. It checks the rulesets, without their bypass lists, and the `CODEOWNERS` files. It does not see the members of the teams or the planning board: for those, a member of the organization runs `scripts/teams.py diff` from time to time, and after each change to `teams.toml`.

## More information

- [CONTRIBUTING.md](CONTRIBUTING.md) — how to contribute to DIRACGrid projects
- [MAINTAINERS.md](MAINTAINERS.md) — the maintainer teams and how to join one
- [Security policy](SECURITY.md)
- Ongoing organization-wide hardening work is tracked in [issue #5](https://github.com/DIRACGrid/.github/issues/5)
