"""Regression tests for bank lending in the Bank Reserves and Charts examples."""

import importlib

import pytest

IMPLEMENTATIONS = (
    ("examples.bank_reserves.bank_reserves.model", "BankReservesModel", True),
    ("examples.charts.charts.model", "Charts", False),
)


@pytest.fixture(params=IMPLEMENTATIONS, ids=("bank-reserves", "charts"))
def banking_case(request):
    model_module, model_class_name, has_rng = request.param
    module = importlib.import_module(model_module)
    model_class = getattr(module, model_class_name)
    model_options = {"init_people": 0}
    if has_rng:
        model_options["rng"] = 42
    model = model_class(**model_options)
    bank = model.bank

    def person():
        if has_rng:
            return module.Person(model, True, bank, 10)
        return module.Person(model, bank, 10)

    return bank, person


def assert_bank_matches_people(bank, people):
    assert bank.deposits == pytest.approx(sum(person.savings for person in people))
    assert bank.bank_loans == pytest.approx(sum(person.loans for person in people))
    assert bank.reserves == pytest.approx(bank.reserve_percent / 100 * bank.deposits)
    assert bank.bank_to_loan == pytest.approx(
        bank.deposits - bank.reserves - bank.bank_loans
    )
    assert all(person.loans >= 0 for person in people)


def test_withdrawal_recalculates_negative_capacity_and_does_not_lend(banking_case):
    bank, person = banking_case
    borrower = person()
    other_customer = person()
    borrower.savings = 5
    borrower.wallet = -6
    other_customer.savings = 5
    other_customer.loans = 4
    bank.deposits = 10
    bank.bank_loans = 4
    bank.bank_balance()

    borrower.balance_books()

    assert bank.deposits == 5
    assert bank.reserves == pytest.approx(2.5)
    assert bank.bank_loans == 4
    assert bank.bank_to_loan == pytest.approx(-1.5)
    assert borrower.savings == 0
    assert borrower.wallet == -1
    assert borrower.loans == 0
    assert_bank_matches_people(bank, [borrower, other_customer])


def test_partial_lending_is_limited_by_capacity(banking_case):
    bank, person = banking_case
    borrower = person()
    other_customer = person()
    other_customer.savings = 10
    other_customer.loans = 3
    borrower.wallet = -5
    bank.deposits = 10
    bank.bank_loans = 3
    bank.bank_balance()

    borrower.balance_books()

    assert borrower.loans == 2
    assert borrower.wallet == -3
    assert bank.bank_loans == 5
    assert bank.bank_to_loan == 0
    assert_bank_matches_people(bank, [borrower, other_customer])


def test_direct_negative_loan_is_rejected_without_state_changes(banking_case):
    bank, person = banking_case
    borrower = person()
    depositor = person()
    depositor.savings = 10
    borrower.wallet = -5
    bank.deposits = 10
    bank.bank_balance()
    before = (
        borrower.wallet,
        borrower.savings,
        borrower.loans,
        bank.deposits,
        bank.reserves,
        bank.bank_loans,
        bank.bank_to_loan,
    )

    with pytest.raises(ValueError, match="must not be negative"):
        borrower.take_out_loan(-1)

    after = (
        borrower.wallet,
        borrower.savings,
        borrower.loans,
        bank.deposits,
        bank.reserves,
        bank.bank_loans,
        bank.bank_to_loan,
    )
    assert after == before


@pytest.mark.parametrize(
    "amount",
    [float("nan"), float("inf"), float("-inf")],
    ids=("nan", "infinity", "negative-infinity"),
)
def test_non_finite_direct_loan_is_rejected_without_state_changes(banking_case, amount):
    bank, person = banking_case
    borrower = person()
    depositor = person()
    depositor.savings = 10
    borrower.wallet = -5
    bank.deposits = 10
    bank.bank_balance()
    before = (
        borrower.wallet,
        borrower.savings,
        borrower.loans,
        bank.deposits,
        bank.reserves,
        bank.bank_loans,
        bank.bank_to_loan,
    )

    with pytest.raises(ValueError, match="must be finite"):
        borrower.take_out_loan(amount)

    after = (
        borrower.wallet,
        borrower.savings,
        borrower.loans,
        bank.deposits,
        bank.reserves,
        bank.bank_loans,
        bank.bank_to_loan,
    )
    assert after == before


