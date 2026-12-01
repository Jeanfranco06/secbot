"""Component and route contract checks; no SQLite and no full-app fixtures."""
import json,math,os,sys
from pathlib import Path
from types import SimpleNamespace
import pytest
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'backend'))
os.environ.setdefault('DATABASE_URL','postgresql+psycopg://secbot_validation@127.0.0.1:55433/postgres')
from app.services import phishing_model as nb

def test_learns_labels_and_explanation_is_additive():
    rows=[dict(label='phishing',text='verify password account urgent payment')]*4+[
          dict(label='legitimate',text='meeting agenda office calendar discussion')]*4
    model=nb.fit(rows,0.1)
    assert nb.predict(model,'verify password account')['label']=='phishing'
    assert nb.predict(model,'meeting agenda calendar')['label']=='legitimate'
    p=nb.predict(model,'verify password meeting agenda account')
    assert math.isclose(p['score_log_odds'],p['prior_log_odds']+p['remaining_log_odds']+
        sum(x['contribution'] for x in p['top_contributions']),abs_tol=1e-10)

def test_unknown_text_abstains_instead_of_prior_only_decision():
    model=nb.fit([dict(label=c,text='shared common word') for c in ['legitimate','phishing']],1)
    result=nb.predict(model,'zzqvw zzqvx')
    assert result['abstained'] and result['label'] is None and result['phishing_probability'] is None

def test_vocabulary_does_not_read_validation_text():
    rows=[dict(label=c,text='shared common training') for c in ['legitimate','phishing']]
    model=nb.fit(rows,1)
    assert 'validationonly' not in model['log_probability']['phishing']

def test_public_split_is_disjoint_and_original_synthetic_classes_are_absent():
    base=ROOT/'docs/research/benchmark/public_email'
    split=json.loads((base/'split_manifest.json').read_text())
    dev=set(split['development']);test=set(split['test'])
    assert not dev&test
    assert sum(map(len,split['cv_validation']))==len(dev)
    assert set().union(*map(set,split['cv_validation']))==dev
    report=json.loads((base/'training_results.json').read_text())
    assert set(report['development_classes'])=={'phishing','legitimate'}
    assert report['dataset']['revision']=='536179437b7d5ffc709cd003e3d063f07223affe'

def test_missing_model_fails_explicitly(monkeypatch):
    monkeypatch.setenv('PHISHING_MODEL_PATH',str(ROOT/'missing-public-model.json'))
    with pytest.raises(FileNotFoundError):nb.analyze('verify password account')

def test_persistence_failure_returns_503_not_an_unaudited_success():
    from fastapi import HTTPException
    from sqlalchemy.exc import SQLAlchemyError
    from app.routers.email_analysis import analyze_suspicious_email,EmailAnalysisPayload
    class BrokenSession:
        def get_bind(self):return SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))
        def add(self,entry):pass
        def commit(self):raise SQLAlchemyError('injected local unit-test failure')
        def rollback(self):self.rolled_back=True
    db=BrokenSession()
    with pytest.raises(HTTPException) as caught:
        analyze_suspicious_email(EmailAnalysisPayload(body='verify password account urgent'),
            SimpleNamespace(id=None),db)
    assert caught.value.status_code==503 and db.rolled_back
