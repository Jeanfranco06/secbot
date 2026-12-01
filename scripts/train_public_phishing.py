"""Train and evaluate only the pinned public email corpus; preserve prior experiments."""
from pathlib import Path
import csv, datetime, hashlib, importlib.util, json, platform, random, statistics, sys, time
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('phishing_model',ROOT/'backend/app/services/phishing_model.py')
nb=importlib.util.module_from_spec(spec);spec.loader.exec_module(nb)
OUT=ROOT/'docs/research/benchmark/public_email'
SEED=42;FOLDS=3;ALPHAS=[0.1,1.0,10.0]

def metrics(rows, predictions):
    by={}
    for c in ['legitimate','phishing']:
        tp=sum(r['label']==c and p==c for r,p in zip(rows,predictions))
        fp=sum(r['label']!=c and p==c for r,p in zip(rows,predictions))
        fn=sum(r['label']==c and p!=c for r,p in zip(rows,predictions))
        by[c]=dict(tp=tp,fp=fp,fn=fn,support=tp+fn,precision=tp/(tp+fp) if tp+fp else 0,
            recall=tp/(tp+fn) if tp+fn else 0,f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
    return dict(n=len(rows),accuracy=sum(r['label']==p for r,p in zip(rows,predictions))/len(rows),
        macro_precision=statistics.mean(x['precision'] for x in by.values()),
        macro_recall=statistics.mean(x['recall'] for x in by.values()),
        macro_f1=statistics.mean(x['f1'] for x in by.values()),by_class=by,
        abstentions=sum(p is None for p in predictions))

def evaluate(model,rows):
    predictions=[];latencies=[]
    for row in rows:
        start=time.perf_counter();prediction=nb.predict(model,row['text'],False)
        latencies.append((time.perf_counter()-start)*1000);predictions.append(prediction['label'])
    return metrics(rows,predictions),predictions,latencies

def main():
    started=time.perf_counter();csv.field_size_limit(100_000_000)
    path=OUT/'Phishing_Email.csv';raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!='18ef4fff1acb8986f0ab01e83ede6025420c829656af5a377560fce17e153b97':
        raise ValueError('Public dataset hash mismatch; use the pinned downloader')
    metadata=json.loads((OUT/'source_metadata.json').read_text(encoding='utf-8'))
    seen={};conflicts=set();invalid=0;total=0
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        assert {'Email Text','Email Type'}<=set(reader.fieldnames),reader.fieldnames
        for i,row in enumerate(reader):
            total+=1;text=nb.prepare_text(row['Email Text'] or '')
            label={'Phishing Email':'phishing','Safe Email':'legitimate'}.get((row['Email Type'] or '').strip())
            if label is None or len(text)<40 or text.casefold()=='nan':invalid+=1;continue
            digest=hashlib.sha256(text.casefold().encode()).hexdigest()
            if digest in seen and seen[digest]['label']!=label:conflicts.add(digest)
            seen.setdefault(digest,dict(id=digest,source_row=i,label=label,text=text))
    rows=[v for key,v in sorted(seen.items()) if key not in conflicts]
    dev=[];test=[];folds=[[] for _ in range(FOLDS)];rng=random.Random(SEED)
    for c in ['legitimate','phishing']:
        group=[r for r in rows if r['label']==c];rng.shuffle(group)
        ntest=max(1,int(len(group)*0.2));test.extend(group[:ntest]);remaining=group[ntest:]
        dev.extend(remaining)
        for i,r in enumerate(remaining):folds[i%FOLDS].append(r)
    assert not {r['id'] for r in dev}&{r['id'] for r in test}
    candidates=[]
    for alpha in ALPHAS:
        scores=[];training_times=[];inference=[]
        for k,validation in enumerate(folds):
            training=[r for j,f in enumerate(folds) if j!=k for r in f]
            assert not {r['id'] for r in training}&{r['id'] for r in validation}
            start=time.perf_counter();model=nb.fit(training,alpha);training_times.append(time.perf_counter()-start)
            m,_,lat=evaluate(model,validation);scores.append(m);inference.extend(lat)
        candidate=dict(alpha=alpha,folds=scores,cv_mean={key:statistics.mean(m[key] for m in scores) for key in ['accuracy','macro_precision','macro_recall','macro_f1']},
            sigma_f1=statistics.stdev(m['macro_f1'] for m in scores),training_seconds=training_times,
            inference_mean_ms=statistics.mean(inference),inference_sigma_ms=statistics.stdev(inference))
        candidates.append(candidate);print('CV',alpha,candidate['cv_mean'],flush=True)
    best=max(candidates,key=lambda c:c['cv_mean']['macro_f1'])
    start=time.perf_counter();model=nb.fit(dev,best['alpha']);training_seconds=time.perf_counter()-start
    dataset=dict(id=metadata['id'],revision=metadata['sha'],csv_sha256=hashlib.sha256(raw).hexdigest(),
        url=f"https://huggingface.co/datasets/{metadata['id']}/tree/{metadata['sha']}",
        declared_license=metadata.get('cardData',{}).get('license'),original_source='https://www.kaggle.com/datasets/subhajournal/phishingemails')
    model.update(model_version='public-email-nb-v1',dataset=dataset,
        training=dict(seed=SEED,development_rows=len(dev),cv_folds=FOLDS,selection_metric='macro_f1',positive_threshold=0.5,minimum_matched_features=3))
    artifact=ROOT/'backend/app/artifacts/phishing_nb.json';artifact.parent.mkdir(exist_ok=True)
    artifact.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    # Test is consulted only after alpha selection and final development fit.
    test_metrics,predictions,latencies=evaluate(model,test)
    report=dict(executed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),python=platform.python_version(),platform=platform.platform(),dataset=dataset,
        source_rows=total,invalid_rows=invalid,conflicting_unique_texts_excluded=len(conflicts),eligible_unique_rows=len(rows),
        duplicates_after_preprocessing=total-invalid-len(seen),seed=SEED,development_n=len(dev),test_n=len(test),
        development_classes={c:sum(r['label']==c for r in dev) for c in model['labels']},test_classes={c:sum(r['label']==c for r in test) for c in model['labels']},
        cv_folds=FOLDS,candidates=candidates,selected_alpha=best['alpha'],final_training_seconds=training_seconds,
        test_metrics=test_metrics,test_inference_mean_ms=statistics.mean(latencies),test_inference_sigma_ms=statistics.stdev(latencies),
        artifact_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),elapsed_seconds=time.perf_counter()-started,
        limitations=['English public email corpus; Spanish generalization not established','Labels inherited from public source; no independent expert review','Deduplication covers exact preprocessed texts, not semantic or campaign-level overlap','Probabilities are not calibrated','This new holdout is internal to the public corpus, not an external prospective dataset'])
    (OUT/'training_results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    with (OUT/'partitions.jsonl').open('w',encoding='utf-8') as f:
        for split,records in [('development',dev),('test',test)]:
            for r in records:f.write(json.dumps(dict(split=split,**r),ensure_ascii=False)+'\n')
    (OUT/'split_manifest.json').write_text(json.dumps(dict(development=[r['id'] for r in dev],test=[r['id'] for r in test],cv_validation=[[r['id'] for r in f] for f in folds]),indent=2),encoding='utf-8')
    (OUT/'test_predictions.json').write_text(json.dumps([dict(id=r['id'],expected=r['label'],predicted=p,latency_ms=t) for r,p,t in zip(test,predictions,latencies)],indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='candidates'},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
