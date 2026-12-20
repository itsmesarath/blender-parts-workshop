"""Check marked orthographic views against measured 3D points in mm. Standard library only."""
import argparse
import itertools
import json
import math
from pathlib import Path
import sys


def number(value, positive=False):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or positive and value < 0):
        raise ValueError(f'Invalid measurement {value!r}')
    return float(value)


def axis(token):
    if not isinstance(token, str) or token not in ('+X', '-X', '+Y', '-Y', '+Z', '-Z'):
        raise ValueError('Specify the signed world axes for pixel right and down')
    return 'XYZ'.index(token[1]), 1 if token[0] == '+' else -1


def fit_view(points, view, model_mm=0.):
    """Fit one positive scale and a translation. Never fit a separate X/Y stretch."""
    if view['kind'] == 'perspective':
        return dict(status='style only')
    if view['kind'] != 'orthographic':
        raise ValueError('Specify orthographic or perspective')
    right, down = map(axis, view['axes'])
    if right[0] == down[0]:
        raise ValueError('The two view axes must be different')
    error = number(view['reading_px'], True)
    margin = number(model_mm, True)
    rows = [[], []]
    for name, xy in view['marks'].items():
        if name not in points or len(xy) not in (2, 3):
            raise ValueError(f'Unknown or malformed mark {name}')
        uncertainty = number(xy[2], True) if len(xy) == 3 else error
        for n, (index, sign) in enumerate((right, down)):
            if xy[n] is not None:
                rows[n].append((name, sign * points[name][index], number(xy[n]), uncertainty))

    # Intersect the permitted scales for every ordered pair on each measured axis.
    # Pixel i lies within e_i + scale * margin of offset + scale * model_i.
    # All offset intervals must overlap. In 1D pairwise overlap suffices.
    lo, hi = 0., math.inf
    low_pair = high_pair = conflict = None
    anchored = [False, False]
    for n, row in enumerate(rows):
        for (a, x, p, u), (b, y, q, v) in itertools.permutations(row, 2):
            span = x - y + 2. * margin
            extent = p - q - u - v
            if span > 0 and extent / span > lo:
                lo, low_pair = extent / span, [a, b, view['axes'][n]]
            if span < 0 and extent / span < hi:
                hi, high_pair = extent / span, [a, b, view['axes'][n]]
            if span == 0 and extent > 1e-8:
                conflict = [a, b, view['axes'][n]]
            if x - y > 2. * margin and extent > 0:
                anchored[n] = True
    bounds = dict(low=low_pair, high=high_pair, coincident=conflict)
    if conflict or hi <= 0 or lo > hi + 1e-10 * max(1., hi):
        return dict(status='conflict', limiting_pairs=bounds)
    names = {p[0] for row in rows for p in row}
    distinct = {tuple(points[name]) for name in names}
    if (not all(anchored) or len(distinct) < 3 or not math.isfinite(hi) or lo <= 0
            or sum(map(len, rows)) < 5):
        return dict(status='insufficient', reason='Measure a span on each axis and an independent third mark')

    hi = max(hi, lo)  # Roundoff when two exact observations share a bound.
    # At the midpoint of the allowed scale range, find a compatible origin on both axes.
    scale = .5 * (lo + hi)
    offsets, residuals = [], {}
    for n, row in enumerate(rows):
        edges = [(p - scale*x, u + margin*scale) for _, x, p, u in row]
        centre = .5 * (max(c - e for c, e in edges) + min(c + e for c, e in edges))
        offsets.append(centre)
        for name, x, p, uncertainty in row:
            residuals.setdefault(name, [None, None])[n] = p - (centre + scale*x)
    return dict(status='consistent', px_per_mm=scale, interval=[lo, hi], origin_px=offsets,
                residuals_px=residuals, limiting_pairs=bounds)


