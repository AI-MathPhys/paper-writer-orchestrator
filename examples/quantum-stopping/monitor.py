"""Input-first Choi convention. Numerical instrument checks and exact rational witnesses."""
from fractions import Fraction as Q
from itertools import product

import numpy as np


def choi(ops):
    f = np.column_stack([k.T.reshape(-1) for k in ops])
    return f @ f.conj().T


def columns(j, tol=1e-11):
    w, u = np.linalg.eigh(j)
    if w.min() < -tol:
        raise ArithmeticError("Nonpositive Choi matrix")
    return u[:,w>tol] * np.sqrt(w[w>tol])


def monitor(ops, omega, deadlines, tol=1e-10):
    """Build the monitor recursively. Test every split on an entangled input via its Choi matrix."""
    d = len(omega)
    eye = np.eye(d)
    adj = lambda a: a.conj().T
    def close(x,y):
        np.testing.assert_allclose(x,y,atol=tol,rtol=0)
    close(sum(adj(k)@k for k in ops),eye)
    close(sum(k@omega@adj(k) for k in ops),omega)
    close(omega,adj(omega))
    close(np.trace(omega),1)
    b = np.kron(eye,omega)
    w, u = np.linalg.eigh(b)
    if w.min()<=0:
        raise ValueError("The target must be faithful")
    inv = (u/np.sqrt(w))@adj(u)
    previous = 0.
    memory = eye.reshape(-1,1)
    j = memory @ adj(memory)
    emitted = [np.kron(eye,k) for k in ops]
    for n in range(1,deadlines+1):
        j = sum(l@j@adj(l) for l in emitted)
        p = float(np.linalg.eigvalsh(inv@j@inv)[0])
        if p < previous-tol or p > 1+tol:
            raise ArithmeticError("Invalid deadline probability")
        p = min(1.,max(previous,p))
        if 1-p<1e-13:
            p = 1.
        if p<1e-13:
            p = 0.
        f = np.hstack([l@memory for l in emitted])
        success = columns((p-previous)*b)
        failure = columns(j-p*b)
        g = np.hstack([success,failure])
        width = max(f.shape[1],g.shape[1])
        def pad(matrix):
            return np.pad(matrix,((0,0),(0,width-matrix.shape[1])))
        # Padded environment unitary is the transpose of this Procrustes rotation.
        left,_,right = np.linalg.svd(adj(pad(f))@pad(g))
        rotation = left@right
        close(adj(rotation)@rotation,np.eye(width))
        actual = pad(f)@rotation
        close(actual,pad(g))
        yes = actual[:,:success.shape[1]]
        memory = actual[:,success.shape[1]:g.shape[1]]
        close(yes@adj(yes),(p-previous)*b)
        close(memory@adj(memory),j-p*b)
        if memory.shape[1]>d*d-1:
            raise ArithmeticError("Coherent failure memory too large")
        yield n,p,memory.shape[1]
        previous = p
        if p==1:
            return


def qubit():
    return [np.diag([8.,4.])/np.sqrt(65),np.array([[0.,7.],[1.,0.]])/np.sqrt(65)],np.diag([49.,1.])/50


def private_witness():
    """Verify exact reset-effect witness without any numerical eigensolver."""
    def tr(a):
        return list(zip(*a))
    def mul(a,b):
        return [[sum(x*y for x,y in zip(row,col)) for col in tr(b)] for row in a]
    def diag(a):
        return [[v if i==j else 0 for j in range(len(a))] for i,v in enumerate(a)]
    def require(condition):
        if not condition:
            raise ArithmeticError("Exact witness check failed")
    a,b = [[8,0],[0,4]],[[0,7],[1,0]]
    omega = diag([Q(49,50),Q(1,50)])
    for i,j in product(range(2),repeat=2):
        require(sum(mul(tr(k),k)[i][j] for k in [a,b])==65*int(i==j))
        require(sum(mul(mul(k,omega),tr(k))[i][j] for k in [a,b])==65*omega[i][j])
    words = [mul(y,x) for x,y in product([a,b],repeat=2)]
    f = [[Q(k[j][i],65) for k in words] for i,j in product(range(2),repeat=2)]
    # Explicit rational inverse in word order AA, BA, AB, BB.
    g = [[Q(65,48),0,0,Q(-65,48)],[0,Q(65,6),Q(-65,84),0],
         [0,Q(-65,12),Q(65,42),0],[Q(-65,21),0,0,Q(260,21)]]
    require(mul(f,g)==diag([1]*4))
    target = diag([Q(49,50),Q(1,50)]*2)
    m = mul(mul(g,target),tr(g))
    # For a positive success probability p, its unique transposed effect is p M.
    # I-M/16 is positive definite by the two 2x2 blocks.
    require(all(m[i][j]==0 for i,j in product(range(4),repeat=2) if i!=j and i+j!=3))
    for i,j in ((0,3),(1,2)):
        require(16>m[i][i] and (16-m[i][i])*(16-m[j][j])>m[i][j]**2)
    # Twice the partial transpose of the projector onto (01 + 10)/sqrt(2).
    witness = [[0,0,0,1],[0,1,0,0],[0,0,1,0],[1,0,0,0]]
    gap = -sum(mul(witness,m)[i][i] for i in range(4))/2
    require(gap==Q(169,112))
    dual = mul(mul(tr(g),witness),g)
    norm_bound = max(sum(abs(x) for x in row) for row in dual)/2
    require(gap/(2*norm_bound)==Q(3,325))
    return gap,gap/(2*norm_bound)


def filtered_ratio(N):
    """Two times filtered Bell overlap for s^2=1/(2N^2), t^2=1/2. Exact rational."""
    if not isinstance(N,int) or N<=1:
        raise ValueError("Choose an integer N > 1")
    s2,t2 = Q(1,2*N*N),Q(1,2)
    x2,y2 = 1-s2,1-t2
    # Entries of (t^2-s^2)^2 M. The local filter is diag(sqrt(N),1) on both factors.
    b = (x2+y2)/(s2+t2)
    c = -(y2*t2+x2*s2)/((s2+t2)*(t2/N))
    d = (y2**2*t2+x2**2*s2)/((s2+t2)*s2*t2)
    return (N*N+d-2*N*c)/(N*N+d+2*N*b)


if __name__ == "__main__":
    print("Deadline, cumulative success, coherent failure width")
    for row in monitor(*qubit(),deadlines=10):
        print(*row)
    print("PPT violation and lower bound on conditional trace norm:", *private_witness())
    for k in (1,2,3,5,8,10):
        N = 4*k*2**k
        ratio = filtered_ratio(N)
        print("copies",k,"N",N,"witness",float(ratio**k),"required width",2**k)
        if ratio**k<=2**k-1:
            raise ArithmeticError("Witness does not certify the full first cut")
