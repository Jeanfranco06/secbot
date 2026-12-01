"""Independent checks for the teacher's methodology checklist; no new experiment."""
from pathlib import Path
from collections import Counter
import hashlib, importlib.util, json, math, statistics, sys
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.naive_bayes import MultinomialNB
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
import sklearn

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'docs/research/benchmark/public_email'
spec=importlib.util.spec_from_file_location('nb',ROOT/'backend/app/services/phishing_model.py')
nb=importlib.util.module_from_spec(spec);spec.loader.exec_module(nb)

def main():
    report=json.loads((BASE/'training_results.json').read_text(encoding='utf-8'))
    split=json.loads((BASE/'split_manifest.json').read_text(encoding='utf-8'))
    model=json.loads((ROOT/'backend/app/artifacts/phishing_nb.json').read_text(encoding='utf-8'))
    rows=[json.loads(line) for line in (BASE/'partitions.jsonl').read_text(encoding='utf-8').splitlines()]
    development=[r for r in rows if r['split']=='development']
    test=[r for r in rows if r['split']=='test']
    saved=json.loads((BASE/'test_predictions.json').read_text(encoding='utf-8'))
    assert [r['id'] for r in development]==split['development']
    assert [r['id'] for r in test]==split['test']
    assert not set(split['development'])&set(split['test'])
    for row in rows:
        assert hashlib.sha256(row['text'].casefold().encode()).hexdigest()==row['id']
    folds=list(map(set,split['cv_validation']))
    assert sum(map(len,folds))==len(set.union(*folds))==len(development)
    assert set.union(*folds)==set(split['development'])
    by_id={r['id']:r for r in rows}
    fold_classes=[dict(Counter(by_id[i]['label'] for i in fold)) for fold in folds]
    for label in ['legitimate','phishing']:
        assert max(c[label] for c in fold_classes)-min(c[label] for c in fold_classes)<=1

    # Reconstruct vocabulary independently from development only.
    frequencies=Counter()
    for row in development:frequencies.update(set(nb.tokenize(nb.prepare_text(row['text']))))
    vocabulary=[w for w,n in sorted(frequencies.items(),key=lambda p:(-p[1],p[0])) if n>=2][:20000]
    assert set(vocabulary)==set(model['log_probability']['phishing'])
    indices={w:i for i,w in enumerate(vocabulary)}
    def matrix(records):
        values=[];columns=[];pointers=[0]
        for row in records:
            counts=Counter(nb.tokenize(nb.prepare_text(row['text'])))
            for word,count in counts.items():
                if word in indices:columns.append(indices[word]);values.append(count)
            pointers.append(len(values))
        return csr_matrix((values,columns,pointers),shape=(len(records),len(vocabulary)),dtype=np.float64)
    reference=MultinomialNB(alpha=report['selected_alpha'])
    reference.fit(matrix(development),[r['label'] for r in development])
    errors=[]
    for i,label in enumerate(reference.classes_):
        actual=np.array([model['log_probability'][label][w] for w in vocabulary])
        errors.append(float(np.max(np.abs(actual-reference.feature_log_prob_[i]))))
        assert np.allclose(actual,reference.feature_log_prob_[i],atol=1e-12,rtol=0)
        assert math.isclose(model['log_prior'][label],reference.class_log_prior_[i],abs_tol=1e-12)
    reference_labels=reference.predict(matrix(test)).tolist()
    production_labels=[]
    explanation_error=0
    for row in test:
        p=nb.predict(model,row['text'],True)
        production_labels.append(p['label'])
        reconstructed=p['prior_log_odds']+p['remaining_log_odds']+sum(t['contribution'] for t in p['top_contributions'])
        explanation_error=max(explanation_error,abs(reconstructed-p['score_log_odds']))
    assert reference_labels==production_labels==[r['predicted'] for r in saved]
    assert explanation_error<1e-9
    assert [r['id'] for r in test]==[r['id'] for r in saved]
    expected=[r['label'] for r in test]
    precision,recall,f1,_=precision_recall_fscore_support(expected,production_labels,average='macro',zero_division=0)
    for key,value in [('macro_precision',precision),('macro_recall',recall),('macro_f1',f1),('accuracy',accuracy_score(expected,production_labels))]:
        assert math.isclose(report['test_metrics'][key],value,abs_tol=1e-12)
    for candidate in report['candidates']:
        scores=[m['macro_f1'] for m in candidate['folds']]
        assert math.isclose(statistics.mean(scores),candidate['cv_mean']['macro_f1'])
        assert math.isclose(statistics.stdev(scores),candidate['sigma_f1'])
    assert max(report['candidates'],key=lambda c:c['cv_mean']['macro_f1'])['alpha']==report['selected_alpha']
    outcome=dict(checks_passed=True,reference_library=f'scikit-learn {sklearn.__version__}',
        purpose='Independent arithmetic and implementation verification; not a new model comparison',
        source_training_results_sha256=hashlib.sha256((BASE/'training_results.json').read_bytes()).hexdigest(),
        vocabulary_terms=len(vocabulary),development_n=len(development),test_n=len(test),fold_classes=fold_classes,
        maximum_log_weight_difference=max(errors),maximum_explanation_sum_error=explanation_error,
        all_test_predictions_match_reference=True,all_test_metrics_match_reference=True,
        selected_alpha=report['selected_alpha'],macro_f1=float(f1),
        article_decision='Retain essential equations, parameters and measured results; keep checklist audit outside manuscript',
        limitations=['One architecture with three alpha configurations, not three different model families',
                     'No R2 or RMSE for categorical labels in this experiment',
                     'Reported inference timing excludes detailed explanation and HTTP/database work',
                     'No interruption-recovery benchmark or explanation user study was performed',
                     'No external or Spanish-language evaluation was performed'])
    (BASE/'methodology_audit.json').write_text(json.dumps(outcome,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(outcome,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
