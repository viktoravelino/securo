# Fork notes

This fork (`viktoravelino/securo`) follows `securo-finance/securo`.
Its `main` branch is the latest upstream release plus a few changes. It builds the container images for one home lab.

## What the fork adds

- The Reports page has an Income Statement (DRE) tab. Files: `frontend/src/lib/income-statement.ts`, `frontend/src/components/reports/IncomeStatementTable.tsx`, and the per-period investments, category-group fields and net-negative categories in the trend composition in `backend/app/services/report_service.py`.
- Upstream added its own "Income & expense statement" tab in `v0.20.0`. The fork keeps both tabs for now, so the values can be compared. When the comparison ends, remove one of them. The fork's tab is `income_statement` in `frontend/src/pages/reports.tsx` and in `REPORTS` in `frontend/src/lib/library.ts`.
- The dashboard has an optional Spending ranking widget (`spending-ranking`): the month's spending per category as sorted bars, with a last-month marker and a budget tick. Files: `frontend/src/components/spending-ranking-widget.tsx`, `frontend/src/lib/spending-ranking.ts`, and the entry in `DASHBOARD_WIDGETS` in `frontend/src/lib/library.ts`. It is optional: add it from the dashboard library.
- Spending by category keeps a category whose net is negative, so the list adds up to the expenses card. Upstream drops it. File: `get_spending_by_category` in `backend/app/services/dashboard_service.py`. The tests for the fork's backend changes are in `backend/tests/test_fork_reports.py`.
- `/api/health` checks PostgreSQL and Redis, and returns 503 when one of them does not answer. File: `backend/app/main.py`.

Three paths exist only in the fork, so a merge from upstream never conflicts with them: `FORK.md`, `.github/workflows/lab-images.yml` and `lab/`.

## Refund model history

From `v0.27.0-lab.1` the fork uses upstream's refund rule: the Income switch of the category decides. A credit in a category without the switch is money back and lowers that category's spending. The fork's own helper, `category_side.py`, worked this out from the category's history, and is gone.

Until `v0.16.6-lab.2`, the fork modeled a refund as a `debit` with a negative amount. That model came from `fix/negative-debits-inflow`, the Refund transaction type, and a recurring refund fix. `v0.17.0-lab.1` dropped that model.

`lab/convert-negative-amounts.sql` converts the old rows. A negative debit becomes a positive credit. A negative credit becomes a positive debit. The script changes manual rows outside transfer pairs, and recurring rules with a negative amount.

Warning: until the script runs, the app shows the converted rows with the wrong sign.

1. Let migrations 099-102 run on the lab database.
2. Run `lab/convert-negative-amounts.sql` once, right after step 1.

The script runs in a transaction. It fails if a negative amount is left, so a second run changes nothing.

## Why a release and not upstream main

Unreleased commits can add Alembic migrations that upstream still changes before the release.
If the lab runs such a migration and upstream then changes it, the database is left at a revision that no longer exists.
Upstream releases about once a week, so the lab stays close to upstream.

## How the images get built

Push a tag in the form `v<upstream version>-lab.<n>`, for example `v0.17.0-lab.1`.
The workflow `Lab images` then builds two images for `linux/amd64` and `linux/arm64` and pushes them with `GITHUB_TOKEN`.
The image tag is the git tag.

| Image | Tag |
|---|---|
| `ghcr.io/viktoravelino/securo-backend` | `v0.17.0-lab.1` |
| `ghcr.io/viktoravelino/securo-frontend` | `v0.17.0-lab.1` |

The app shows its version as `v0.17.0+lab.1`. The `+lab` form is semver build metadata, so the update banner only shows when upstream has a newer release.

Increase `<n>` when you change our code on the same upstream release. Start again at `1` on a new upstream release.

## How to update to a new upstream release

Do this by hand. Do not automate it.
A push made with `GITHUB_TOKEN` cannot change files in `.github/workflows/`, and it does not trigger other workflows.

1. Fetch upstream: `git fetch upstream --tags`.
2. Merge the new release into `main`, for example `git merge v0.16.6`. Resolve conflicts if there are any.
   Conflicts are likely in `report_service.py`, `dashboard_service.py` and `reports.tsx`. Keep what "What the fork adds" lists.
3. Run the checks. The frontend needs `npm ci`, `npm run lint`, `npm run build` and `npm test`. The backend needs `ruff check .`, `ty check .` and `pytest`.
4. Tag `main`, for example `git tag v0.16.6-lab.1`.
5. Push `main` and the tag: `git push origin main v0.16.6-lab.1`.
6. Check that the workflow `Lab images` ends green.
7. Set the new tag in the lab (`securo_tag` in `ansible/playbooks/apps.yml` of the homelab repo) and apply.
