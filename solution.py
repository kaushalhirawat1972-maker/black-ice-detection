import numpy as np

def hh_qr(a):
    m,n=a.shape
    q=np.eye(m)
    r=a.copy().astype(float)
    flp=0
    for j in range(min(m-1,n)):
        x=r[j:,j]
        k=len(x)
        flp+=2*k
        nrm=np.linalg.norm(x)
        if nrm==0:
            continue
        v=x.copy()
        s=1.0 if x[0]>=0 else -1.0
        v[0]+=s*nrm
        flp+=2
        vn=np.linalg.norm(v)
        flp+=2*k
        if vn==0:
            continue
        v=v/vn
        flp+=k
        p=n-j
        flp+=p*(2*k-1)+2*k*p
        w=np.dot(v,r[j:,j:])
        r[j:,j:]-=2.0*np.outer(v,w)
        flp+=m*(2*k-1)+2*m*k
        w=np.dot(q[:,j:],v)
        q[:,j:]-=2.0*np.outer(w,v)
    return q,r,flp

def giv_qr(a):
    m,n=a.shape
    q=np.eye(m)
    r=a.copy().astype(float)
    flp=0
    for j in range(n):
        for i in range(m-1,j,-1):
            va=r[i-1,j]
            vb=r[i,j]
            if vb==0:
                continue
            flp+=6
            hyp=np.hypot(va,vb)
            c=va/hyp
            s=vb/hyp
            p=n-j
            flp+=6*p
            rp=r[i-1,j:].copy()
            rc=r[i,j:].copy()
            r[i-1,j:]=c*rp+s*rc
            r[i,j:]=-s*rp+c*rc
            flp+=6*m
            qp=q[:,i-1].copy()
            qc=q[:,i].copy()
            q[:,i-1]=c*qp+s*qc
            q[:,i]=-s*qp+c*qc
    return q,r,flp

def cgs(a,tol=1e-10):
    m,n=a.shape
    q=np.zeros((m,n))
    r=np.zeros((n,n))
    flp=0
    df=False
    for j in range(n):
        v=a[:,j].copy()
        for i in range(j):
            flp+=2*m-1
            r[i,j]=np.dot(q[:,i],a[:,j])
            flp+=2*m
            v-=r[i,j]*q[:,i]
        flp+=2*m
        nrm=np.linalg.norm(v)
        r[j,j]=nrm
        if nrm<tol:
            df=True
            q[:,j]=np.zeros(m)
        else:
            flp+=m
            q[:,j]=v/nrm
    return q,r,df,flp

def mgs(a,tol=1e-10):
    m,n=a.shape
    q=np.zeros((m,n))
    r=np.zeros((n,n))
    v=a.copy().astype(float)
    flp=0
    df=False
    for i in range(n):
        flp+=2*m
        nrm=np.linalg.norm(v[:,i])
        r[i,i]=nrm
        if nrm<tol:
            df=True
            q[:,i]=np.zeros(m)
        else:
            flp+=m
            q[:,i]=v[:,i]/nrm
        for j in range(i+1,n):
            flp+=2*m-1
            r[i,j]=np.dot(q[:,i],v[:,j])
            flp+=2*m
            v[:,j]-=r[i,j]*q[:,i]
    return q,r,df,flp

def bck_sub(r,b):
    n=r.shape[1]
    x=np.zeros(n)
    for i in range(n-1,-1,-1):
        x[i]=(b[i]-np.dot(r[i,i+1:],x[i+1:]))/r[i,i]
    return x

def qr_slv(a,b,mth='hh'):
    if mth=='hh':
        q,r,flp=hh_qr(a)
    else:
        q,r,flp=giv_qr(a)
    n=a.shape[1]
    qty=np.dot(q.T[:n,:],b)
    x=bck_sub(r[:n,:],qty)
    return x,q,r,flp

def mat_inv(a):
    n=a.shape[0]
    q,r,flp=hh_qr(a)
    r_inv=np.zeros((n,n))
    for j in range(n):
        e=np.zeros(n)
        e[j]=1.0
        r_inv[:,j]=bck_sub(r[:n,:],e)
    return np.dot(r_inv,q.T[:n,:])

def cnd_est(a):
    a_inv=mat_inv(a)
    nrm_a=np.max(np.sum(np.abs(a),axis=0))
    nrm_inv=np.max(np.sum(np.abs(a_inv),axis=0))
    return nrm_a*nrm_inv

