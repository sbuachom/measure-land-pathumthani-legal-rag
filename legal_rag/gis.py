"""Whole-parcel zoning overlay. No browser, network lookup, or inferred zoning.
Actual data must be a reviewed, versioned operator dataset. Imported files
and the fixed example are separate, explicitly unverified/synthetic modes.
"""
from collections import defaultdict, OrderedDict
from datetime import date
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json, math, os, time, threading
from uuid import uuid4
from urllib.parse import urlparse

from pyproj import Transformer
from shapely.geometry import shape, mapping, Polygon, MultiPolygon
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree
from shapely.errors import GEOSException

from .zoning import zoning_identity, normalize_code, explicit_color

ROOT = Path(__file__).resolve().parents[1]
MAX_DATA_BYTES = 64 * 1024 * 1024
MAX_IMPORT_BYTES = 10 * 1024 * 1024
MAX_FEATURES = 50000
# Projection for the Pathum Thani study region, not a province boundary.
TO_METRIC = Transformer.from_crs("EPSG:4326", "EPSG:32647", always_xy=True)
TO_WGS84 = Transformer.from_crs("EPSG:32647", "EPSG:4326", always_xy=True)
SCOPE = (100.0, 13.5, 101.5, 14.7)
DEMO_SOURCE = {"dataset_id": "GIS-DEMO-NOT-REAL", "source_label": "ชุดรูปแปลงสังเคราะห์สำหรับทดสอบเท่านั้น", "data_date": None, "source_url": None, "reviewed": False}


class GisUnavailable(Exception):
    """No usable reference data. This is not a zoning decision."""


def _in_scope(bounds):
    return (len(bounds) == 4 and all(math.isfinite(x) for x in bounds)
            and SCOPE[0] <= bounds[0] <= bounds[2] <= SCOPE[2]
            and SCOPE[1] <= bounds[1] <= bounds[3] <= SCOPE[3])


def _polygon(raw, label):
    if not isinstance(raw, dict) or raw.get("type") not in ("Polygon", "MultiPolygon"):
        raise ValueError(f"{label}: ต้องเป็น Polygon / MultiPolygon")
    try:
        g = shape(raw)
    except (ValueError, TypeError, IndexError, GEOSException) as exc:
        raise ValueError(f"{label}: พิกัดไม่ถูกต้อง") from exc
    if g.is_empty or g.has_z or not g.is_valid or not _in_scope(g.bounds):
        raise ValueError(f"{label}: รูปทรงไม่ถูกต้อง หรืออยู่นอกขอบเขตพิกัด WGS84 ของพื้นที่ศึกษา")
    g = transform(TO_METRIC.transform, g)
    if not g.is_valid or g.is_empty or not math.isfinite(g.area) or g.area <= 0:
        raise ValueError(f"{label}: ไม่สามารถคำนวณพื้นที่ได้")
    return g


def _polygonal(g):
    """Remove zero-area line/point intersections; preserve holes and multipolygons."""
    if isinstance(g, (Polygon, MultiPolygon)):
        return g
    return unary_union([_polygonal(x) for x in g.geoms if x.area > 0]) if hasattr(g, "geoms") else Polygon()


