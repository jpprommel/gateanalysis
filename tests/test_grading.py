import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'walking')]
from make_summary import final_grade  # noqa: E402
from summarize import grade  # noqa: E402

SIX = [11, 9, 12, 10, 14, 11]


def test_solid_needs_every_check():
    assert grade(SIX, [10, 9], 2) == (6, 'solid')
    assert grade(SIX, [10, None], 2)[1] == 'provisional'      # a missing check never upgrades a result
    assert grade(SIX, [10, -1], 2)[1] == 'no'
    assert grade([1, 1, 1, 1, 1, 1], [1, 1], 2)[1] == 'no'    # too small
    assert grade([5, 5, 5, 5, -5, -5], [1, 1], 1)[1] == 'no'  # two walks disagree
    assert grade([9, 9], [9, 9], 2)[1] == 'no'                # too few walks


def test_second_body_model_can_only_downgrade():
    m = dict(status='solid', mean=-5.0)
    assert final_grade(m, None) == 'Solid'
    assert final_grade(m, [-5, -4, -6, -5, -5, -4]) == 'Solid'
    assert final_grade(m, [-2] * 6) == 'Depends on the body model'
    assert final_grade(m, [1] * 6) == 'Depends on the body model'
    assert final_grade(dict(status='no', mean=-5.0), [-5] * 6) == 'Not consistent'
    assert final_grade(dict(status='no', mean=-5.0, R_minus_L={'a': -5, 'b': -5}), None) == 'Too few walks'
    assert final_grade(dict(status='provisional', mean=-5.0), [-5] * 6) == 'Provisional'
