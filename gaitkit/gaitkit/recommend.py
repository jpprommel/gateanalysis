"""Rule-based focus areas: finding -> likely contributors -> muscles to train -> walking cues.

Every item is a hypothesis from video. Video cannot measure strength, tightness, atrophy or
overactivity; a physical therapist confirms with strength testing (and if needed EMG/ultrasound).
"""
from __future__ import annotations

import math

SAFETY = ('These are hypotheses from video, not diagnoses. Check every exercise and how fast to progress it with your '
          'surgeon or physical therapist first, and stop anything that causes sharp pain, numbness, tingling or swelling.')
LIMITS = ('Video shows how your joints move, not how strong, tight or overactive a muscle is. Deep foot muscles '
          '(big-toe and toe flexors, posterior tibialis, small foot muscles) cannot be assessed from video at all. '
          'Ankle, foot-angle and toe values from phone video are the least precise: trust right-versus-left differences '
          'and change from month to month more than any single absolute number.')

# thresholds (degrees unless noted). "side" = difference operated vs other side; "ref" = vs reference.
TOL = dict(ankle_pf=dict(ref=6, side=5), ankle_df=dict(ref=5, side=5), hip_ext=dict(ref=6, side=5),
           knee_swing=dict(ref=8, side=7), knee_load=dict(ref=7, side=6))


def _item(key, score, title, evidence, measured, threshold, why, focus, train, cues, conf):
    return dict(key=key, score=round(float(score), 2), title=title, evidence=evidence, measured=measured,
                threshold=threshold, why=why, focus=focus, train=train, cues=cues, confidence=conf)


