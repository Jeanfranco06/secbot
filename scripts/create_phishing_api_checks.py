from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from app.services import phishing_model
local=ROOT/'ops/local-validation';env=json.loads((local/'postman_environment.json').read_text())
examples={}
with (ROOT/'docs/research/benchmark/public_email/partitions.jsonl').open(encoding='utf-8') as f:
    for line in f:
        row=json.loads(line)
        if row['split']=='test' and row['label'] not in examples:
            result=phishing_model.analyze(row['text'])
            if result['label']==row['label']:examples[row['label']]=row['text']
        if len(examples)==2:break
for c,t in examples.items():env['values'].append(dict(key='public_'+c,value=t,enabled=True))
(local/'postman_environment.json').write_text(json.dumps(env,ensure_ascii=False,indent=2),encoding='utf-8')
def request(name,body,script,auth=True,path='/api/v1/chat/analyze-email',method='POST'):
    headers=[dict(key='Content-Type',value='application/json')]
    if auth:headers.append(dict(key='Authorization',value='Bearer {{access_token}}'))
    result=dict(name=name,request=dict(method=method,header=headers,url='{{base_url}}'+path),
        event=[dict(listen='test',script=dict(type='text/javascript',exec=script.splitlines()))])
    if body is not None:result['request']['body']=dict(mode='raw',raw=json.dumps(body,ensure_ascii=False))
    return result
common="""pm.test('HTTP 200',()=>pm.response.to.have.status(200));
const r=pm.response.json();
pm.test('trained public model',()=>pm.expect(r.analysis_mode).to.eql('trained_public_email_nb'));
pm.test('source revision',()=>pm.expect(r.trained_model.dataset_revision).to.eql('536179437b7d5ffc709cd003e3d063f07223affe'));
pm.test('audited analysis identifier',()=>pm.expect(r.analysis_id).to.match(/^[0-9a-f-]{36}$/));
pm.test('measured processing time',()=>pm.expect(r.processing_ms).to.be.at.least(0));
pm.test('not calibrated',()=>pm.expect(r.trained_model.probability_calibrated).to.eql(false));
pm.test('explanation reconstructs score',()=>{
 const m=r.trained_model;const score=m.prior_log_odds+m.remaining_log_odds+m.top_contributions.reduce((s,v)=>s+v.contribution,0);
 pm.expect(Math.abs(score-m.score_log_odds)).to.be.below(1e-8);
});"""
items=[request('PostgreSQL health',None,"pm.test('HTTP 200',()=>pm.response.to.have.status(200)); pm.test('PostgreSQL 16',()=>{const r=pm.response.json();pm.expect(r.database).to.eql('PostgreSQL');pm.expect(r.version).to.include('PostgreSQL 16');});",False,'/health','GET'),
 request('Unauthenticated request',dict(body='Test message'),"pm.test('Authentication enforced',()=>pm.expect([401,403]).to.include(pm.response.code));",False),
 request('Empty content',dict(sender='fixture@example.invalid',body='  '),"pm.test('Reject sender-only input',()=>pm.response.to.have.status(422));"),
 request('Oversized content',dict(body='x'*20001),"pm.test('Input length enforced',()=>pm.response.to.have.status(422));"),
 request('Public phishing email',dict(body='{{public_phishing}}'),common+"\npm.test('Phishing detected',()=>pm.expect(r.trained_model.label).to.eql('phishing'));pm.collectionVariables.set('first_id',r.analysis_id);"),
 request('Public legitimate email',dict(body='{{public_legitimate}}'),common+"\npm.test('Legitimate classified',()=>pm.expect(r.trained_model.label).to.eql('legitimate'));"),
 request('Out of vocabulary abstention',dict(body='zzqxvab zzqxvac zzqxvad'),common+"\npm.test('Abstention is explicit',()=>{pm.expect(r.trained_model.abstained).to.eql(true);pm.expect(r.trained_model.label).to.eql(null);pm.expect(r.risk_score).to.eql(null);pm.expect(r.verdict_level).to.eql('warning');});"),
 request('Repeated request provenance',dict(body='{{public_phishing}}'),common+"\npm.test('New audit id for each request',()=>pm.expect(r.analysis_id).not.to.eql(pm.collectionVariables.get('first_id')));"),]
# Insert values safely into JSON request bodies after variable interpolation.
for item in items:
    body=item['request'].get('body',{}).get('raw','')
    if '{{public_' in body:
        label='phishing' if '{{public_phishing}}' in body else 'legitimate'
        item['event'].insert(0,dict(listen='prerequest',script=dict(type='text/javascript',exec=[
            f"pm.request.body.update(JSON.stringify({{body:pm.environment.get('public_{label}')}}));"])))
collection=dict(info=dict(name='SecBot public email model and PostgreSQL',schema='https://schema.getpostman.com/json/collection/v2.1.0/collection.json'),item=items)
dest=ROOT/'postman/collections';dest.mkdir(parents=True,exist_ok=True)
(dest/'phishing_public_model.json').write_text(json.dumps(collection,ensure_ascii=False,indent=2),encoding='utf-8')
print('Prepared',len(items),'HTTP requests; credentials and public examples remain in ignored local environment')
