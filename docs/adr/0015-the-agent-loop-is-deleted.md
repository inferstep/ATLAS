# ADR 0015: The 3.x agent loop is deleted

Status: Accepted 2026-12, revised 2026-12. RFC: #1222

## Context
The 3.x agent loop is the program inside the ATLAS proxy that does a complete task itself. It builds
the prompt, calls the model, runs each tool on the workspace of the user, and repeats.
[ADR 0013](0013-atlas-is-an-endpoint.md) makes ATLAS an endpoint. The client then owns the tools, the
workspace, the permissions and the repeat. The loop does the same work a second time inside ATLAS.

- The loop and its tools are 34 files with 17,031 lines, and 59 test files.
- The loop has 16 tools of its own and the routes `/v1/agent`, `/v1/permission`, `/cancel` and
  `/workspace`.
- Code that stays but is not the product must still pass each check, and each refactor must carry it.

## Decision
1. The loop, its tools, its permissions and its routes are deleted. They are not frozen and not kept
   as a reference client.
2. The deletion is one series of pull requests. It runs together with the removal of the Geometric
   Lens ([ADR 0014](0014-the-lens-is-removed.md)), after the endpoint passes the acceptance of
   Phase 2 (item 2.8).
3. Nothing is deleted before Gate G0.
4. From Gate G0 to that series, the loop code is frozen: it gets security fixes only.
5. Each removal is one pull request with one purpose.
6. After the series, the `main` branch of release 4.0 holds no removed code. The git history and the
   3.1.x tags keep it.
7. The V3 pipeline stays ([ADR 0017](0017-one-turn-is-one-v3-run.md)). The terminal interface and the
   two editor extensions stay as clients of the endpoint, and they lose their code that drives the
   loop ([ADR 0023](0023-interfaces-are-optional-clients.md)).

The options that lost:

- Freeze the loop and the terminal interface, and delete the extensions. The frozen loop stops
  without the lens, so this option needs code changes and new recordings in code that release 4.0
  does not use.
- Freeze all three. The same cost, and the extensions stay as code that nobody tests against a live
  server.
- Delete all three. The project owner decided that the terminal interface and the extensions
  continue.
- Delete the loop at once. Until the endpoint passes the acceptance of Phase 2, `dev` keeps the 3.x
  path and its nightly run.

Part 6, section 6.3, gives the inventory and the reason for deleting the loop.
Part 8, section 8.8, lists the work in item 2.8.
[Request for comment #1222](https://github.com/inferstep/ATLAS/issues/1222)

## Consequences
- The routes of the loop leave. The public interface is in [ADR 0022](0022-the-public-interface.md).
- The permission questions move to the client.
- A user who wants the loop uses a 3.1.x release. That release is the way back.
- The proxy becomes much smaller.
- Gate G0 gave NO DIFFERENCE, and this record is accepted. See the
  [Gate G0 report](../reports/p0-5-first-round.md).
- Result: the pull requests of [#1146](https://github.com/inferstep/ATLAS/issues/1146) did the series: [#1682](https://github.com/inferstep/ATLAS/pull/1682), [#1685](https://github.com/inferstep/ATLAS/pull/1685), [#1698](https://github.com/inferstep/ATLAS/pull/1698), [#1715](https://github.com/inferstep/ATLAS/pull/1715), [#1718](https://github.com/inferstep/ATLAS/pull/1718), [#1719](https://github.com/inferstep/ATLAS/pull/1719), [#1720](https://github.com/inferstep/ATLAS/pull/1720), [#1723](https://github.com/inferstep/ATLAS/pull/1723), [#1724](https://github.com/inferstep/ATLAS/pull/1724), [#1728](https://github.com/inferstep/ATLAS/pull/1728), [#1731](https://github.com/inferstep/ATLAS/pull/1731), [#1733](https://github.com/inferstep/ATLAS/pull/1733), [#1735](https://github.com/inferstep/ATLAS/pull/1735), [#1742](https://github.com/inferstep/ATLAS/pull/1742), [#1743](https://github.com/inferstep/ATLAS/pull/1743), [#1744](https://github.com/inferstep/ATLAS/pull/1744), [#1753](https://github.com/inferstep/ATLAS/pull/1753), [#1754](https://github.com/inferstep/ATLAS/pull/1754), [#1759](https://github.com/inferstep/ATLAS/pull/1759).
  The Name guard (`scripts/ci/name_guard.py`) fails a change that brings a removed name back.
