"""Tests for the validation and comparison of the teams (no network)."""

import tomllib
import unittest

from teams import TEAMS_FILE, compare, order, validate, wanted_teams

TEAMS = {
    "data-mgmt": {"repos": ["signurlarity"]},
    "diracx-data-mgmt-maintainers": {
        "parent": "data-mgmt",
        "members": ["chaen", "chrisburr", "natthan-pigoux"],
        "repos": ["diracx"],
        "review_assignment": True,
    },
}


def live_team(**changes):
    team = {
        "description": "",
        "visible": True,
        "parent": None,
        "members": [],
        "repos": {},
        "review_assignment": False,
    }
    return {**team, **changes}


def in_sync():
    """What GitHub holds when it matches TEAMS."""
    return {
        "data-mgmt": live_team(repos={"signurlarity": "push"}),
        "diracx-data-mgmt-maintainers": live_team(
            parent="data-mgmt",
            # GitHub keeps the case of a login; teams.toml may not.
            members=["Chaen", "chrisburr", "natthan-pigoux"],
            repos={"diracx": "push"},
            review_assignment=True,
        ),
    }


def diff(live):
    return compare(live, wanted_teams(TEAMS), TEAMS)


class TeamsTest(unittest.TestCase):
    def test_teams_file_is_valid(self):
        teams = tomllib.loads(TEAMS_FILE.read_text())["teams"]
        self.assertEqual(validate(teams), [])

    def test_validate(self):
        errors = validate(
            {
                "a-maintainers": {"members": ["x"]},
                "b-maintainers": {"members": ["x", "X"], "parent": "nowhere"},
                "c-maintainers": {"members": ["x", "y"], "review_assignment": True},
                "d-reviewers": {"members": [], "permission": "write"},
            }
        )
        self.assertEqual(
            errors,
            [
                "a-maintainers: a maintainers team needs at least two members",
                "b-maintainers: parent nowhere is not in teams.toml",
                "c-maintainers: review_assignment needs at least three members",
                "d-reviewers: permission is not one of pull, triage, push, maintain, admin",
            ],
        )

    def test_in_sync(self):
        self.assertEqual(
            diff(in_sync()), {"data-mgmt": [], "diracx-data-mgmt-maintainers": []}
        )

    def test_missing_team(self):
        live = in_sync() | {"diracx-data-mgmt-maintainers": None}
        self.assertEqual(diff(live)["diracx-data-mgmt-maintainers"], ["missing"])

    def test_differences(self):
        live = in_sync()
        live["diracx-data-mgmt-maintainers"] = live_team(
            visible=False,
            members=["chaen", "someone"],
            repos={"diracx": "triage", "DIRAC": "push"},
        )
        self.assertEqual(
            diff(live)["diracx-data-mgmt-maintainers"],
            [
                "parent: live None != teams.toml 'data-mgmt'",
                "review_assignment: live False != teams.toml True",
                "secret team: CODEOWNERS ignores it",
                "member chrisburr: missing",
                "member natthan-pigoux: missing",
                "member someone: not in teams.toml",
                "repo diracx: live triage != teams.toml push",
                "repo DIRAC: push access not in teams.toml",
            ],
        )

    def test_access_inherited_from_the_parent(self):
        # The child is given signurlarity by its parent, on GitHub and in the file.
        teams = {**TEAMS, "diracx-data-mgmt-maintainers": {"parent": "data-mgmt"}}
        teams["diracx-data-mgmt-maintainers"]["repos"] = ["signurlarity"]
        live = in_sync()
        live["diracx-data-mgmt-maintainers"] = live_team(parent="data-mgmt")
        self.assertEqual(
            compare(live, wanted_teams(teams), teams)["diracx-data-mgmt-maintainers"],
            [],
        )

    def test_reviewers_permission(self):
        teams = {"x-reviewers": {"repos": ["diracx"], "permission": "triage"}}
        wanted = wanted_teams(teams)
        self.assertEqual(wanted["x-reviewers"]["repos"], {"diracx": "triage"})
        live = {"x-reviewers": live_team(repos={"diracx": "triage"})}
        self.assertEqual(compare(live, wanted, teams), {"x-reviewers": []})

    def test_parents_first(self):
        self.assertEqual(
            order(TEAMS, ["diracx-data-mgmt-maintainers", "data-mgmt"]),
            ["data-mgmt", "diracx-data-mgmt-maintainers"],
        )


if __name__ == "__main__":
    unittest.main()
