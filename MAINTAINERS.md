# Maintainers

The DIRACGrid code is split into areas. Each area has a team of maintainers per stack (DIRAC, DiracX, Pilot). The teams and their members are listed in [`teams.toml`](teams.toml).

## Areas

<!-- areas: written by scripts/teams.py docs, edit teams.toml instead -->

| Area | What it covers | Teams |
|---|---|---|
| `core` | Everything no other area claims: authentication, configuration, databases, tasks, clients, the extension mechanism | `dirac-core-maintainers`, `diracx-core-maintainers` |
| `compute-backend` | Jobs, pilots and the interface to computing resources: the DIRAC workload management, the DiracX jobs and compute backend, the Pilot, interCEde | `dirac-compute-backend-maintainers`, `diracx-compute-backend-maintainers`, `pilot-maintainers` |
| `data` | Data and request management, signurlarity | `dirac-data-maintainers`, `diracx-data-maintainers` |
| `resources` | Resource status | `dirac-resources-maintainers`, `diracx-resources-maintainers` |
| `transformations` | Productions and transformations | `dirac-transformations-maintainers`, `diracx-transformations-maintainers` |
| `obs-analytics` | Accounting, monitoring, telemetry and analytics | `dirac-obs-analytics-maintainers`, `diracx-obs-analytics-maintainers` |
| `ui` | Web applications, command line and documentation tooling. The content of the documentation belongs to the area it describes. | `dirac-ui-maintainers`, `diracx-ui-maintainers` |
| `deployment` | The DiracX charts and container images | `diracx-deployment-maintainers` |

<!-- areas: end -->

The areas are the values of the `Area` field of the [development planning board](https://github.com/orgs/DIRACGrid/projects/30). `scripts/teams.py diff` reports any difference between the two.

Workflows, releases and the configuration of the organization are not an area: they belong to the release managers (`dirac-release-manager`).

An area that spans several stacks also has a team named after the area, for example `@DIRACGrid/data`. It has no members of its own: mentioning it notifies the maintainers of that area in every stack. It owns the libraries the stacks share (interCEde, signurlarity).

## What maintainers do

- Review the pull requests in their area. The `CODEOWNERS` file of each repository names the team for each path, GitHub requests its review, and the approval of one of its members is required to merge.
- Give a first answer within 3 working days.
- Triage the issues of their area.
- Keep the documentation of their area up to date.
- Take part in the design decisions (ADRs) that affect their area.

Anyone can review any pull request, and such reviews are welcome: this is how one becomes a maintainer.

## Reviewers

Some areas also have a `-reviewers` team. Its members are asked for a review, but their approval is not the one required to merge. It is a good place to start in an area.

`diracx-reviewers` is the same for the whole DiracX stack. Anyone who wants to review DiracX pull requests can join it: open a pull request that adds your GitHub login to the team in `teams.toml`.

## Becoming a maintainer

1. Contribute to the area for some time. As a guide: about 5 merged pull requests and 5 reviews of other people's pull requests in the area over the last 6 months.
2. You, or a maintainer of the team, open a pull request that adds your GitHub login to the team in `teams.toml`.
3. The pull request is merged when a maintainer of that team and a release manager approve it, and nobody objects within one week.
4. An owner of the organization applies the change (see below).

## Stepping down

Open a pull request that removes your login, at any time and without giving a reason.

A maintainer with no activity in the area for 12 months is asked whether they want to stay. Without an answer, an owner opens the pull request that removes them. They are welcome back later, through the same steps as above.

## Who manages the teams

The owners of the organization. `teams.toml` is the reference: nobody edits a team on GitHub directly. A change to the file needs the approval of a release manager, like every change in this repository, and an owner then applies it with `scripts/teams.py` (see the [README](README.md#maintainer-teams)).

The owners also make sure that every maintainers team keeps at least two members, because the author of a pull request cannot approve it.