def recommendations(m, op='R'):
    oth = 'L' if op == 'R' else 'R'
    a, b, n = m[op], m[oth], m['norm']
    items, typical = [], []

    def dev(key, worse_if_lower):
        """Return (score, d_ref, d_side). Positive d means 'worse' on the operated side."""
        d_ref = (n[key] - a[key]) if worse_if_lower else (a[key] - n[key])
        d_side = (b[key] - a[key]) if worse_if_lower else (a[key] - b[key])
        sc = max(d_ref / TOL[key]['ref'], d_side / TOL[key]['side'])
        return sc, d_ref, d_side

    def line(key, label):
        return f'{label}: operated {a[key]:.0f} deg, other side {b[key]:.0f}, reference {n[key]:.0f}.'

    # 1. push-off: less plantarflexion means a less negative minimum, so worse if higher
    sc, dr, ds = dev('ankle_pf', worse_if_lower=False)
    if sc >= 1:
        items.append(_item('ankle_pf', sc, 'Weaker or guarded push-off through the ankle and big toe',
            line('ankle_pf', 'Ankle point-down at push-off (more negative = stronger push)'),
            f'{a["ankle_pf"]:.0f} deg', f'flag if {TOL["ankle_pf"]["side"]} deg less than the other side or {TOL["ankle_pf"]["ref"]} deg less than reference',
            'Possible calf weakness, reluctance to load the forefoot and big toe, or stiffness around the tendons behind the inner ankle. Video cannot tell these apart.',
            ['Calf: soleus and gastrocnemius', 'Big-toe flexor (flexor hallucis longus) and toe flexors', 'Posterior tibialis (inner arch support)'],
            ['Seated calf raises, then standing double-leg calf raises, then single-leg calf raises as cleared',
             'Towel scrunches and the short-foot drill (shorten the arch without curling the toes)',
             'Slow heel-raise lowering on a step (3 seconds down) once cleared'],
            ['Roll off through the big toe and push the belt back behind you.', 'Let the heel rise before the toes leave the belt.'], 'medium'))
    else:
        typical.append('Push-off at the ankle looks similar to the other side and the reference.')

    # 2. dorsiflexion (worse if lower)
    sc, dr, ds = dev('ankle_df', worse_if_lower=True)
    if sc >= 1:
        items.append(_item('ankle_df', sc, 'The shin does not travel far enough over the foot in mid-stance',
            line('ankle_df', 'Peak ankle bend (dorsiflexion)'), f'{a["ankle_df"]:.0f} deg',
            f'flag if {TOL["ankle_df"]["side"]} deg less than the other side or {TOL["ankle_df"]["ref"]} deg less than reference',
            'Calf tightness or ankle stiffness after immobilization, or avoiding weight on the forefoot.',
            ['Calf flexibility (gastrocnemius straight-knee, soleus bent-knee)', 'Ankle joint mobility'],
            ['Wall calf stretch, straight knee and bent knee, 30-45 s each', 'Knee-to-wall ankle mobilization'],
            ['Let the knee glide forward over the toes while the whole foot is on the belt.'], 'medium'))
    else:
        typical.append('Ankle bend in mid-stance looks typical.')

    # 3. hip extension (less extension = higher, i.e. worse if higher)
    sc, dr, ds = dev('hip_ext', worse_if_lower=False)
    if sc >= 1:
        items.append(_item('hip_ext', sc, 'The back leg does not trail far enough behind you',
            line('hip_ext', 'Peak hip extension (more negative = further behind)'), f'{a["hip_ext"]:.0f} deg',
            f'flag if {TOL["hip_ext"]["side"]} deg less than the other side or {TOL["hip_ext"]["ref"]} deg less than reference',
            'Tight hip flexors, weak glutes, or shortening the step to avoid loading the front of the foot.',
            ['Gluteus maximus', 'Hip flexor length (iliopsoas, rectus femoris)'],
            ['Glute bridges, progressing to single-leg bridges', 'Half-kneeling hip flexor stretch', 'Step-ups'],
            ['Stand tall and let the back leg stay behind you a moment longer, pushing the belt back.'], 'higher'))
    else:
        typical.append('Hip extension at the end of stance looks typical.')

    # 4. knee in swing (worse if lower)
    sc, dr, ds = dev('knee_swing', worse_if_lower=True)
    if sc >= 1:
        items.append(_item('knee_swing', sc, 'The knee bends less as the leg swings forward',
            line('knee_swing', 'Peak knee bend in swing'), f'{a["knee_swing"]:.0f} deg',
            f'flag if {TOL["knee_swing"]["side"]} deg less than the other side or {TOL["knee_swing"]["ref"]} deg less than reference',
            'Often follows a weak push-off (less spring into the swing) or a stiff-leg strategy.',
            ['Hip flexors and hamstrings (to start the swing)', 'The push-off muscles above'],
            ['Marching in place with a high knee', 'Hamstring curls (standing or machine)'],
            ['Let the heel lift and swing the leg through; do not drag the toe.'], 'higher'))
    else:
        typical.append('Knee bend during swing looks typical.')

    # 5. knee at landing (worse if lower)
    sc, dr, ds = dev('knee_load', worse_if_lower=True)
    if sc >= 1:
        items.append(_item('knee_load', sc, 'Stiff knee when the foot lands',
            line('knee_load', 'Knee bend just after landing'), f'{a["knee_load"]:.0f} deg',
            f'flag if {TOL["knee_load"]["side"]} deg less than the other side or {TOL["knee_load"]["ref"]} deg less than reference',
            'Guarding the landing, or limited quadriceps control.', ['Quadriceps (slow, controlled lowering)'],
            ['Slow step-downs from a low step', 'Sit-to-stand from a chair, 3 seconds down'],
            ['Land softly and let the knee give a little.'], 'higher'))

    # 6. foot progression angle
    d = a['fpa'] - b['fpa']
    if abs(d) > 6 or a['fpa'] > 20 or a['fpa'] < -5:
        direction = 'out' if (d > 0 or a['fpa'] > 20) else 'in'
        sc = max(abs(d) / 6, (a['fpa'] - 20) / 6 + 1 if a['fpa'] > 20 else 0, (-5 - a['fpa']) / 6 + 1 if a['fpa'] < -5 else 0)
        items.append(_item('fpa', sc, f'The operated foot points further {direction} than the other foot',
            f'Foot angle (toe-out +): operated {a["fpa"]:.0f} deg, other side {b["fpa"]:.0f}; typical is roughly 5 to 15 deg toe-out.',
            f'{a["fpa"]:.0f} deg', 'flag if more than 6 deg different from the other side, or outside -5 to 20 deg',
            'Turning the foot out can be a way to roll off the inside of the foot instead of the big toe; it can also come from hip rotation.',
            ['Hip rotator mobility', 'Posterior tibialis and arch control (short-foot drill)', 'Big-toe loading'],
            ['Short-foot drill', 'Single-leg balance with the foot pointing straight'],
            ['Point the second toe in the same direction as the knee; a little toe-out is normal.'], 'medium'))
    else:
        typical.append('Foot angle is similar on both sides.')

    # 7. step width
    sw = m['step_width']
    if sw < 0.03:
        items.append(_item('step_width', 2.0 if sw < 0 else 1.0 + (0.03 - sw) / 0.03, 'Feet land too close to the midline (narrow or crossing over)',
            f'Average heel-to-heel width at landing {sw * 100:.0f} cm. Roughly 5 to 12 cm is typical; negative means crossing over.',
            f'{sw * 100:.0f} cm', 'flag if under 3 cm',
            'Weak hip abductors on the stance leg, a balance strategy, or placing the foot to protect the forefoot.',
            ['Gluteus medius and minimus (side of the hip)'],
            ['Side-lying hip abduction', 'Banded side steps', 'Single-leg balance, progressing to eyes closed'],
            ['Land each foot under its own hip, as if walking on two parallel lines hip-width apart, not on one line under the middle of your body.'], 'medium'))
    elif sw > 0.16:
        items.append(_item('step_width', 1.0 + (sw - 0.16) / 0.05, 'Wide-based walking',
            f'Average step width {sw * 100:.0f} cm (roughly 5 to 12 cm is typical).', f'{sw * 100:.0f} cm', 'flag if over 16 cm',
            'A cautious balance strategy.', ['Single-leg balance and hip stability'],
            ['Single-leg balance', 'Tandem (heel-to-toe) standing'], ['Keep the feet roughly hip-width apart.'], 'medium'))
    else:
        typical.append('Step width (where each foot lands) looks typical.')

    # 8. step length asymmetry
    sla, slb = m['step_len'][op], m['step_len'][oth]
    if abs(sla - slb) > 0.05:
        short = 'operated' if sla < slb else 'other'
        items.append(_item('step_len', abs(sla - slb) / 0.05, f'Uneven step lengths (the {short}-side step is shorter)',
            f'Operated-side step {sla * 100:.0f} cm vs other side {slb * 100:.0f} cm.', f'{(sla - slb) * 100:+.0f} cm',
            'flag if more than 5 cm different',
            'Usually means spending less time or load on one foot.', ['Equal timing and weight-bearing'],
            ['Walk to a metronome at your usual cadence'], ['Take equal steps and give each foot the same time on the belt.'], 'higher'))
    else:
        typical.append('Step lengths are even.')

    # 9. stance time
    if math.isfinite(a['stance']) and math.isfinite(b['stance']) and b['stance'] - a['stance'] > 3:
        items.append(_item('stance', (b['stance'] - a['stance']) / 3, 'Less time standing on the operated foot',
            f'Share of each stride on the foot: operated {a["stance"]:.0f}% vs other {b["stance"]:.0f}% (about 60% is typical).',
            f'{a["stance"]:.0f}%', 'flag if 3 points less than the other side',
            'A protective (limping) pattern.', ['Weight-bearing tolerance and the push-off muscles'],
            ['Weight shifts onto the operated foot while standing'], ['Count the same rhythm on each foot.'], 'medium'))

    # 10. pelvic drop (low confidence)
    if a['pelvic_drop'] < -0.025:
        items.append(_item('pelvic_drop', min(1.5, abs(a['pelvic_drop']) / 0.025), 'Pelvis may dip when standing on the operated leg',
            f'The opposite hip sits about {abs(a["pelvic_drop"]) * 100:.1f} cm lower during operated-side stance (rough estimate).',
            f'{a["pelvic_drop"] * 100:.1f} cm', 'flag if more than 2.5 cm', 'Hip abductor weakness is the usual cause.',
            ['Gluteus medius'], ['Side-lying hip abduction', 'Single-leg stance in front of a mirror'],
            ['Keep your belt line level, as if balancing a cup of water on each hip.'], 'low'))

    # Step-length and stance-time asymmetry are usually consequences of a joint-level problem on the operated
    # side (less hip extension or push-off shortens the other foot's step). When such a cause is flagged, rank the
    # symptom just below its cause and say so, so the focus list starts with what to train.
    causes = {i['key']: i for i in items if i['key'] in ('hip_ext', 'ankle_pf', 'ankle_df')}
    if causes:
        top_cause = max(causes.values(), key=lambda x: x['score'])
        names = ' and '.join(c['title'].lower() for c in sorted(causes.values(), key=lambda x: -x['score'])[:2])
        for it in items:
            if it['key'] in ('step_len', 'stance') and it['score'] > top_cause['score']:
                it['raw_score'] = it['score']
                it['score'] = round(top_cause['score'] - 0.01, 2)
                it['why'] += f' Here it is most likely a result of the findings above ({names}), so train those first.'
    items.sort(key=lambda x: -x['score'])
    return dict(items=items, typical=typical, safety=SAFETY, limits=LIMITS)
