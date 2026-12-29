"""The optional real guest runs offline after python -m pwo.python_guest."""
import unittest
from pwo import python_guest as guest
from pwo.common import Stop


@unittest.skipUnless((guest.HOME / guest.BINARY).is_file(), "Install the Python guest for integration tests")
class PythonGuest(unittest.TestCase):
    def test_real_solver_and_process_separation(self):
        program = """
def fit(data, seed):
    import numpy as np
    from scipy.optimize import linprog
    return [float(linprog([-1], [[1]], [data[0][1]]).fun), seed]
def score(state, data):
    return [state, data]
"""
        state = guest.execute(program, 'fit', [[7, 2]], seed=1234)
        self.assertEqual(state, [-2., 1234])
        self.assertEqual(guest.execute(program, 'score', [[7, 4]], state=state), [state, [[7, 4]]])

    def test_denied_permissions_even_through_the_js_bridge(self):
        result = guest.execute("""
def fit(data, seed):
    import js
    from pyodide.ffi import to_js
    names = ['env','sys','run','write','net','ffi']
    return [js.Deno.permissions.querySync(to_js({'name':k},
        dict_converter=js.Object.fromEntries)).state for k in names]
""", 'fit', [])
        self.assertEqual(result, ['denied']*6)

    def test_budget(self):
        with self.assertRaisesRegex(Stop, 'time limit'):
            guest.execute("def fit(data, seed):\n while True: pass", 'fit', [], seconds=.3)