class ZoneDataset:
    def __init__(self, collection, source, *, kind):
        if not isinstance(collection, dict) or collection.get("type") != "FeatureCollection":
            raise ValueError("GIS ต้องเป็น GeoJSON FeatureCollection")
        if collection.get("crs") is not None:
            raise ValueError("ใช้ GeoJSON WGS84 EPSG:4326 (longitude, latitude) เท่านั้น ไม่รับ crs แบบเก่า")
        features = collection.get("features")
        if not isinstance(features, list) or not 0 < len(features) <= MAX_FEATURES:
            raise ValueError(f"GIS ต้องมี 1–{MAX_FEATURES:,} features")
        if kind in ("reference", "import") and collection.get("synthetic") is not None:
            raise ValueError("ห้ามใช้ชุดข้อมูลที่มีป้าย synthetic เป็นข้อมูลจริง")
        self.source = source
        self.kind = kind
        self.geoms, self.identities = [], []
        for i, feature in enumerate(features, 1):
            if not isinstance(feature, dict) or feature.get("type") != "Feature":
                raise ValueError(f"Feature {i}: ไม่ใช่ GeoJSON Feature")
            props = feature.get("properties")
            if not isinstance(props, dict):
                raise ValueError(f"Feature {i}: ไม่พบ properties")
            if kind in ("reference", "import") and props.get("synthetic"):
                raise ValueError("ห้ามใช้ feature สมมติเป็นข้อมูลจริง")
            plan, code, color = (props.get(k) for k in ("plan_name", "zone_code", "zone_color"))
            # No inference from the map color pixels or code: all three fields required.
            if not all(isinstance(x, str) and 0 < len(x.strip()) <= 200 for x in (plan, code, color)):
                raise ValueError(f"Feature {i}: ต้องมี plan_name, zone_code, zone_color เป็นข้อความ")
            if not normalize_code(code) or not explicit_color(color):
                raise ValueError(f"Feature {i}: เลขบริเวณหรือชื่อสีไม่ถูกต้อง")
            if "ปทุมธานี" not in plan:
                raise ValueError(f"Feature {i}: ชื่อผังต้องระบุจังหวัดปทุมธานี")
            ident = zoning_identity(plan.strip(), code.strip(), color.strip())
            if ident["routing"].get("legend_conflict"):
                raise ValueError(f"Feature {i}: สีขัดกับข้อมูลผังในคลัง PDF ต้องตรวจต้นฉบับก่อน")
            ident["routing"]["color_source"] = {"reference": "GIS reference layer (operator reviewed)",
                "import": "user_supplied_GIS_unverified", "demo": "synthetic_GIS_example"}[kind]
            ident["source"] = source.get("source_url") or source["source_label"]
            self.identities.append(ident)
            self.geoms.append(_polygon(feature.get("geometry"), f"Feature {i}"))
        self.tree = STRtree(self.geoms)

    def overlay(self, parcel_geometry, *, geometry_hash):
        parcel = _polygon(parcel_geometry, "Polygon ที่ดิน")
        total = parcel.area
        # Union geometries of the SAME zoning identity. Different identities
        # occupying the same nonzero area remain disputed (never assign precedence).
        parts = defaultdict(list)
        identities = {}
        for ix in self.tree.query(parcel, predicate="intersects"):
            i = int(ix)
            ident = self.identities[i]
            key = (ident["routing"]["plan_name"], ident["zone_code"], ident["zone_color"])
            clipped = _polygonal(parcel.intersection(self.geoms[i]))
            if clipped.area > 0:
                parts[key].append(clipped)
                identities[key] = ident
        grouped = {k: unary_union(v) for k, v in parts.items()}
        covered = Polygon()
        disputed = Polygon()
        for g in grouped.values():
            disputed = unary_union([disputed, covered.intersection(g)])
            covered = unary_union([covered, g])
        disputed = _polygonal(disputed)
        unknown = _polygonal(parcel.difference(covered))
        # Preserve unknown and conflicting areas, including very small slivers.
        # The small tolerance below is numerical only (not a legal de minimis rule).
        eps = max(0.0001, total * 1e-10)
        zone_rows = []
        for k, g in grouped.items():
            unique = _polygonal(g.difference(disputed))
            if unique.area <= eps:
                continue
            pct = 100 * unique.area / total
            zone_rows.append({
                **identities[k], "area_m2": round(unique.area, 2), "share_pct": round(pct, 4),
                "intersection_geometry": mapping(transform(TO_WGS84.transform, unique))
            })
        zone_rows.sort(key=lambda row: (-row["area_m2"], row["zone_code"], row["zone_color"]))
        coverage = 100 * covered.area / total
        uncovered = unknown.area
        conflicts = disputed.area
        status = ("no_match" if covered.area <= eps else "conflict" if conflicts > eps else
                  "partial" if uncovered > eps else "single_zone" if len(zone_rows) == 1 else "multiple_zones")
        return {"status": status, "kind": self.kind, "synthetic": self.kind == "demo",
                "unverified_import": self.kind == "import", "dataset": self.source,
                "geometry_hash": geometry_hash, "area_method": "Planar overlay in WGS84 / UTM zone 47N (EPSG:32647); approximate, not cadastral area",
                "parcel_area_m2": round(total, 2), "coverage_pct": round(coverage, 4),
                "uncovered_area_m2": round(uncovered, 2), "uncovered_pct": round(100 * uncovered / total, 4),
                "conflict_area_m2": round(conflicts, 2), "conflict_pct": round(100 * conflicts / total, 4),
                "zones": zone_rows, "parcel_geometry": parcel_geometry,
                "warning": "สัดส่วน GIS คือพื้นที่ทับซ้อน ไม่ใช่เปอร์เซ็นต์ที่กฎหมายอนุญาตจัดสรรหรือพื้นที่ขาย"
                }


