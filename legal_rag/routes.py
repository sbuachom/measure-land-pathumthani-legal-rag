"""Flask API; PDF content is served only by allowlisted manifest ID."""
from flask import Blueprint,Response,request,jsonify,send_file
from .integration import assess,CASES,ENGINE,PDF_CASES
from .pdf_rag import DOCS,ROOT,corpus_health,MANIFEST
from .rerank import ServiceUnavailableError,render_rerank_page,rerank_clauses
def create_legal_blueprint(jobs,job_inputs):
    bp=Blueprint('legal_rag',__name__)
    @bp.get('/api/v1/legal/health')
    def health():
        return jsonify(status='pdf_rag_ready',model_requested=ENGINE.model,model_health='not_verified',synthetic_cases=len(CASES),corpus=corpus_health())
    @bp.get('/api/v1/legal/cases')
    def cases():
        return jsonify([{k:c[k] for k in ('case_id','scenario','zones','facts')} for c in CASES.values()])
    @bp.get('/api/v1/legal/pdf-cases')
    def pdf_cases():
        return jsonify([dict(case_id=k,**v) for k,v in PDF_CASES.items()])
    @bp.get('/api/v1/legal/corpus')
    def corpus():
        return jsonify(MANIFEST)
    @bp.get('/api/v1/legal/pdf/<doc_id>')
    def pdf(doc_id):
        d=DOCS.get(doc_id)
        if not d or not d.get('file') or not (ROOT/d['file']).is_file():return jsonify(error='PDF_NOT_AVAILABLE'),404
        return send_file(ROOT/d['file'],mimetype='application/pdf',download_name=d['file'],as_attachment=False)
    @bp.post('/api/v1/legal/assess')
    def legal_assess():
        if not request.is_json:return jsonify(error='UNSUPPORTED_MEDIA_TYPE'),415
        if request.content_length and request.content_length>65536:return jsonify(error='PAYLOAD_TOO_LARGE'),413
        body=request.get_json(silent=True)
        if body is None:return jsonify(error='INVALID_JSON'),400
        try:return jsonify(assess(body,jobs,job_inputs))
        except (ValueError,TypeError,KeyError) as ex:return jsonify(error='INVALID_FIELD',message=str(ex)),422
    @bp.post('/api/v1/legal/rerank')
    def legal_rerank():
        if not request.is_json:return jsonify(error='UNSUPPORTED_MEDIA_TYPE'),415
        raw=request.get_data()
        if (request.content_length and request.content_length>16384) or len(raw)>16384:
            return jsonify(error='PAYLOAD_TOO_LARGE'),413
        body=request.get_json(silent=True)
        if body is None:return jsonify(error='INVALID_JSON'),400
        try:return jsonify(rerank_clauses(body))
        except (ValueError,TypeError,KeyError) as ex:return jsonify(error='INVALID_FIELD',message=str(ex)),422
        except ServiceUnavailableError as ex:return jsonify(error=ex.code,message=str(ex)),503
    @bp.get('/experiments/rerank')
    def experiments_rerank_page():
        return Response(render_rerank_page(),mimetype='text/html')
    return bp
