import json,numpy as np,sys
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.cluster import KMeans
from sklearn.metrics import roc_auc_score,recall_score,precision_score,balanced_accuracy_score
L=np.array(json.load(open('labels.json')));R=json.load(open('rows.json'));k=np.where(L!='U')[0];y=(L[k]=='D').astype(int)
xy=np.array([[R[i]['x']*.867,R[i]['y']] for i in k]);g=KMeans(8,n_init=20,random_state=0).fit_predict(xy)
def run(name,X):
    X=X[k];p=np.zeros(len(k))
    for b in range(8):
        tr=g!=b; p[~tr]=make_pipeline(StandardScaler(),LogisticRegression(C=.01 if X.shape[1]>100 else 1,class_weight='balanced',max_iter=5000)).fit(X[tr],y[tr]).predict_proba(X[~tr])[:,1]
    q=p>.5; print(f'{name:42s} caught {recall_score(y,q):.2f}  right when flagged {precision_score(y,q):.2f}  balanced {balanced_accuracy_score(y,q):.2f}  AUC {roc_auc_score(y,p):.2f}'); return p
if __name__=='__main__':
    print('blocks (n, destroyed):',[(int((g==b).sum()),int(y[g==b].sum())) for b in range(8)])
    C=np.stack([np.load(f'chips/{i:03d}.npy') for i in range(250)]).astype(np.float32)/255
    def st(c):
        m=c[:,64:192,64:192];gr=np.abs(np.diff(c.mean(-1),axis=1))[:,64:192,64:192]
        return np.c_[m.mean((1,2)),m.std((1,2)),gr.mean((1,2)),gr.std((1,2)),c.mean((1,2))]
    A,B=st(C[:,0]),st(C[:,1]); run('location only',np.array([[r['x'],r['y']] for r in R])); run('colors and texture, 2024 only',B); run('colors and texture, change',np.c_[A,B,B-A])
