"""The domains the upkeep runs tend, and the budget one firing shares (ADR-0384 §1:3, §3:4, §10).

The jobs that tended a domain, the scheduled tidy-up, the matters pass and the
reconsideration, are removed while ADR-0416 stands (§3:1, §5:1), their cases with them.
What a tidy-up does with the domain it is handed is in ``test_story_tidy_up.py`` and
``test_upkeep_sight.py``. The constants and the budget stay in ``upkeep.py``, for the later
lane ADR-0416 §10 leaves them to, and keep their cases here.
"""

from __future__ import annotations

from datetime import timedelta

from ai_assistant.core.types import RecordHome
from ai_assistant.orchestration.upkeep import RECONSIDERED, UPKEEP_DOMAINS, FiringBudget


class _Clock:
    """A monotonic clock the case moves by hand."""

    def __init__(self) -> None:
        self.at = 100.0

    def __call__(self) -> float:
        return self.at


def test_a_hub_with_one_person_has_two_domains_the_owners_first() -> None:
    """§1:3: the owner's domain and the hub's shared things, tended in that order."""
    assert (RecordHome.owners(), RecordHome.shared()) == UPKEEP_DOMAINS


def test_the_reconsideration_tends_the_owners_domain_alone() -> None:
    """§3:4: a held notification of another domain is left to the decision on whom it goes to."""
    assert RecordHome.owners() == RECONSIDERED


def test_a_budget_no_run_started_is_never_spent() -> None:
    """A firing whose runs find nothing to do spends none of its budget."""
    clock = _Clock()
    budget = FiringBudget(timedelta(seconds=1), clock=clock)

    clock.at += 10

    assert budget.spent() is False


def test_a_started_budget_is_spent_once_its_time_has_passed() -> None:
    clock = _Clock()
    budget = FiringBudget(timedelta(seconds=1), clock=clock)
    budget.start()

    clock.at += 0.5
    assert budget.spent() is False
    clock.at += 0.5
    assert budget.spent() is True


def test_a_later_run_starting_the_budget_does_not_move_it() -> None:
    """The firing's runs share one budget: the second run's start leaves the first's."""
    clock = _Clock()
    budget = FiringBudget(timedelta(seconds=1), clock=clock)
    budget.start()
    clock.at += 2

    budget.start()

    assert budget.spent() is True


async def test_with_no_clock_it_measures_on_the_running_loop() -> None:
    budget = FiringBudget(timedelta(0))

    assert budget.spent() is False
    budget.start()
    assert budget.spent() is True