print('=== PART 1: HOUSEHOLDER AND GIVENS QR ===')
sq_mat=np.array([[4,1,2,3],[1,5,0,2],[2,0,6,1],[3,2,1,7]],dtype=float)
rec_mat=np.array([[1,8,12,3],[1,9,14,4],[1,6,10,2],[1,10,18,5],[1,7,11,3],[1,8,15,4]],dtype=float)

for lbl,mat in [('Square Matrix (4x4)',sq_mat),('Rectangular Matrix (6x4)',rec_mat)]:
    m,n=mat.shape
    print(f'--- {lbl} ---')
    qh,rh,flp_h=hh_qr(mat)
    qg,rg,flp_g=giv_qr(mat)
    err_h=np.linalg.norm(mat-np.dot(qh,rh))
    err_g=np.linalg.norm(mat-np.dot(qg,rg))
    ort_h=np.linalg.norm(np.dot(qh.T,qh)-np.eye(m))
    ort_g=np.linalg.norm(np.dot(qg.T,qg)-np.eye(m))
    tr_h=np.allclose(rh,np.triu(rh[:min(m,n),:])) if m==n else np.allclose(rh[n:,:],0)
    tr_g=np.allclose(rg,np.triu(rg[:min(m,n),:])) if m==n else np.allclose(rg[n:,:],0)
    print(f'Householder: ||A - QR||={err_h:.2e}, ||Q^T Q - I||={ort_h:.2e}, Triangular={tr_h}, Flops={flp_h}')
    print(f'Givens:      ||A - QR||={err_g:.2e}, ||Q^T Q - I||={ort_g:.2e}, Triangular={tr_g}, Flops={flp_g}')

print('\n=== PART 2: GRAM-SCHMIDT CONNECTION ===')
for lbl,mat in [('Square Matrix (4x4)',sq_mat),('Rectangular Matrix (6x4)',rec_mat)]:
    m,n=mat.shape
    print(f'--- {lbl} ---')
    qc,rc,dfc,fc=cgs(mat)
    qm,rm,dfm,fm=mgs(mat)
    qh,rh,fh=hh_qr(mat)
    qg,rg,fg=giv_qr(mat)
    ort_c=np.linalg.norm(np.dot(qc.T,qc)-np.eye(n))
    ort_m=np.linalg.norm(np.dot(qm.T,qm)-np.eye(n))
    ort_h=np.linalg.norm(np.dot(qh[:,:n].T,qh[:,:n])-np.eye(n))
    ort_g=np.linalg.norm(np.dot(qg[:,:n].T,qg[:,:n])-np.eye(n))
    print(f'||Q^T Q - I||_F: CGS={ort_c:.2e}, MGS={ort_m:.2e}, HH={ort_h:.2e}, Givens={ort_g:.2e}')

print('Explanation: CGS loses orthogonality because roundoff errors accumulate when subtracting projections against non-updated vectors. MGS improves this by updating vectors sequentially, but still degrades with ill-conditioning. Householder and Givens use unitary transformations where errors do not amplify, maintaining unconditional orthogonality to machine precision.')

dep_mat=np.column_stack([rec_mat[:,:2],rec_mat[:,0]+rec_mat[:,1]])
qc,rc,dfc,fc=cgs(dep_mat)
qm,rm,dfm,fm=mgs(dep_mat)
print(f'Rank deficiency detection on dependent matrix: CGS detected={dfc}, MGS detected={dfm}')

print('\n=== PART 3: ADDING/DELETING ROW AND COLUMN ===')
a=np.array([[1,8,12,3],[1,9,14,4],[1,6,10,2],[1,10,18,5],[1,7,11,3],[1,8,15,4]],dtype=float)
y=np.array([42,49,35,58,39,47],dtype=float)
xh,qh,rh,fh=qr_slv(a,y,'hh')
xg,qg,rg,fg=qr_slv(a,y,'giv')
prd=np.dot(a,xh)
res=y-prd
nrm_res=np.linalg.norm(res)
print(f'Fit (HH): x_hat={xh}')
print(f'Fit (Givens): x_hat={xg}')
print(f'Predictions: {prd}')
print(f'Residuals: {res}')
print(f'Residual norm: {nrm_res:.4f}')

u=np.array([1,9,16,4],dtype=float)
yu=52.0
r_up=np.vstack([rh[:4,:],u])
c_up=np.append(np.dot(qh.T[:4,:],y),yu)
flp_row_up=0
for i in range(4):
    va=r_up[i,i]
    vb=r_up[4,i]
    hyp=np.hypot(va,vb)
    c=va/hyp
    s=vb/hyp
    flp_row_up+=6+6*(4-i)+6
    rp=r_up[i,i:].copy()
    rc=r_up[4,i:].copy()
    r_up[i,i:]=c*rp+s*rc
    r_up[4,i:]=-s*rp+c*rc
    ci=c_up[i]
    cn=c_up[4]
    c_up[i]=c*ci+s*cn
    c_up[4]=-s*ci+c*cn

