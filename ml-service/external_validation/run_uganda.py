"""External validation on the published Uganda cold-storage dataset (Mugisha, 2025, DOI 10.17632/czz68d9fwj.1). Report Section 4.5.1."""
import pandas as pd, numpy as np, json
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score,f1_score,precision_score,recall_score,confusion_matrix
SEED=42
from pathlib import Path
HERE=Path(__file__).resolve().parent
d=pd.read_csv(HERE/'uganda_mugisha_2025.csv'); d.columns=['fruit','temp','humid','light','co2','cls']
d['cls']=d.cls.str.strip().str.capitalize(); raw=len(d); d=d.drop_duplicates()
cv=StratifiedKFold(5,shuffle=True,random_state=SEED)
def pipe(model,num):
    pre=ColumnTransformer([('n',MinMaxScaler(),num),('c',OneHotEncoder(handle_unknown='ignore'),['fruit'])])
    return Pipeline([('prep',pre),('model',model)])
grids={
 'Random Forest':(RandomForestClassifier(class_weight='balanced',random_state=SEED,n_jobs=2),{'model__n_estimators':[100,200],'model__max_depth':[None,10,15],'model__min_samples_leaf':[1,2,5]}),
 'SVM (RBF)':(SVC(class_weight='balanced',random_state=SEED),{'model__C':[1,10,100],'model__gamma':['scale',1,10]}),
 'KNN':(KNeighborsClassifier(),{'model__n_neighbors':[3,5,7,11]}),
 'Decision Tree':(DecisionTreeClassifier(class_weight='balanced',random_state=SEED),{'model__max_depth':[5,10,15,None]}),
 'Logistic Regression':(LogisticRegression(max_iter=2000,class_weight='balanced'),{'model__C':[0.1,1,10]}),
}
out={'raw_rows':raw,'unique_rows':len(d),'class_counts':d.cls.value_counts().to_dict(),'experiments':{}}
for name,num in [('A_all_sensors',['temp','humid','light','co2']),('B_temp_humid_only',['temp','humid'])]:
    X=d[['fruit']+num]; y=d.cls
    Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=0.2,stratify=y,random_state=SEED)
    res={}
    for m,(est,grid) in grids.items():
        g=GridSearchCV(pipe(est,num),grid,cv=cv,scoring='f1_weighted',n_jobs=2).fit(Xtr,ytr)
        p=g.predict(Xte)
        res[m]=dict(best=str(g.best_params_),cv_f1=round(g.best_score_,4),acc=round(accuracy_score(yte,p),4),
          f1=round(f1_score(yte,p,average='weighted'),4),prec_bad=round(precision_score(yte,p,pos_label='Bad'),4),
          rec_bad=round(recall_score(yte,p,pos_label='Bad'),4),cm=confusion_matrix(yte,p,labels=['Good','Bad']).tolist())
        if m=='Random Forest':
            rf=g.best_estimator_; names=rf.named_steps['prep'].get_feature_names_out()
            res[m]['importance']={n.split('__')[1]:round(float(v),4) for n,v in sorted(zip(names,rf.named_steps['model'].feature_importances_),key=lambda t:-t[1])}
    out['experiments'][name]=dict(train=len(Xtr),test=len(Xte),results=res)
json.dump(out,open(HERE/'uganda_results.json','w'),indent=1)
for k,v in out['experiments'].items():
    print(k,v['train'],v['test'])
    for m,r in v['results'].items(): print(f"  {m:20s} acc {r['acc']:.3f} f1 {r['f1']:.3f} cv {r['cv_f1']:.3f} recBad {r['rec_bad']:.3f} {r['best']}")
    print('  RF importance',v['results']['Random Forest'].get('importance'))
