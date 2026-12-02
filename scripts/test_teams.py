"""Tests for the validation and comparison of the teams (no network)."""

import tomllib
import unittest

from teams import (
    MAINTAINERS_FILE,
    TABLE_END,
    TABLE_START,
    TEAMS_FILE,
    areas_table,
    compare,
    compare_board,
    compare_codeowners,
    expand,
    order,
    validate,
    validate_areas,
    wanted_teams,
)

CONFIG = {
    "areas": {
        "data": {"description": "Data management", "repos": ["signurlarity"]},
        "deployment": {"description": "Charts", "team": False},
    },
    "teams": {
        "diracx-data-maintainers": {
            "area": "data",
            "members": ["chaen", "chrisburr", "natthan-pigoux"],
            "repos": ["diracx"],
            "review_assignment": True,
        },
        "diracx-data-reviewers": {
            "area": "data",
            "repos": ["diracx"],
            "permission": "triage",
        },
        "diracx-deployment-maintainers": {
            "area": "deployment",
            "members": ["chaen", "vkuznet"],
            "repos": ["diracx-charts"],
        },
    },
}
TEAMS = {
    name: team
    for name, team in expand(CONFIG).items()
    if name in ("data", "diracx-data-maintainers")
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
        "data": live_team(
            description="Area: data management", repos={"signurlarity": "push"}
        ),
        "diracx-data-maintainers": live_team(
            parent="data",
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
        config = tomllib.loads(TEAMS_FILE.read_text())
        self.assertEqual(validate_areas(config), [])
        self.assertEqual(validate(expand(config)), [])

    def test_maintainers_table_is_up_to_date(self):
        config = tomllib.loads(TEAMS_FILE.read_text())
        table = MAINTAINERS_FILE.read_text().split(TABLE_START)[1].split(TABLE_END)[0]
        self.assertEqual(table.strip(), areas_table(config))

    def test_an_area_team_is_the_parent_of_its_teams(self):
        teams = expand(CONFIG)
        self.assertEqual(
            teams["data"],
            {"description": "Area: data management", "repos": ["signurlarity"]},
        )
        self.assertEqual(teams["diracx-data-maintainers"]["parent"], "data")
        # `team = false`: no team for the area, so no parent either.
        self.assertNotIn("deployment", teams)
        self.assertNotIn("parent", teams["diracx-deployment-maintainers"])

    def test_validate_areas(self):
        errors = validate_areas(
            {
                "areas": {"data": {"description": "x"}, "ui": {}},
                "teams": {
                    "data": {},
                    "x-data-reviewers": {"area": "data"},
                    "x-ui-maintainers": {"area": "ui"},
                    "x-web-maintainers": {"area": "web"},
                },
            }
        )
        self.assertEqual(
            errors,
            [
                "area data: a team has the same name",
                "area data: no maintainers team",
                "area ui: no description",
                "x-web-maintainers: area web is not in teams.toml",
            ],
        )

    def test_areas_table(self):
        self.assertEqual(
            areas_table(CONFIG).splitlines()[2:],
            [
                "| `data` | Data management | `diracx-data-maintainers` |",
                "| `deployment` | Charts | `diracx-deployment-maintainers` |",
            ],
        )

    def test_compare_board(self):
        self.assertEqual(compare_board(["data", "ui"], ["data", "ui"]), [])
        self.assertEqual(
            compare_board(["data-mgmt", "ui"], ["data", "ui"]),
            [
                "area data: not an option of the board",
                "option data-mgmt: not an area of teams.toml",
            ],
        )

    def test_compare_codeowners(self):
        text = """
        # @DIRACGrid/commented-out is ignored
        *       @DIRACGrid/dirac-release-manager @someone
        /data/  @DIRACGrid/diracx-data-maintainers @DIRACGrid/diracx-data-reviewers
        /old/   @DIRACGrid/gone @DIRACGrid/diracx-deployment-maintainers
        """
        teams = expand(CONFIG)
        others = ["dirac-release-manager"]
        self.assertEqual(
            compare_codeowners(text, "DIRACGrid", "diracx", teams, others),
            [
                "diracx-data-reviewers: a reviewers team, its approval would become required",
                "diracx-deployment-maintainers: no write access to diracx, so GitHub ignores it",
                "gone: not in teams.toml",
            ],
        )
        # The team of the area gives its children access to signurlarity.
        self.assertEqual(
            compare_codeowners(
                "* @DIRACGrid/diracx-data-maintainers",
                "DIRACGrid",
                "signurlarity",
                teams,
                others,
            ),
            [],
        )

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
            diff(in_sync()), {"data": [], "diracx-data-maintainers": []}
        )

    def test_missing_team(self):
        live = in_sync() | {"diracx-data-maintainers": None}
        self.assertEqual(diff(live)["diracx-data-maintainers"], ["missing"])

    def test_differences(self):
        live = in_sync()
        live["diracx-data-maintainers"] = live_team(
            visible=False,
            members=["chaen", "someone"],
            repos={"diracx": "triage", "DIRAC": "push"},
        )
        self.assertEqual(
            diff(live)["diracx-data-maintainers"],
            [
                "parent: live None != teams.toml 'data'",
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
        teams = {**TEAMS, "diracx-data-maintainers": {"parent": "data"}}
        teams["diracx-data-maintainers"]["repos"] = ["signurlarity"]
        live = in_sync()
        live["diracx-data-maintainers"] = live_team(parent="data")
        self.assertEqual(
            compare(live, wanted_teams(teams), teams)["diracx-data-maintainers"],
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
            order(TEAMS, ["diracx-data-maintainers", "data"]),
            ["data", "diracx-data-maintainers"],
        )


if __name__ == "__main__":
    unittest.main()
