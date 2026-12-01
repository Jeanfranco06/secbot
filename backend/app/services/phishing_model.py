"""Public-email-trained multinomial NB. JSON weights only, no pickle/code loading."""
from collections import Counter
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import re

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[1] / 'artifacts/phishing_nb.json'

def tokenize(text: str) -> list[str]:
    return re.findall(r'\b\w{2,}\b', text.casefold(), flags=re.UNICODE)

def prepare_text(text: str) -> str:
    return ' '.join(text.split())[:5000]

def fit(rows: list[dict], alpha: float, max_features: int = 20000) -> dict:
    """Vocabulary and priors are learned exclusively from the supplied training rows."""
    labels = ['legitimate', 'phishing']
    documents = Counter(r['label'] for r in rows)
    if not all(documents[c] for c in labels):
        raise ValueError('Training requires both public dataset labels')
    counters = {c: Counter() for c in labels}
    frequencies = Counter()
    for row in rows:
        words = tokenize(prepare_text(row['text']))
        counters[row['label']].update(words)
        frequencies.update(set(words))
    vocabulary = [w for w,n in sorted(frequencies.items(),key=lambda item:(-item[1],item[0])) if n>=2][:max_features]
    if not vocabulary: raise ValueError('Empty vocabulary')
    weights = {}
    for c in labels:
        total = sum(counters[c][w] for w in vocabulary)
        weights[c] = {w: math.log((counters[c][w]+alpha)/(total+alpha*len(vocabulary))) for w in vocabulary}
    return dict(schema_version=1,model_type='multinomial_naive_bayes',alpha=alpha,
        max_features=max_features,text_max_characters=5000,min_document_frequency=2,
        labels=labels,class_documents=dict(documents),language='en',
        log_prior={c:math.log(documents[c]/len(rows)) for c in labels},log_probability=weights)

def predict(model: dict, text: str, explain: bool = True) -> dict:
    counts=Counter(tokenize(prepare_text(text)))
    weights=model['log_probability']
    matched={w:n for w,n in counts.items() if w in weights['phishing']}
    prior=model['log_prior']['phishing']-model['log_prior']['legitimate']
    contributions={w:n*(weights['phishing'][w]-weights['legitimate'][w]) for w,n in matched.items()}
    log_odds=prior+sum(contributions.values())
    probability=1/(1+math.exp(-log_odds)) if log_odds>=0 else math.exp(log_odds)/(1+math.exp(log_odds))
    abstained=len(matched)<3
    result=dict(label=None if abstained else ('phishing' if probability>=0.5 else 'legitimate'),
        phishing_probability=None if abstained else probability,abstained=abstained,
        matched_features=len(matched),input_features=len(counts),score_log_odds=log_odds)
    if explain:
        top=sorted(contributions.items(),key=lambda item:(-abs(item[1]),item[0]))[:6]
        result.update(prior_log_odds=prior,
            top_contributions=[dict(term=w,contribution=value) for w,value in top],
            remaining_log_odds=sum(contributions.values())-sum(value for _,value in top))
    return result

@lru_cache(maxsize=4)
def load_model(path: str, mtime_ns: int) -> dict:
    raw=Path(path).read_bytes(); model=json.loads(raw)
    if model.get('schema_version')!=1 or model.get('model_type')!='multinomial_naive_bayes':
        raise ValueError('Unsupported phishing model artifact')
    model['artifact_sha256']=hashlib.sha256(raw).hexdigest()
    return model

def analyze(text: str) -> dict:
    path=Path(os.getenv('PHISHING_MODEL_PATH',str(DEFAULT_MODEL_PATH)))
    model=load_model(str(path),path.stat().st_mtime_ns)
    result=predict(model,text)
    result.update(available=True,model_type=model['model_type'],model_version=model['model_version'],
        artifact_sha256=model['artifact_sha256'],dataset_id=model['dataset']['id'],
        dataset_revision=model['dataset']['revision'],language=model['language'],
        probability_calibrated=False)
    return result