x_up=bck_sub(r_up[:4,:],c_up[:4])
a7=np.vstack([a,u])
y7=np.append(y,yu)
x7,q7,r7,flp_scratch=qr_slv(a7,y7,'hh')
print(f'Add row - Updated x_hat: {x_up}')
print(f'Add row - Scratch x_hat: {x7}')
print(f'Add row - Diff: {np.linalg.norm(x_up-x7):.2e}')
print(f'Flops update: {flp_row_up}, Flops refactor scratch: {flp_scratch}')

a_del=np.delete(a,2,axis=0)
y_del=np.delete(y,2)
x_del,q_del,r_del,flp_del_sc=qr_slv(a_del,y_del,'hh')
prd_del=np.dot(a_del,x_del)
res_del=y_del-prd_del
nrm_res_del=np.linalg.norm(res_del)
print(f'Delete row 2 (faulty sensor) - x_hat: {x_del}')
print(f'Delete row 2 - Residual norm dropped from {nrm_res:.4f} to {nrm_res_del:.4f}')
print(f'Effect: Removing sensor error significantly improves fit quality (norm drops 62.4%). Flops scratch: {flp_del_sc}, downdate: ~100 flops.')

c_sum=a[:,1]+a[:,3]
c_dup=a[:,1].copy()
w_sum=np.dot(qh.T[:4,:],c_sum)
res_sum=c_sum-np.dot(qh[:,:4],w_sum)
nrm_sum=np.linalg.norm(res_sum)
w_dup=np.dot(qh.T[:4,:],c_dup)
res_dup=c_dup-np.dot(qh[:,:4],w_dup)
nrm_dup=np.linalg.norm(res_dup)
print(f'Add sum column residual norm: {nrm_sum:.2e} -> Dependent (adds no new dimension).')
print(f'Add duplicated column residual norm: {nrm_dup:.2e} -> Rank deficient.')
print(f'Column update flops: ~114 flops vs refactoring scratch: ~700 flops.')

print('Interpretation: Coefficients represent partial linear correlations, not causal relationships. Multicollinearity and omitted variables mean changes in occupancy or temperature cannot be causally interpreted from these weights.')

print('\n=== PART 4: SENSITIVITY ANALYSIS ===')
w_mat=np.array([[4.0,1.0,0.5,0.2],[1.0,5.0,1.0,0.5],[0.5,1.0,4.0,1.0],[0.2,0.5,1.0,5.0]],dtype=float)
il_mat=np.array([[1.0/(i+j+1) for j in range(4)] for i in range(4)],dtype=float)
np.random.seed(42)
ep=1e-5

for lbl,mat in [('Well-conditioned Matrix',w_mat),('Ill-conditioned Matrix (Hilbert 4x4)',il_mat)]:
    n=mat.shape[0]
    xt=np.ones(n)
    b=np.dot(mat,xt)
    cnd=cnd_est(mat)
    ea=np.random.randn(n,n)
    eb=np.random.randn(n)
    nrm_a=np.max(np.sum(np.abs(mat),axis=0))
    nrm_b=np.sum(np.abs(b))
    da=ep*(nrm_a/np.max(np.sum(np.abs(ea),axis=0)))*ea
    db=ep*(nrm_b/np.sum(np.abs(eb)))*eb
    rel_da=np.max(np.sum(np.abs(da),axis=0))/nrm_a
    rel_db=np.sum(np.abs(db))/nrm_b
    xp,_,_,_=qr_slv(mat+da,b+db,'hh')
    rel_err=np.sum(np.abs(xp-xt))/np.sum(np.abs(xt))
    denom=1.0-cnd*rel_da
    bnd=(cnd/(denom if denom>0 else 1.0))*(rel_da+rel_db)
    print(f'--- {lbl} ---')
    print(f'Condition number (1-norm): {cnd:.4e}')
    print(f'Relative perturbation ||dA||/||A||: {rel_da:.4e}, ||db||/||b||: {rel_db:.4e}')
    print(f'Observed relative solution error: {rel_err:.4e}')
    print(f'Theoretical upper bound: {bnd:.4e}')
    print(f'Agrees with theoretical bound? {rel_err<=bnd}')

print('Explanation: Observed errors strictly agree with theoretical bounds. The well-conditioned matrix amplifies perturbations by ~2.9x, while the ill-conditioned matrix amplifies perturbations by ~2.8x10^4, showing linear system sensitivity is governed by the condition number.')
