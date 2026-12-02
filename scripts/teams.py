#!/usr/bin/env python3
"""Compare or apply the DIRACGrid maintainer teams defined in ``teams.toml``.

    scripts/teams.py                         # diff every team (read-only)
    scripts/teams.py diff --team diracx-core-maintainers
    scripts/teams.py apply --yes [--team NAME] [--prune]

Needs the ``gh`` CLI. ``apply`` must be run by an organization owner, with a token
that has the ``admin:org`` scope (``gh auth refresh -s admin:org``).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tomllib
from pathlib import Path

TEAMS_FILE = Path(__file__).resolve().parent.parent / "teams.toml"

# Repository permissions, weakest first.
PERMISSIONS = ["pull", "triage", "push", "maintain", "admin"]
# What `repos` grants by default: the least that CODEOWNERS accepts.
PERMISSION = "push"
# How a team with `review_assignment` picks the reviewer.
REVIEW_ALGORITHM = "LOAD_BALANCE"

TEAM_FIELDS = """
  databaseId id description privacy
  parentTeam { slug }
  members(membership: IMMEDIATE, first: 100) { nodes { login } }
  reviewRequestDelegationEnabled
  reviewRequestDelegationAlgorithm
"""


def gh(*args: str, body: dict | None = None):
    """Call ``gh api`` and return the decoded JSON response."""
    cmd = ["gh", "api", *args]
    if body is not None:
        cmd += ["--input", "-"]
    out = subprocess.run(
        cmd,
        input=json.dumps(body) if body is not None else None,
        capture_output=True,
        text=True,
        check=False,
    )
    if out.returncode:
        sys.exit(f"gh api {' '.join(args)} failed:\n{out.stderr or out.stdout}")
    return json.loads(out.stdout) if out.stdout.strip() else None


def ancestors(teams: dict, name: str) -> list[str]:
    """The parent of a team, then the parent of that parent, and so on."""
    found = []
    while (name := teams[name].get("parent")) and name not in found:
        found.append(name)
    return found


def validate(teams: dict) -> list[str]:
    """List what is wrong in the ``[teams]`` table of teams.toml."""
    errors = []
    for name, team in teams.items():
        members = [m.lower() for m in team.get("members", [])]
        parent = team.get("parent")
        if parent is not None and parent not in teams:
            errors.append(f"{name}: parent {parent} is not in teams.toml")
            continue
        if parent is not None and name in ancestors(teams, name):
            errors.append(f"{name}: is its own ancestor")
        if team.get("permission", PERMISSION) not in PERMISSIONS:
            errors.append(f"{name}: permission is not one of {', '.join(PERMISSIONS)}")
        if len(set(members)) != len(members):
            errors.append(f"{name}: a member is listed twice")
        # The author of a pull request cannot approve it: a team of one blocks itself.
        if name.endswith("-maintainers") and len(members) < 2:
            errors.append(f"{name}: a maintainers team needs at least two members")
        if team.get("review_assignment") and len(members) < 3:
            errors.append(f"{name}: review_assignment needs at least three members")
    return errors


def wanted_teams(teams: dict) -> dict[str, dict]:
    """Return the state each team should have, in the shape of ``live_teams``."""
    return {
        name: {
            "description": team.get("description", ""),
            "parent": team.get("parent"),
            "members": sorted(team.get("members", []), key=str.lower),
            "repos": {
                repo: team.get("permission", PERMISSION)
                for repo in team.get("repos", [])
            },
            "review_assignment": bool(team.get("review_assignment", False)),
        }
        for name, team in teams.items()
    }


def inherited(state: dict[str, dict], teams: dict, name: str) -> dict[str, str]:
    """The repository access a team gets from its ancestors."""
    repos: dict[str, str] = {}
    for parent in ancestors(teams, name):
        if state.get(parent):
            repos = {**state[parent]["repos"], **repos}
    return repos


def compare(live: dict[str, dict | None], wanted: dict[str, dict], teams: dict) -> dict:
    """List the differences between GitHub and teams.toml, per team.

    ``teams`` is the ``[teams]`` table: it gives the parents, which decide the
    repository access a team inherits.
    """
    diffs: dict[str, list[str]] = {}
    for name, want in wanted.items():
        lines = diffs.setdefault(name, [])
        got = live.get(name)
        if got is None:
            lines.append("missing")
            continue
        for key in ("description", "parent", "review_assignment"):
            if got[key] != want[key]:
                lines.append(f"{key}: live {got[key]!r} != teams.toml {want[key]!r}")
        if not got["visible"]:
            lines.append("secret team: CODEOWNERS ignores it")
        have = {m.lower(): m for m in got["members"]}
        want_members = {m.lower(): m for m in want["members"]}
        lines += [
            f"member {want_members[m]}: missing"
            for m in sorted(set(want_members) - set(have))
        ]
        lines += [
            f"member {have[m]}: not in teams.toml"
            for m in sorted(set(have) - set(want_members))
        ]
        effective = {**inherited(live, teams, name), **got["repos"]}
        for repo, permission in want["repos"].items():
            level = effective.get(repo)
            if level is None or rank(level) < rank(permission):
                lines.append(f"repo {repo}: live {level} != teams.toml {permission}")
        allowed = {**inherited(wanted, teams, name), **want["repos"]}
        lines += [
            f"repo {repo}: {level} access not in teams.toml"
            for repo, level in sorted(got["repos"].items())
            if repo not in allowed
        ]
    return diffs


def rank(permission: str) -> int:
    return PERMISSIONS.index(permission)


def order(teams: dict, names: list[str]) -> list[str]:
    """Sort the teams so that a parent comes before its children."""
    return sorted(names, key=lambda name: (len(ancestors(teams, name)), name.lower()))


def live_teams(org: str, teams: dict) -> dict[str, dict | None]:
    """Read from GitHub the state of every team of teams.toml (None: no such team)."""
    names = list(teams)
    aliases = "\n".join(
        f't{i}: team(slug: "{name}") {{ {TEAM_FIELDS} }}' for i, name in enumerate(names)
    )
    query = f'query {{ organization(login: "{org}") {{ {aliases} }} }}'
    data = gh("graphql", "-f", f"query={query}")["data"]["organization"]

    # Read the access from the repository side: it needs no admin right.
    access: dict[str, dict[str, str]] = {name: {} for name in names}
    for repo in sorted({r for team in teams.values() for r in team.get("repos", [])}):
        for entry in gh(f"repos/{org}/{repo}/teams?per_page=100"):
            if entry["slug"] in access:
                access[entry["slug"]][repo] = entry["permission"]

    live: dict[str, dict | None] = {}
    for i, name in enumerate(names):
        team = data[f"t{i}"]
        live[name] = team and {
            "id": team["databaseId"],
            "node_id": team["id"],
            "description": team["description"] or "",
            "visible": team["privacy"] == "VISIBLE",
            "parent": (team["parentTeam"] or {}).get("slug"),
            "members": [m["login"] for m in team["members"]["nodes"]],
            "repos": access[name],
            "review_assignment": team["reviewRequestDelegationEnabled"]
            and team["reviewRequestDelegationAlgorithm"] == REVIEW_ALGORITHM,
        }
    # GitHub may list a child team for a repository it only inherits: keep what
    # is the team's own, so that it compares with what teams.toml gives the team.
    for name, team in live.items():
        if team:
            parents = inherited(live, teams, name)
            team["repos"] = {
                repo: level
                for repo, level in team["repos"].items()
                if parents.get(repo) != level
            }
    return live


def apply_team(
    org: str, name: str, teams: dict, live: dict, wanted: dict, prune: bool
) -> None:
    """Create or update one team. Its parent must exist: ``live`` is updated."""
    want, got = wanted[name], live.get(name)
    parent = want["parent"]
    if parent and not live.get(parent):
        sys.exit(f"{name}: its parent {parent} does not exist yet, apply it first")
    settings = {
        "name": name,
        "description": want["description"],
        "privacy": "closed",  # visible to the organization: CODEOWNERS needs it
        "parent_team_id": live[parent]["id"] if parent else None,
    }
    members = {m.lower(): m for m in want["members"]}
    if got is None:
        if not parent:
            del settings["parent_team_id"]
        created = gh("-X", "POST", f"orgs/{org}/teams", body=settings)
        print(f"{name}: created")
        got = live[name] = {
            "id": created["id"],
            "node_id": created["node_id"],
            "repos": {},
            "review_assignment": False,
            # GitHub adds the person who creates a team to it.
            "members": [gh("user")["login"]],
        }
        created_now = True
    else:
        gh("-X", "PATCH", f"orgs/{org}/teams/{name}", body=settings)
        created_now = False

    have = {m.lower(): m for m in got["members"]}
    for login in sorted(set(members) - set(have)):
        state = gh(
            "-X",
            "PUT",
            f"orgs/{org}/teams/{name}/memberships/{members[login]}",
            body={"role": "member"},
        )["state"]
        print(f"{name}: added {members[login]}" + (" (invited)" * (state != "active")))
    for login in sorted(set(have) - set(members)):
        if prune or created_now:
            gh("-X", "DELETE", f"orgs/{org}/teams/{name}/memberships/{have[login]}")
            print(f"{name}: removed {have[login]}")
        else:
            print(f"{name}: kept {have[login]}, not in teams.toml (--prune removes)")

    effective = {**inherited(live, teams, name), **got["repos"]}
    for repo, permission in want["repos"].items():
        level = effective.get(repo)
        if level is None or rank(level) < rank(permission):
            gh(
                "-X",
                "PUT",
                f"orgs/{org}/teams/{name}/repos/{org}/{repo}",
                body={"permission": permission},
            )
            print(f"{name}: {permission} access to {repo}")
    for repo in sorted(set(got["repos"]) - set(want["repos"])):
        if prune:
            gh("-X", "DELETE", f"orgs/{org}/teams/{name}/repos/{org}/{repo}")
            print(f"{name}: removed access to {repo}")
        else:
            print(f"{name}: kept access to {repo}, not in teams.toml (--prune removes)")

    if got["review_assignment"] != want["review_assignment"]:
        mutation = """mutation($id: ID!, $enabled: Boolean!, $algorithm: TeamReviewAssignmentAlgorithm!) {
          updateTeamReviewAssignment(input: {
            id: $id, enabled: $enabled, algorithm: $algorithm,
            teamMemberCount: 1, notifyTeam: false
          }) { clientMutationId }
        }"""
        gh(
            "graphql",
            "-f",
            f"query={mutation}",
            "-f",
            f"id={got['node_id']}",
            "-F",
            f"enabled={str(want['review_assignment']).lower()}",
            "-f",
            f"algorithm={REVIEW_ALGORITHM}",
        )
        print(f"{name}: review assignment {'on' if want['review_assignment'] else 'off'}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", nargs="?", choices=["diff", "apply"], default="diff")
    parser.add_argument("--team", help="one team (default: all)")
    parser.add_argument("--yes", action="store_true", help="confirm apply")
    parser.add_argument(
        "--prune",
        action="store_true",
        help="apply: remove members and repository access not in teams.toml",
    )
    args = parser.parse_args()

    config = tomllib.loads(TEAMS_FILE.read_text())
    org, teams = config["org"], config["teams"]
    if errors := validate(teams):
        sys.exit("teams.toml is not valid:\n  " + "\n  ".join(errors))
    if args.team and args.team not in teams:
        parser.error(f"{args.team} is not in teams.toml")
    names = order(teams, [args.team] if args.team else list(teams))

    live, wanted = live_teams(org, teams), wanted_teams(teams)
    if args.command == "apply":
        if not args.yes:
            parser.error("apply needs --yes")
        for name in names:
            apply_team(org, name, teams, live, wanted, args.prune)
        return 0

    diffs = compare(live, wanted, teams)
    for name in names:
        print(f"{name}: ok" if not diffs[name] else f"{name}:")
        for line in diffs[name]:
            print(f"  {line}")
    return 1 if any(diffs[name] for name in names) else 0


if __name__ == "__main__":
    sys.exit(main())