def check(spec):
    """Collect all conflicts. Missing projections or marks cannot pass a measurement check."""
    pose = spec['pose']
    if not isinstance(pose, str) or not pose.strip():
        raise ValueError('State the pose of the measured assembly')
    points = {}
    for name, xyz in spec['points_mm'].items():
        if not name or len(xyz) != 3:
            raise ValueError(f'Invalid 3D point {name}')
        points[name] = list(map(number, xyz))
    needed = spec.get('required', ['side', 'plan', 'front', 'rear'])
    if (not isinstance(needed, list) or not needed or len(set(needed)) != len(needed)
            or not all(isinstance(s, str) and s.strip() for s in needed)):
        raise ValueError('List each required projection once')
    fitted = {}
    for name, view in spec['views'].items():
        if view.get('pose', pose) != pose and view['kind'] != 'perspective':
            fitted[name] = dict(status='different pose')
        else:
            fitted[name] = fit_view(points, view, spec.get('tolerance_mm', 0.))
    for name in needed:
        fitted.setdefault(name, dict(status='missing'))
    if {'side', 'plan', 'front', 'rear'} <= set(needed):
        # The two ends must be opposed. Three genuinely different projection
        # planes are needed to distinguish width, length and height.
        order = ['side', 'plan', 'front', 'rear']
        if all(fitted[k]['status'] == 'consistent' for k in order):
            views = [spec['views'][k]['axes'] for k in order]
            planes = [frozenset(axis(t)[0] for t in frame) for frame in views]
            if len(set(planes[:3])) != 3 or planes[2] != planes[3]:
                fitted['plan']['status'] = 'check view planes'
            if (axis(views[2][1]) != axis(views[3][1])
                    or axis(views[2][0])[1] == axis(views[3][0])[1]):
                fitted['rear']['status'] = 'check handedness'
    failed = [k for k, v in fitted.items()
              if v['status'] != 'consistent' and (k in needed or v['status'] != 'style only')]
    result = dict(pose=pose, passed=not failed, review=failed, views=fitted)
    if 'measured_mm' in spec:
        result['shape'] = compare_points(points, spec['measured_mm'], spec['limit_mm'])
        if not result['shape']['passed']:
            result['passed'] = False
            result['review'].append('shape')
    return result


def compare_points(locked, measured, tolerance_mm):
    """Report 3D drift in the original frame for protected points or fixed section samples."""
    if not locked:
        raise ValueError('Provide reference points')
    if not isinstance(tolerance_mm, dict):
        tolerance_mm = dict.fromkeys(locked, number(tolerance_mm, True))
    if set(tolerance_mm) != set(locked):
        raise ValueError('Provide a tolerance for every locked landmark')
    failures, result = [], {}
    for name, reference in locked.items():
        limit = number(tolerance_mm[name], True)
        if len(reference) != 3:
            raise ValueError(f'Expected an XYZ point for {name}')
        origin = list(map(number, reference))
        if name not in measured:
            failures.append(name)
            result[name] = dict(status='missing')
            continue
        if len(measured[name]) != 3:
            raise ValueError(f'Expected an XYZ point for {name}')
        delta = [number(a)-b for a, b in zip(measured[name], origin)]
        error = math.hypot(*delta)
        if error > limit:
            failures.append(name)
        result[name] = dict(delta_mm=delta, distance_mm=error, tolerance_mm=limit,
                            status='drift' if error > limit else 'within tolerance')
    return dict(passed=not failures, review=failures, points=result)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('measurements', type=Path)
    parser.add_argument('--out', type=Path, help='New JSON file, otherwise stdout')
    args = parser.parse_args(argv)
    try:
        result = check(json.loads(args.measurements.read_text(encoding='utf-8-sig')))
        text = json.dumps(result, indent=2, allow_nan=False) + '\n'
        if args.out:
            with args.out.open('x', encoding='utf-8') as stream:
                stream.write(text)
        else:
            print(text, end='')
        return 0 if result['passed'] else 1
    except (OSError, KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    status = main(args)
    if status:
        raise SystemExit(status)