@pytest.mark.parametrize(
    ("wallet", "amount", "message"),
    [
        (-1, 2, "borrower's deficit"),
        (-10, 6, "available bank capacity"),
    ],
)
def test_direct_over_limit_loan_is_rejected_without_state_changes(
    banking_case, wallet, amount, message
):
    bank, person = banking_case
    borrower = person()
    depositor = person()
    depositor.savings = 10
    borrower.wallet = wallet
    bank.deposits = 10
    bank.bank_balance()
    before = (
        borrower.wallet,
        borrower.loans,
        bank.deposits,
        bank.reserves,
        bank.bank_loans,
        bank.bank_to_loan,
    )

    with pytest.raises(ValueError, match=message):
        borrower.take_out_loan(amount)

    after = (
        borrower.wallet,
        borrower.loans,
        bank.deposits,
        bank.reserves,
        bank.bank_loans,
        bank.bank_to_loan,
    )
    assert after == before


def test_zero_capacity_and_zero_amount_are_safe(banking_case):
    bank, person = banking_case
    borrower = person()
    other_customer = person()
    other_customer.savings = 10
    other_customer.loans = 5
    borrower.wallet = -3
    bank.deposits = 10
    bank.bank_loans = 5
    bank.bank_balance()

    borrower.balance_books()
    assert borrower.loans == 0
    assert borrower.wallet == -3
    assert bank.bank_to_loan == 0
    borrower.take_out_loan(0)
    assert borrower.loans == 0
    assert borrower.wallet == -3
    assert_bank_matches_people(bank, [borrower, other_customer])


@pytest.mark.parametrize("wallet", [0, 4], ids=("zero-wallet", "positive-wallet"))
def test_zero_amount_with_nonnegative_wallet_is_a_no_op(banking_case, wallet):
    bank, person = banking_case
    borrower = person()
    other_customer = person()
    other_customer.savings = 10
    borrower.wallet = wallet
    bank.deposits = 10
    bank.bank_balance()
    before = (
        borrower.wallet,
        borrower.savings,
        borrower.loans,
        bank.deposits,
        bank.reserves,
        bank.bank_loans,
        bank.bank_to_loan,
    )

    borrower.take_out_loan(0)

    after = (
        borrower.wallet,
        borrower.savings,
        borrower.loans,
        bank.deposits,
        bank.reserves,
        bank.bank_loans,
        bank.bank_to_loan,
    )
    assert after == before
    assert_bank_matches_people(bank, [borrower, other_customer])


def test_exact_capacity_boundary_is_lent(banking_case):
    bank, person = banking_case
    borrower = person()
    other_customer = person()
    other_customer.savings = 10
    other_customer.loans = 3
    borrower.wallet = -2
    bank.deposits = 10
    bank.bank_loans = 3
    bank.bank_balance()

    borrower.balance_books()

    assert borrower.loans == 2
    assert borrower.wallet == 0
    assert bank.bank_loans == 5
    assert bank.bank_to_loan == 0
    assert_bank_matches_people(bank, [borrower, other_customer])


def test_repeated_transactions_keep_derived_values_current(banking_case):
    bank, person = banking_case
    borrower = person()
    other_customer = person()
    borrower.wallet = -3
    other_customer.savings = 10
    other_customer.loans = 3
    bank.deposits = 10
    bank.bank_loans = 3
    bank.bank_balance()

    borrower.balance_books()
    assert borrower.loans == 2
    assert borrower.wallet == -1
    assert_bank_matches_people(bank, [borrower, other_customer])

    other_customer.wallet = 4
    other_customer.balance_books()
    assert other_customer.savings == 11
    assert other_customer.loans == 0
    assert_bank_matches_people(bank, [borrower, other_customer])

    borrower.wallet = 3
    borrower.balance_books()
    assert borrower.loans == 0
    assert_bank_matches_people(bank, [borrower, other_customer])
