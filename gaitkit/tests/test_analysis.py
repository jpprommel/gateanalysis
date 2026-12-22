"""Analysis and recommendation behaviour on synthetic sessions with known planted faults."""
import numpy as np
import pytest

from conftest import PLANTED, analyze, keys, make_session

JOINT_METRICS = ('hip_ext', 'knee_load', 'knee_swing', 'ankle_df', 'ankle_pf')


def test_planted_right_faults_are_flagged_and_lead_the_ranking(faulted_R):
    k = keys(faulted_R)
    assert PLANTED <= set(k), f'missing planted findings: {PLANTED - set(k)}'
    assert k[0] in PLANTED, f'top finding should be a planted cause, got {k[0]}'
    fpa = next(i for i in faulted_R['recommendations']['items'] if i['key'] == 'fpa')
    assert 'further out' in fpa['title']
    sw = next(i for i in faulted_R['recommendations']['items'] if i['key'] == 'step_width')
    assert 'under its own hip' in ' '.join(sw['cues'])           # the foot-placement cue
    assert any('Gluteus medius' in f for f in sw['focus'])


def test_planted_values_are_recovered(faulted_R):
    R, L = faulted_R['metrics']['R'], faulted_R['metrics']['L']
    assert R['fpa'] == pytest.approx(16, abs=1.5) and L['fpa'] == pytest.approx(7, abs=1.5)
    assert R['ankle_pf'] - L['ankle_pf'] == pytest.approx(8, abs=2.0)
    assert R['hip_ext'] - L['hip_ext'] == pytest.approx(6, abs=1.5)
    assert faulted_R['step_width'] == pytest.approx(0.02, abs=0.01)
    assert R['n_strides'] >= 10 and L['n_strides'] >= 10


def test_symptom_ranked_below_its_cause(faulted_R):
    items = faulted_R['recommendations']['items']
    sl = next((i for i in items if i['key'] == 'step_len'), None)
    if sl is not None:
        causes = [i for i in items if i['key'] in ('hip_ext', 'ankle_pf', 'ankle_df')]
        assert sl['score'] < max(c['score'] for c in causes)
        assert 'train those first' in sl['why']


def test_left_operated_mirrors_right(sess_dir, faulted_R):
    s = make_session(sess_dir / 'faultL', '--faults', 'L', '--duration', '20', '--no-video')
    code, res, log = analyze(s, '--no-video', '--op', 'L')
    assert code == 0, log
    assert res['operated_side'] == 'L'
    assert set(keys(res)) == set(keys(faulted_R))
    for k in JOINT_METRICS + ('fpa',):
        assert res['metrics']['L'][k] == pytest.approx(faulted_R['metrics']['R'][k], abs=1.5), k
        assert res['metrics']['R'][k] == pytest.approx(faulted_R['metrics']['L'][k], abs=1.5), k


def test_no_fault_gives_no_high_priority_flags(sess_dir):
    s = make_session(sess_dir / 'clean', '--faults', 'none', '--duration', '20', '--no-video')
    code, res, log = analyze(s, '--no-video')
    assert code == 0, log
    high = [(i['key'], i['score']) for i in res['recommendations']['items'] if i['score'] > 1.2]
    assert not high, high
    assert res['quality']['level'] == 'good'


@pytest.mark.parametrize('flags,word', [(('--mm',), 'millimetres'), (('--zup',), 'Y-up'), (('--zup', '--mm'), 'millimetres')])
def test_units_and_axes_are_converted(sess_dir, faulted_R, flags, word):
    s = make_session(sess_dir / ('conv' + ''.join(flags)), '--faults', 'R', '--duration', '20', '--no-video', *flags)
    code, res, log = analyze(s, '--no-video', '--mot', 'none.mot') if False else analyze(s, '--no-video')
    assert code == 0, log
    if '--zup' in flags:   # header says mm in the mm-only case (converted by read_trc); otherwise a note explains it
        assert any(word in n for n in res['notes']), res['notes']
    for k in ('fpa',):
        assert res['metrics']['R'][k] == pytest.approx(faulted_R['metrics']['R'][k], abs=1.0)
    assert res['step_width'] == pytest.approx(faulted_R['step_width'], abs=0.01)
    assert res['hip_height'] == pytest.approx(faulted_R['hip_height'], abs=0.02)


@pytest.mark.parametrize('gap', [10, 40])
def test_tracking_gaps_are_tolerated(sess_dir, gap):
    s = make_session(sess_dir / f'gap{gap}', '--faults', 'R', '--duration', '20', '--no-video', '--gap', str(gap))
    code, res, log = analyze(s, '--no-video')
    assert code == 0, log
    assert 'ankle_pf' in keys(res)


def test_slow_walking_strides_are_counted(sess_dir):
    s = make_session(sess_dir / 'slow', '--faults', 'R', '--duration', '30', '--stride', '1.6', '--no-video')
    code, res, log = analyze(s, '--no-video')
    assert code == 0, log
    assert res['metrics']['R']['stride_t'] == pytest.approx(1.6, abs=0.05)
    assert res['metrics']['R']['n_strides'] >= 10


def test_too_short_clip_fails_with_a_clear_message(sess_dir):
    s = make_session(sess_dir / 'short', '--faults', 'R', '--duration', '3', '--no-video')
    code, res, log = analyze(s, '--no-video')
    assert code == 2
    assert 'usable strides' in log and 'Traceback' not in log


def test_mot_and_planar_angles_agree(sess_dir, faulted_R):
    s = make_session(sess_dir / 'nomot', '--faults', 'R', '--duration', '20', '--no-video', '--no-mot')
    code, res, log = analyze(s, '--no-video')
    assert code == 0, log
    assert 'planar' in res['angle_source'].lower()
    assert 'OpenSim' in faulted_R['angle_source']
    for side in 'RL':
        for k in JOINT_METRICS:
            assert res['metrics'][side][k] == pytest.approx(faulted_R['metrics'][side][k], abs=3.0), (side, k)


def test_missing_markers_error_is_clear(tmp_path):
    from gaitkit.analysis import read_trc, InputError
    p = tmp_path / 'bad.trc'
    p.write_text('PathFileType\t4\t(X/Y/Z)\tbad.trc\nDataRate\tCameraRate\tNumFrames\tNumMarkers\tUnits\n60\t60\t2\t1\tm\n'
                 'Frame#\tTime\tNose\t\t\n\t\tX1\tY1\tZ1\n\n1\t0\t0\t1\t0\n2\t0.01\t0\t1\t0\n')
    with pytest.raises(InputError, match='missing markers'):
        read_trc(p)
