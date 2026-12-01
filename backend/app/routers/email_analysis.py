"""Authenticated public-email model inference with PostgreSQL audit persistence."""
import hashlib
import logging
import time
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app import models
from app.auth import get_current_user
from app.database import get_db
from app.services import phishing_analyzer

log=logging.getLogger(__name__)
router=APIRouter(prefix='/api/v1/chat',tags=['chat'])

class EmailAnalysisPayload(BaseModel):
    sender: str=Field(default='',max_length=512)
    subject: str=Field(default='',max_length=1000)
    body: str=Field(default='',max_length=20000)

    @model_validator(mode='after')
    def meaningful_content(self):
        if not (self.subject.strip() or self.body.strip()):
            raise ValueError('Debe incluir asunto o cuerpo del correo')
        return self

@router.post('/analyze-email',responses={401:{'description':'Autenticación requerida'},
    422:{'description':'Contenido vacío o demasiado largo'},
    503:{'description':'Modelo entrenado o persistencia PostgreSQL no disponibles'}})
def analyze_suspicious_email(payload:EmailAnalysisPayload,
    user:models.User=Depends(get_current_user),db:Session=Depends(get_db)):
    """Analyze using pinned English public-email model; retain heuristic signals separately.

    trained_model.phishing_probability is not calibrated. An abstention produces
    label=null and risk_score=null. Successful responses persist model provenance
    and outcome in PostgreSQL audit_log, without sender/body or explanation terms.
    """
    started=time.perf_counter()
    try:
        result=phishing_analyzer.analyze_email(payload.sender,payload.subject,payload.body)
    except (OSError,ValueError,KeyError):
        log.exception('phishing_model_unavailable')
        raise HTTPException(status_code=503,detail='Modelo de correos no disponible')
    analysis_id=str(uuid.uuid4())
    prediction=result['trained_model']
    entry=models.AuditLog(user_id=user.id,module='phishing',action='analyze_email',
        entity='email_analysis',entity_id=analysis_id,
        input={'content_sha256':hashlib.sha256((payload.subject+'\n'+payload.body).encode()).hexdigest(),
               'characters':len(payload.subject)+len(payload.body)},
        output={k:prediction[k] for k in ['model_version','artifact_sha256','dataset_id','dataset_revision',
                'label','phishing_probability','abstained','probability_calibrated']},result='ok')
    try:
        if db.get_bind().dialect.name!='postgresql':
            raise ValueError('PostgreSQL required')
        db.add(entry);db.commit()
    except (SQLAlchemyError,ValueError):
        db.rollback();log.exception('phishing_audit_failed')
        raise HTTPException(status_code=503,detail='No se pudo registrar el análisis en PostgreSQL')
    result.update(analysis_id=analysis_id,processing_ms=round((time.perf_counter()-started)*1000,3))
    return result
