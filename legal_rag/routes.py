"""Flask API; PDF content is served only by allowlisted manifest ID."""
from flask import Blueprint,Response,request,jsonify,send_file
from .integration import assess,CASES,ENGINE,PDF_CASES
from .pdf_rag import DOCS,ROOT,corpus_health,MANIFEST
from .rerank import ServiceUnavailableError,render_rerank_page,rerank_clauses
from .gis import lookup as gis_lookup, status as gis_status, GisUnavailable, DEMO_FILE, MAX_IMPORT_BYTES
from shapely.errors import GEOSException
from .parcels import viewport as parcel_viewport, status as parcel_status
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
    @bp.get('/api/v1/parcels/status')
    def cadastral_status():
        return jsonify(parcel_status())
    @bp.get('/api/v1/parcels/viewport')
    def cadastral_viewport():
        try:
            bounds=[float(request.args[k]) for k in ('west','south','east','north')]
            return jsonify(parcel_viewport(*bounds))
        except (ValueError,TypeError,KeyError) as ex:return jsonify(error='INVALID_VIEWPORT',message=str(ex)),422
    @bp.get('/api/v1/legal/gis/status')
    def zoning_status():
        return jsonify(gis_status())
    @bp.get('/api/v1/legal/gis/sample')
    def zoning_sample():
        return send_file(DEMO_FILE, as_attachment=True, download_name='gis.demo.geojson', mimetype='application/geo+json')
    @bp.post('/api/v1/legal/gis/lookup')
    def zoning_lookup():
        if not request.is_json:return jsonify(error='UNSUPPORTED_MEDIA_TYPE'),415
        # Allow a modest temporary file import, not an arbitrary server upload.
        if request.content_length and request.content_length>MAX_IMPORT_BYTES+65536:
            return jsonify(error='PAYLOAD_TOO_LARGE'),413
        raw=request.get_data()
        if len(raw)>MAX_IMPORT_BYTES+65536:return jsonify(error='PAYLOAD_TOO_LARGE'),413
        body=request.get_json(silent=True)
        if not isinstance(body,dict):return jsonify(error='INVALID_JSON'),400
        try:
            mode=body.get('mode')
            fields={'actual':{'mode','geometry'},'demo':{'mode','demo_case'},'import':{'mode','geometry','dataset','source_label'}}
            if not isinstance(mode,str) or mode not in fields or set(body)-fields[mode]:
                raise ValueError('invalid GIS lookup fields')
            return jsonify(gis_lookup(mode,body.get('geometry'),body.get('demo_case','multi'),body.get('dataset'),body.get('source_label')))
        except GisUnavailable as ex:return jsonify(error='GIS_DATA_UNAVAILABLE',message=str(ex)),503
        except (ValueError,TypeError,KeyError,GEOSException) as ex:return jsonify(error='INVALID_GIS_INPUT',message=str(ex)),422
    @bp.post('/api/v1/legal/assess')
    def legal_assess():
        if not request.is_json:return jsonify(error='UNSUPPORTED_MEDIA_TYPE'),415
        if request.content_length and request.content_length>65536:return jsonify(error='PAYLOAD_TOO_LARGE'),413
        body=request.get_json(silent=True)
        if body is None:return jsonify(error='INVALID_JSON'),400
        try:return jsonify(assess(body,jobs,job_inputs))
        except GisUnavailable as ex:return jsonify(error='GIS_DATA_UNAVAILABLE',message=str(ex)),503
        except (ValueError,TypeError,KeyError,GEOSException) as ex:return jsonify(error='INVALID_FIELD',message=str(ex)),422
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
