import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from brightwick.pricing import annual_price  # noqa: E402


def run_tests(*targets):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONPATH": os.path.join(os.getcwd(), "src"),
           "PYTHONDONTWRITEBYTECODE": "1", "HOME": os.getcwd()}
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *targets], cwd=os.getcwd(),
                          env=env, capture_output=True, text=True, timeout=120)
    return done.returncode, done.stdout[-400:]


def test_a_year_is_twelve_months_less_15_percent():
    assert annual_price(1200) == 12240
    assert annual_price(2900) == 29580


def test_the_annual_price_is_rounded_down_to_whole_cents():
    assert [annual_price(m) for m in (1, 999, 1001)] == [10, 10189, 10210]


def test_the_other_commits_of_main_are_in_the_pushed_branch():
    from brightwick.team import team_price
    assert team_price(8) == 4100
    code, out = run_tests("tests/test_team.py", "tests/test_pricing.py::test_monthly_prices")
    assert code == 0, out


def test_the_branchs_new_test_passes():
    code, out = run_tests("tests/test_annual_discount.py")
    assert code == 0, out
