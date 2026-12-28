"""Independent ball-arithmetic audit of the six-output stopping example. Requires python-flint."""
from itertools import combinations
from flint import arb, acb, acb_mat, arb_mat, ctx

ENDPOINTS = {2:"0.00694285193976827370542454476108",
             7:"0.75293066340837353819093777519309",
             11:"0.92796462331116150019601816511359"}


def adj(a):
    return a.conjugate().transpose()


def mat(m, n, f):
    return acb_mat([[f(i,j) for j in range(n)] for i in range(m)])


def eye(n):
    return mat(n,n,lambda i,j:int(i==j))


def unit(n,i,j):
    a = acb_mat(n,n)
    a[i,j] = 1
    return a


def kron(a,b):
    m,n = b.nrows(),b.ncols()
    return mat(a.nrows()*m,a.ncols()*n,lambda i,j:a[i//m,j//n]*b[i%m,j%n])


def column(a):
    return acb_mat(len(a.entries()),1,a.entries())


def choi(s):
    return mat(16,16,lambda i,j:s[4*(i%4)+j%4,4*(i//4)+j//4])


def pivots(a, last=1):
    """Enclose Hermitian Schur pivots. The final pivot may have a prescribed negative sign."""
    n = a.nrows()
    for j in range(n):
        p = a[j,j].real
        if not p*(last if j==n-1 else 1)>0:
            raise ArithmeticError(f"Pivot {j} unresolved or wrong sign: {p}")
        for k in range(j+1,n):
            factor = a[k,j]/p
            for h in range(j+1,n):
                a[k,h] -= factor*a[j,h]


def generators():
    for i in range(5):
        yield unit(6,i,i)-unit(6,5,5)
    for i,j in combinations(range(6),2):
        yield unit(6,i,j)+unit(6,j,i)
        yield (unit(6,i,j)-unit(6,j,i))*acb(0,1)


def certify():
    I = eye(4)
    H = acb_mat([[2,1,0,0],[1,-1,0,-1],[0,0,-1,0],[0,-1,0,0]])
    Z = H*acb(0,arb(3)/32)
    W = (I-Z)*(I+Z).inv()
    P0 = mat(4,4,lambda i,j:arb(1)/4)
    ops = []
    for i,j in combinations(range(4),2):
        R = (unit(4,i,i)+unit(4,j,j)-unit(4,i,j)-unit(4,j,i))/2
        K = R/arb(2).sqrt()+P0*((arb(2).sqrt()+(2 if i==0 else -2))/6)
        U = I+(unit(4,i,i)+unit(4,j,j))*acb(-1,1)
        ops.append(U*W*K*W)
    # Normalization follows algebraically from sum R_e=2(I-P0) and sum c_e^2=1.
    S = sum((kron(a,a.conjugate()) for a in ops),acb_mat(16,16))
    C = (column(I)*adj(column(I)))/4
    P = eye(16)-C
    power = (P*S*P)**8
    norm = sum(abs(x)**2 for x in power.entries()).sqrt()
    if not norm < arb("0.108"):
        raise ArithmeticError("Contraction bound failed")
    omega = acb_mat(4,4,(eye(16)-S+C).solve(column(I)/4).entries())
    pivots(omega-I*arb("0.086"))
    B = kron(I,omega)
    V = mat(16,6,lambda i,j:ops[j][i%4,i//4])
    basis = list(generators())
    tests = []
    for n,lower in ENDPOINTS.items():
        J = choi(S**n)
        # Put input-output pair (0,0) last for the bordered sign test.
        for sign,t in [(1,arb(lower)),(-1,arb(lower)+arb("1e-32"))]:
            A = J-B*t
            pivots(mat(16,16,lambda i,j:A[(i+1)%16,(j+1)%16]),sign)
        print(f"p{n} in ({lower}, {lower} + 1e-32)")
        if n==2:
            continue
        residual = J-B*(arb(lower)+arb("0.5e-32 +/- 0.5e-32"))
        a = mat(15,15,lambda i,j:residual[i+1,j+1])
        b = mat(15,1,lambda i,j:residual[i+1,0])
        v = acb_mat(16,1,[1]+(-a.solve(b)).entries())
        v = v/((adj(v)*v)[0,0].real.sqrt())
        z = B*v
        projection = eye(16)-(z*adj(z))/(adj(z)*z)[0,0].real
        L = S**(n-1)
        def test(h):
            J1 = V*h*adj(V)
            jn = mat(16,16,lambda i,j:sum(L[4*(i%4)+j%4,k]*J1[4*(i//4)+k//4,4*(j//4)+k%4]
                                             for k in range(16)))
            return projection*jn*v
        results = [test(h) for h in basis]
        tests.append(mat(16,35,lambda i,j:results[j][i,0]))
    Q = mat(36,35,lambda i,j:basis[j].entries()[i])
    gram = adj(tests[0])*tests[0]+adj(tests[1])*tests[1]-adj(Q)*Q*arb("2e-10")
    pivots(gram.real)
    print("35 positive real pivots. Visible-record bound c >= 2e-10.")
    print("Width five forces the sum of deadline deficits to be at least 1e-11.")


if __name__ == "__main__":
    with ctx.workprec(320):
        certify()
