"""Independent positive and deliberate-fault probes for the orthographic drawing check."""
from copy import deepcopy
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/blender-parts/scripts'))
from drawing_check import check


def drawing():
    spec = dict(pose='road', points_mm={'front': [1100, 770, 300],
                                        'rear': [-1500, 770, 300],
                                        'left': [1100, 770, 0],
                                        'right': [1100, -770, 0],
                                        'top': [0, 0, 1200]}, views={})
    # Explicit independent readings, including opposite handedness and different scales.
    for name, axes, marks in [
        ('side', ['-X', '-Z'], [[450, 450], [1750, 450], [450, 600], [450, 600], [1000, 0]]),
        ('front', ['+Y', '-Z'], [[692.5, 325], [692.5, 325], [692.5, 400], [307.5, 400], [500, 100]]),
        ('rear', ['-Y', '-Z'], [[230, 900], [230, 900], [230, 1200], [1770, 1200], [1000, 0]]),
        ('plan', ['-X', '+Y'], [[900, 1770], [3500, 1770], [900, 1770], [900, 230], [2000, 1000]])]:
        spec['views'][name] = dict(kind='orthographic', axes=axes, reading_px=.5,
                                   marks=dict(zip(spec['points_mm'], marks)))
    spec['views']['hero'] = dict(kind='perspective', pose='deployed')
    return spec


class Drawings(unittest.TestCase):
    def setUp(self):
        self.spec = drawing()
        self.views = self.spec['views']
        self.side = self.views['side']

    def status(self, name='side'):
        return check(self.spec)['views'][name]['status']

    def test_scales(self):
        r = check(self.spec)
        self.assertTrue(r['passed'])
        self.assertEqual(self.status('hero'), 'style only')
        for view, expected in zip(('side', 'front', 'rear', 'plan'), (.5, .25, 1., 1.)):
            self.assertAlmostEqual(r['views'][view]['px_per_mm'], expected)
        self.assertEqual(r['views']['side']['origin_px'], [1000., 600.])

    def test_tracking_limits(self):
        self.side['marks']['front'][1] += 1
        self.assertEqual(self.status(), 'consistent')
        self.side['marks']['front'][1] += .01
        self.assertEqual(self.status(), 'conflict')
        self.spec['tolerance_mm'] = .1
        self.assertEqual(self.status(), 'consistent')

    def test_uniform_scale_only(self):
        for p in self.side['marks'].values():
            p[1] *= 1.02
        self.assertEqual(self.status(), 'conflict')

    def test_single_axis_and_occlusion(self):
        self.side['marks']['front'][0] = None
        self.assertEqual(self.status(), 'consistent')
        for p in self.side['marks'].values():
            p[0] = None
        self.assertEqual(self.status(), 'insufficient')

    def test_missing_and_style_only(self):
        del self.views['plan']
        self.assertEqual(self.status('plan'), 'missing')
        self.views['plan'] = self.views['hero']
        self.assertFalse(check(self.spec)['passed'])

    def test_repeated_front(self):
        self.views['rear'] = deepcopy(self.views['front'])
        self.assertEqual(self.status('rear'), 'check handedness')

    def test_swapped(self):
        self.side['axes'] = ['+X', '-Z']
        self.assertEqual(self.status(), 'conflict')

    def test_pose(self):
        self.side['pose'] = 'another configuration'
        self.assertEqual(self.status(), 'different pose')

    def test_too_little(self):
        self.side['marks'] = {k: self.side['marks'][k] for k in ('rear', 'top')}
        self.assertEqual(self.status(), 'insufficient')

    def test_differing_errors(self):
        self.side['marks']['top'] = [1000, 2, 2]
        self.assertEqual(self.status(), 'consistent')
        self.side['marks']['top'][2] = .25
        self.assertEqual(self.status(), 'conflict')

    def test_schema(self):
        for key, value in [('reading_px', -1.), ('reading_px', math.nan),
                           ('axes', ['-X', '+X']), ('axes', ['+X', 'foo']),
                           ('marks', {'unknown': [0, 0]}), ('marks', {'front': [0, False]})]:
            spec = drawing()
            spec['views']['side'][key] = value
            with self.assertRaises(ValueError):
                check(spec)

    def test_measured_assembly(self):
        self.spec['measured_mm'] = deepcopy(self.spec['points_mm'])
        self.spec['limit_mm'] = .5
        self.assertTrue(check(self.spec)['passed'])
        self.spec['measured_mm']['front'][0] += .4
        self.spec['measured_mm']['front'][2] -= .4
        report = check(self.spec)
        self.assertFalse(report['passed'])
        self.assertEqual(report['shape']['review'], ['front'])
        self.assertEqual(report['shape']['points']['front']['status'], 'drift')

    def test_missing_datum(self):
        self.spec['measured_mm'] = deepcopy(self.spec['points_mm'])
        self.spec['limit_mm'] = dict.fromkeys(self.spec['points_mm'], .5)
        del self.spec['measured_mm']['top']
        self.assertEqual(check(self.spec)['shape']['review'], ['top'])
        del self.spec['limit_mm']['top']
        with self.assertRaises(ValueError):
            check(self.spec)

    def test_exact(self):
        for view in self.views.values():
            view['reading_px'] = 0.
        self.assertTrue(check(self.spec)['passed'])
        self.side['marks']['front'][0] -= .01
        self.assertEqual(self.status(), 'conflict')


if __name__ == '__main__':
    unittest.main(argv=[__file__])
