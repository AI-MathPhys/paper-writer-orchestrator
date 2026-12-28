"""Offline physics probe. No external models or unpublished source files are needed."""
import importlib.util
from fractions import Fraction
from itertools import product
from pathlib import Path
import unittest
import numpy as np

EXAMPLE = Path(__file__).resolve().parents[1]/"examples/quantum-stopping"


def module(name):
    spec = importlib.util.spec_from_file_location(name,EXAMPLE/(name+".py"))
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


probe = module("monitor")


class QuantumStopping(unittest.TestCase):
    def test_single_monitor_and_unrelated_word_expansion(self):
        ops,w = probe.qubit()
        rows = list(probe.monitor(ops,w,10))
        self.assertEqual(len(rows),10)
        self.assertEqual(rows[0],(1,0.,2))
        self.assertAlmostEqual(rows[1][1],0.0710826733340685,places=12)
        self.assertEqual(max(r for _,_,r in rows),3)
        words = [np.eye(2)]
        for n,p,r in rows[:6]:
            words = [k@word for k in ops for word in words]
            j = probe.choi(words)
            B = np.kron(np.eye(2),w)
            residual = j-p*B
            self.assertAlmostEqual(np.linalg.eigvalsh(residual)[0],0.,places=12)
            self.assertEqual(np.linalg.matrix_rank(residual,tol=1e-10),r)
            self.assertLess(np.linalg.eigvalsh(residual-1e-6*B)[0],0.)

    def test_complex_nonminimal_dilation_and_mean(self):
        w = np.array([[.5,.2j],[-.2j,.5]])
        vals,u = np.linalg.eigh(w)
        reset = [np.sqrt(vals[j])*np.outer(u[:,j],e) for j in range(2) for e in np.eye(2)]
        a = .6
        ks = [np.sqrt(a)*np.eye(2)]+[1j*np.sqrt(1-a)*k for k in reset]
        rows = list(probe.monitor(ks,w,12))
        np.testing.assert_allclose([p for _,p,_ in rows],1-a**np.arange(1,13),atol=1e-12)
        self.assertAlmostEqual(1+sum(1-p for _,p,_ in rows)+a**13/(1-a),1/(1-a))
        self.assertEqual(list(probe.monitor(reset,w,5)),[(1,1.,0)])

    def test_periodic_chain_and_wrong_stationary_state(self):
        w = np.eye(2)/2
        self.assertTrue(all(p==0 for _,p,_ in probe.monitor([np.array([[0,1],[1,0]])],w,5)))
        with self.assertRaises(AssertionError):
            list(probe.monitor(probe.qubit()[0],w,2))

    def test_private_memory_exact_and_independent_partial_transpose(self):
        self.assertEqual(probe.private_witness(),(Fraction(169,112),Fraction(3,325)))
        ops,w = probe.qubit()
        f = np.stack([(j@i).T.ravel() for i,j in product(ops,repeat=2)],axis=1)
        inv = np.linalg.inv(f)
        m = inv@np.kron(np.eye(2),w)@inv.T
        pt = m.reshape(2,2,2,2).transpose(0,3,2,1).reshape(4,4)
        self.assertAlmostEqual(np.linalg.eigvalsh(pt)[0],-169/112)
        self.assertGreater(np.linalg.eigvalsh(np.eye(4)-m/16)[0],0.)

    def test_parallel_family_and_independent_filter(self):
        for k in range(1,13):
            n = 4*k*2**k
            self.assertGreater(probe.filtered_ratio(n)**k,2**k-1)
        for n in (2,8,32,64):
            s,t = 1/(n*np.sqrt(2)),1/np.sqrt(2)
            ops = [np.diag(np.sqrt([1-s*s,1-t*t])),np.array([[0,t],[s,0]])]
            w = np.diag([t*t,s*s])/(s*s+t*t)
            f = np.stack([(j@i).T.ravel() for i,j in product(ops,repeat=2)],axis=1)
            g = np.diag([n,np.sqrt(n),np.sqrt(n),1])@np.linalg.inv(f)
            m = g@np.kron(np.eye(2),w)@g.T
            bell = np.array([1.,0,0,-1])
            self.assertAlmostEqual(bell@m@bell/np.trace(m),float(probe.filtered_ratio(n)))

    @unittest.skipUnless(importlib.util.find_spec("flint"),"optional python-flint interval certificate")
    def test_cayley(self):
        c = module("cayley")
        with c.ctx.workprec(320):
            c.certify()
