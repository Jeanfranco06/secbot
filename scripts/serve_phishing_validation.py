"""Runs the production email router with real JWT auth and isolated PostgreSQL.
No RAG/LLM dependencies are imported. This is an explicit subsystem validation,
not a replacement entry point for the full production application.
"""
import json
import os
from pathlib import Path
import secrets
import sys
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
os.environ.setdefault('DATABASE_URL','postgresql+psycopg://secbot_validation@127.0.0.1:55433/postgres')
os.environ['JWT_ALGORITHM']='HS256'
os.environ['JWT_SECRET']=secrets.token_urlsafe(48)
os.environ['ENV']='test'
from fastapi import FastAPI
from app import models
from app.database import Base,engine,SessionLocal
from app.auth import create_token
from app.routers.email_analysis import router
Base.metadata.create_all(engine)
with SessionLocal() as db:
    email='isolated-validation@example.invalid'
    user=db.query(models.User).filter_by(email=email).first()
    if not user:
        user=models.User(id=uuid.uuid4(),email=email,full_name='Functional validation fixture',is_active=True)
        db.add(user);db.commit();db.refresh(user)
    token=create_token(str(user.id),[],30,'access')
local=ROOT/'ops/local-validation';local.mkdir(exist_ok=True)
(local/'postman_environment.json').write_text(json.dumps(dict(name='isolated-phishing-validation',
    values=[dict(key='base_url',value='http://127.0.0.1:58031',enabled=True),
            dict(key='access_token',value=token,enabled=True,type='secret')],
    _postman_variable_scope='environment'),indent=2),encoding='utf-8')
app=FastAPI(title='SecBot production email router subsystem validation')
app.include_router(router)
@app.get('/health')
def health():
    from sqlalchemy import text
    with engine.connect() as conn:version=conn.execute(text('select version()')).scalar()
    return dict(status='ok',database='PostgreSQL',version=version,scope='production email router only')
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=58031,log_level='warning')