def _paths():
    folder = Path(os.environ.get("PATHUM_GIS_DIR", ROOT / "data" / "gis")).expanduser()
    return folder / "pathumthani.geojson", folder / "manifest.json"


def _source(manifest):
    required = ("dataset_id", "source_url", "data_date", "reviewed_by", "source_note", "sha256")
    if not isinstance(manifest, dict) or any(not isinstance(manifest.get(k), str) or not manifest[k].strip() for k in required):
        raise ValueError("GIS manifest ขาดแหล่งข้อมูล วันที่ ผู้ตรวจ หรือ checksum")
    url = urlparse(manifest["source_url"])
    if url.scheme not in ("https", "http") or not url.hostname or url.username or url.password:
        raise ValueError("GIS manifest ต้องระบุ URL แหล่งข้อมูล")
    if date.fromisoformat(manifest["data_date"]) > date.today():
        raise ValueError("วันที่ข้อมูล GIS อยู่ในอนาคต")
    if manifest.get("province") != "ปทุมธานี" or manifest.get("crs") != "EPSG:4326" or manifest.get("reviewed") is not True:
        raise ValueError("GIS manifest ต้องระบุจังหวัดปทุมธานี, EPSG:4326 และการตรวจสอบโดยผู้ดูแล")
    return {"dataset_id": manifest["dataset_id"], "source_url": manifest["source_url"],
            "data_date": manifest["data_date"], "reviewed_by": manifest["reviewed_by"],
            "source_label": manifest["source_note"], "sha256": manifest["sha256"], "reviewed": True}


@lru_cache(maxsize=2)
def _load_reference(data_path, manifest_path, data_stat, manifest_stat):
    del data_stat, manifest_stat  # mtime/size key determines when to reread.
    raw = Path(data_path).read_bytes()
    if len(raw) > MAX_DATA_BYTES:
        raise ValueError("GIS reference file exceeds 64 MiB")
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    source = _source(manifest)
    if sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError("GIS reference checksum mismatch")
    return ZoneDataset(json.loads(raw), source, kind="reference")


def reference():
    data, manifest = _paths()
    if not data.is_file() or not manifest.is_file():
        raise GisUnavailable("ยังไม่มีชุดข้อมูลขอบเขตผังย่อยจริงของปทุมธานีในระบบ (GeoJSON + manifest)")
    try:
        a, b = data.stat(), manifest.stat()
        if a.st_size > MAX_DATA_BYTES or b.st_size > 65536:
            raise ValueError("GIS file too large")
        return _load_reference(str(data), str(manifest), (a.st_mtime_ns, a.st_size), (b.st_mtime_ns, b.st_size))
    except (ValueError, OSError, GEOSException, TypeError) as exc:
        raise GisUnavailable(f"ชุดข้อมูลอ้างอิง GIS ยังไม่ผ่านการตรวจสอบ: {exc}") from exc


