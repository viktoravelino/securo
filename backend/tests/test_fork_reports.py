"""What the fork adds to upstream's reports (see FORK.md)."""
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.app_clock import app_today
from app.models.category_group import CategoryGroup
from app.services.dashboard_service import get_spending_by_category, get_summary
from app.services.report_service import get_income_expenses_report
from tests.test_dashboard_service import _add_txn, _make_account, _make_category
from tests.test_dashboard_service_coverage import _register_sqlite_to_char


@pytest.mark.asyncio
async def test_spending_by_category_keeps_a_category_with_refunds_larger_than_spending(
    session: AsyncSession, test_user, test_workspace
):
    account = await _make_account(session, test_user.id)
    food = await _make_category(session, test_user.id, "Food")
    fun = await _make_category(session, test_user.id, "Fun")
    today = app_today()
    await _add_txn(session, test_user.id, account.id, 100, "debit", today, category_id=food.id)
    await _add_txn(session, test_user.id, account.id, 111.06, "debit", today, category_id=fun.id)
    await _add_txn(session, test_user.id, account.id, 141.37, "credit", today, category_id=fun.id)

    spending = await get_spending_by_category(session, test_workspace.id, test_user.id)
    by_name = {s.category_name: s for s in spending}
    assert by_name["Fun"].total == pytest.approx(-30.31)
    assert by_name["Fun"].projected_total == pytest.approx(-30.31)
    assert by_name["Fun"].percentage == 0

    summary = await get_summary(session, test_workspace.id, test_user.id)
    assert sum(s.total for s in spending) == pytest.approx(summary.monthly_expenses)


@pytest.mark.asyncio
async def test_trend_composition_has_groups_investments_and_negative_categories(
    session: AsyncSession, test_user, test_workspace
):
    await _register_sqlite_to_char(session)
    group = CategoryGroup(
        id=uuid.uuid4(), user_id=test_user.id, name="Essentials", color="#112233",
    )
    session.add(group)
    account = await _make_account(session, test_user.id)
    food = await _make_category(session, test_user.id, "Food")
    fun = await _make_category(session, test_user.id, "Fun")
    invest = await _make_category(session, test_user.id, "Invest")
    food.group_id = group.id
    invest.treat_as_transfer = True
    await session.commit()
    today = app_today()
    await _add_txn(session, test_user.id, account.id, 80, "debit", today, category_id=food.id)
    await _add_txn(session, test_user.id, account.id, 5, "credit", today, category_id=fun.id)
    await _add_txn(session, test_user.id, account.id, 350, "debit", today, category_id=invest.id)

    report = await get_income_expenses_report(
        session, test_workspace.id, test_user.id, months=1, interval="monthly"
    )
    items = {c.label: (c.group, c.value, c.group_name) for c in report.trend[-1].composition}
    assert items == {
        "Food": ("expenses", 80.0, "Essentials"),
        "Fun": ("expenses", -5.0, None),
        "Invest": ("investments", 350.0, None),
    }
    # The whole-period views keep upstream's rule: no net-negative slice.
    assert "Fun" not in {c.label for c in report.composition}
    assert str(invest.id) not in {c.key for c in report.category_trend}