def status():
    try:
        ds = reference()
    except GisUnavailable as exc:
        return {"status": "not_ready", "message": str(exc), "feature_count": 0}
    return {"status": "ready", "feature_count": len(ds.geoms), "dataset": ds.source,
            "message": "พร้อมตรวจ GIS ตามรุ่นข้อมูลที่ติดตั้ง ไม่ใช่หนังสือรับรอง DPT"}


def rectangle(x0, y0, x1, y1):
    return {"type": "Polygon", "coordinates": [[[x0,y0],[x1,y0],[x1,y1],[x0,y1],[x0,y0]]]}


DEMO_PARCELS = {
    "single": rectangle(100.5502, 14.0002, 100.5510, 14.0010),
    "multi": rectangle(100.5502, 14.0002, 100.5538, 14.0018),
    "gap": rectangle(100.5532, 14.0002, 100.5548, 14.0018),
}
DEMO_FILE = ROOT / "data" / "gis.demo.geojson"


@lru_cache(maxsize=1)
def demo_dataset():
    return ZoneDataset(json.loads(DEMO_FILE.read_text(encoding="utf-8")), DEMO_SOURCE, kind="demo")


def lookup(mode, geometry=None, demo_case="multi", dataset=None, source_label=None):
    from .integration import validate_polygon
    if mode == "demo":
        if demo_case not in DEMO_PARCELS:
            raise ValueError("unknown GIS demo case")
        if geometry is not None or dataset is not None:
            raise ValueError("GIS demo uses its own synthetic parcel and dataset only")
        geom, fingerprint, _ = validate_polygon(DEMO_PARCELS[demo_case])
        return demo_dataset().overlay(geom, geometry_hash=fingerprint)
    geom, fingerprint, _ = validate_polygon(geometry)
    if mode == "actual":
        if dataset is not None:
            raise ValueError("do not supply a client dataset for actual mode")
        return reference().overlay(geom, geometry_hash=fingerprint)
    if mode == "import":
        if not isinstance(source_label, str) or not source_label.strip() or len(source_label) > 200:
            raise ValueError("ระบุชื่อไฟล์หรือแหล่งข้อมูล GIS")
        source = {"dataset_id": "USER-IMPORT-UNVERIFIED", "source_label": source_label.strip(),
                  "source_url": None, "data_date": None, "reviewed": False}
        imported = ZoneDataset(dataset, source, kind="import")
        output = imported.overlay(geom, geometry_hash=fingerprint)
        return _save_import(output)
    raise ValueError("GIS mode must be actual, import or demo")


# Imported files are never installed as reference data. Cache only the clipped
# response, keyed by random ID and the server-calculated exact parcel hash.
_IMPORT_TTL = 900
_IMPORT_LIMIT = 32
_import_cache = OrderedDict()
_import_lock = threading.Lock()


def _prune(now):
    for k, (expires, _) in list(_import_cache.items()):
        if expires <= now:
            del _import_cache[k]
    while len(_import_cache) >= _IMPORT_LIMIT:
        _import_cache.popitem(last=False)


def _save_import(output):
    now = time.monotonic()
    # Limit cache pressure without accepting client-supplied zoning conclusions.
    if len(json.dumps(output, ensure_ascii=False).encode("utf8")) > 2 * 1024 * 1024:
        raise ValueError("ผล GIS ที่นำเข้ามีรายละเอียดมากเกินไป กรุณาตัดเฉพาะพื้นที่ศึกษา")
    token = str(uuid4())
    output = {**output, "lookup_id": token}
    with _import_lock:
        _prune(now)
        _import_cache[token] = (now + _IMPORT_TTL, output)
    return output


def imported_result(token, geometry_hash):
    if not isinstance(token, str):
        raise ValueError("กรุณานำเข้า GIS และตรวจแปลงก่อน")
    with _import_lock:
        entry = _import_cache.get(token)
        if not entry or entry[0] <= time.monotonic() or entry[1]["geometry_hash"] != geometry_hash:
            raise ValueError("ผล GIS นำเข้าหมดอายุหรือไม่ตรง Polygon กรุณาตรวจใหม่")
        return entry[1]
