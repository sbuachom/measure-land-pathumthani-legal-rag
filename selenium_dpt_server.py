from flask import Flask, request, jsonify
from flask_cors import CORS

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from webdriver_manager.chrome import ChromeDriverManager

import requests
import os
import threading
import traceback
import uuid
import time
import math
import json
import base64
import shutil
import secrets
import hmac
import re

from legal_rag.browser_connector import browser_result


app = Flask(__name__)
CORS(app, origins=["http://localhost:5173", "http://127.0.0.1:5173"])

JOBS = {}
JOB_INPUTS = {}  # Geometry and point associated with each server-generated job
BROWSER_PENDING = {}  # one-time token; token is not sent to DPT
BROWSER_LOCK = threading.Lock()
BROWSER_JOB_TTL = 90

from legal_rag.routes import create_legal_blueprint
from legal_rag.integration import validate_polygon, point_in_polygon
from shapely.geometry import shape
from legal_rag.zoning import zoning_identity
app.register_blueprint(create_legal_blueprint(JOBS, JOB_INPUTS))

DPT_URL = "https://landuseplan.dpt.go.th/map/"
DPT_APPDATA_URL = "https://landuseplan.dpt.go.th/webservices/api/appdata"
BMA_URL = "https://cityplangis.bangkok.go.th/bma_cpudd/cmpweb"


class BangkokAreaDetected(Exception):
    pass


class DptNoResult(Exception):
    pass


class DptRenderingUnavailable(Exception):
    pass


def update_job(job_id, percent, message, result=None, error=None):
    done = percent >= 100 or error is not None
    JOBS[job_id] = {
        "success": True,
        "percent": percent,
        "progress": percent,
        "message": message,
        "result": result,
        "error": error,
        "done": done,
        "status": "error" if error else ("done" if done else "running")
    }


def is_empty_value(value):
    if value is None:
        return True
    value_text = str(value).strip()
    if value_text == "":
        return True
    return value_text.lower() in ["null", "none", "undefined", "-", "nan"]


def safe_json_loads(value):
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except Exception:
        return None


def decode_response_body(body_data):
    body = body_data.get("body", "")
    if body_data.get("base64Encoded"):
        try:
            return base64.b64decode(body).decode("utf-8", errors="replace")
        except Exception:
            return body
    return body


def normalize_rows_from_api(data):
    if isinstance(data, list):
        return data
    if not isinstance(data, dict):
        return []
    possible_keys = [
        "data", "Data", "result", "Result", "results", "Results",
        "items", "Items", "rows", "Rows", "value", "Value"
    ]
    for key in possible_keys:
        value = data.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            nested = normalize_rows_from_api(value)
            if nested:
                return nested
    return [data]


def pick_value(row, keys):
    for key in keys:
        if key in row and not is_empty_value(row.get(key)):
            return row.get(key)
    return ""


def get_type_number(type_id):
    if not type_id:
        return None
    text = str(type_id).upper().replace("TYPE", "").strip()
    try:
        return int(text)
    except Exception:
        return None



def find_type_rows_deep(data):
    """
    หา row ที่มี ID เป็น TYPE1-TYPE73 แบบ recursive เพราะ response ของ CPUDD
    บางครั้งซ้อนอยู่ใน data/result/value หลายชั้น
    """
    found = []

    def walk(value):
        if isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            item_id = value.get("ID") or value.get("id") or value.get("Id")
            if get_type_number(item_id) is not None:
                found.append(value)
            for child_value in value.values():
                if isinstance(child_value, (list, dict)):
                    walk(child_value)

    walk(data)
    return found

def parse_commandment_rows(data):
    """
    Parse CPUDD getCommandMent rows.

    Output:
    - TYPE1 ถึง TYPE73 เท่านั้น
    - แสดงเฉพาะ id, name, condition, status
    - condition None/empty => allowed
    - condition == ไม่อนุญาต => prohibited
    - อื่น ๆ => conditional
    """
    rows = find_type_rows_deep(data)
    if not rows:
        rows = normalize_rows_from_api(data)

    commands = []

    for row in rows:
        if not isinstance(row, dict):
            continue

        item_id = pick_value(row, ["ID", "id", "Id"])
        type_number = get_type_number(item_id)

        if type_number is None or type_number < 1 or type_number > 73:
            continue

        name = pick_value(row, [
            "name", "Name", "NAME",
            "title", "Title", "TITLE"
        ])

        condition = pick_value(row, [
            "condition", "Condition", "CONDITION",
            "codontion", "Codontion", "CODONTION",
            "condition_desc", "CONDITION_DESC", "ConditionDesc",
            "remark", "Remark", "REMARK"
        ])

        if is_empty_value(name):
            name = f"TYPE{type_number}"

        if is_empty_value(condition):
            status = "allowed"
            display_condition = ""
        elif str(condition).strip() == "ไม่อนุญาต":
            status = "prohibited"
            display_condition = "ไม่อนุญาต"
        else:
            status = "conditional"
            display_condition = str(condition).strip()

        commands.append({
            "id": f"TYPE{type_number}",
            "type_number": type_number,
            "name": str(name).strip(),
            "condition": display_condition,
            "status": status,
            "raw": row
        })

    commands.sort(key=lambda item: item["type_number"])
    return commands, rows

def click_element(driver, wait, by, selector):
    element = wait.until(EC.element_to_be_clickable((by, selector)))
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    time.sleep(0.3)
    driver.execute_script("arguments[0].click();", element)
    return element


def set_input_value(driver, input_element, value):
    """Set an input value in a way that works with Angular/PrimeNG controlled inputs."""
    driver.execute_script(
        r"""
        const input = arguments[0];
        const value = String(arguments[1]);
        const setter = Object.getOwnPropertyDescriptor(
            window.HTMLInputElement.prototype,
            'value'
        ).set;

        input.focus();
        setter.call(input, '');
        input.dispatchEvent(new Event('input', { bubbles: true }));

        setter.call(input, value);
        input.dispatchEvent(new Event('input', { bubbles: true }));
        input.dispatchEvent(new Event('change', { bubbles: true }));
        input.blur();
        """,
        input_element,
        str(value)
    )


def _visible_message_texts(driver):
    selectors = (
        ".p-message-detail, .p-message-wrapper, .p-toast-message-content, "
        ".p-dialog-content, p-messages, lup-message, [role='alert']"
    )
    texts = []
    try:
        for element in driver.find_elements(By.CSS_SELECTOR, selectors):
            try:
                if not element.is_displayed():
                    continue
                text = (element.text or "").strip()
                if text:
                    texts.append(text)
            except Exception:
                continue
    except Exception:
        pass
    return texts


def is_dpt_bangkok_alert(driver):
    # Use strong/complete phrases only. Generic words such as "พื้นที่กรุงเทพมหานคร"
    # can exist permanently in help/footer content and cause false positives.
    strong_phrases = [
        "หากต้องการตรวจสอบข้อมูลสำหรับพื้นที่กรุงเทพมหานคร",
        "หากต้องการตรวจสอบข้อมูลในพื้นที่กรุงเทพมหานคร",
        "ตรวจสอบข้อมูลสำหรับพื้นที่กรุงเทพมหานคร โปรดคลิกที่นี่",
    ]

    for text in _visible_message_texts(driver):
        lower = text.lower()
        if any(phrase.lower() in lower for phrase in strong_phrases):
            return True
        if "กรุงเทพมหานคร" in text and "โปรดคลิก" in text:
            return True

    # Require a visible result alert. Static help/footer text is not location evidence.
    return False


def is_dpt_no_result(driver):
    no_result_phrases = [
        "ไม่พบข้อมูล",
        "ไม่พบผลการค้นหา",
        "ไม่พบรายการ",
        "ไม่พบพื้นที่",
        "ไม่พบตำแหน่ง",
        "no data found",
        "no results found",
    ]
    for text in _visible_message_texts(driver):
        lower = text.lower()
        if any(phrase.lower() in lower for phrase in no_result_phrases):
            return True
    return False


def _find_dpt_payload(value):
    """Find the dict that actually contains DPT data/data2, even if wrapped."""
    if isinstance(value, dict):
        keys_lower = {str(k).lower() for k in value.keys()}
        if "data" in keys_lower or "data2" in keys_lower:
            return value
        for child in value.values():
            if isinstance(child, (dict, list)):
                found = _find_dpt_payload(child)
                if found:
                    return found
    elif isinstance(value, list):
        for child in value:
            if isinstance(child, (dict, list)):
                found = _find_dpt_payload(child)
                if found:
                    return found
    return None


def _dict_get_ci(data, key, default=None):
    if not isinstance(data, dict):
        return default
    if key in data:
        return data[key]
    key_lower = key.lower()
    for existing_key, value in data.items():
        if str(existing_key).lower() == key_lower:
            return value
    return default


def is_valid_dpt_appdata(api_data):
    parsed = parse_dpt_appdata(api_data)
    return bool(parsed.get("code") and not parsed.get("ambiguous"))



class BrowserNetworkCapture:
    """Persistent Chrome performance-log collector.

    Chrome performance logs are consumptive: once driver.get_log("performance")
    is read, those entries are gone. This collector keeps request/response state
    so DPT and BMA can inspect or replay the same request later.
    """

    def __init__(self, driver):
        self.driver = driver
        self.requests = {}
        self.response_meta = {}
        self.response_bodies = {}
        self.body_errors = {}
        self.finished_request_ids = set()

    def _ensure_request(self, request_id):
        if request_id not in self.requests:
            self.requests[request_id] = {
                "request_id": request_id,
                "url": "",
                "method": "",
                "headers": {},
                "extra_headers": {},
                "post_data": "",
                "payload": None,
                "timestamp": 0,
            }
        return self.requests[request_id]

    def poll(self):
        try:
            logs = self.driver.get_log("performance")
        except Exception as exc:
            self.body_errors["performance_log"] = str(exc)
            return 0

        loading_finished = []

        for entry in logs:
            try:
                message = json.loads(entry["message"])["message"]
                method = message.get("method")
                params = message.get("params", {})
                request_id = params.get("requestId")

                if method == "Network.requestWillBeSent" and request_id:
                    request = params.get("request", {}) or {}
                    current = self._ensure_request(request_id)
                    # Preserve ExtraInfo headers if ExtraInfo arrived first.
                    extra_headers = dict(current.get("extra_headers") or {})
                    current.update({
                        "request_id": request_id,
                        "url": request.get("url", "") or current.get("url", ""),
                        "method": request.get("method", "GET") or current.get("method", "GET"),
                        "headers": request.get("headers", {}) or current.get("headers", {}),
                        "extra_headers": extra_headers,
                        "post_data": request.get("postData", "") or current.get("post_data", ""),
                        "timestamp": params.get("timestamp", current.get("timestamp", 0)),
                    })
                    current["payload"] = safe_json_loads(current.get("post_data"))

                elif method == "Network.requestWillBeSentExtraInfo" and request_id:
                    current = self._ensure_request(request_id)
                    current["extra_headers"].update(params.get("headers", {}) or {})

                elif method == "Network.responseReceived" and request_id:
                    response = params.get("response", {}) or {}
                    self.response_meta[request_id] = {
                        "request_id": request_id,
                        "url": response.get("url", ""),
                        "status": response.get("status"),
                        "mime_type": response.get("mimeType", ""),
                        "headers": response.get("headers", {}) or {},
                    }

                elif method == "Network.loadingFinished" and request_id:
                    self.finished_request_ids.add(request_id)
                    loading_finished.append(request_id)

                elif method == "Network.loadingFailed" and request_id:
                    self.body_errors[request_id] = params.get("errorText") or "Network.loadingFailed"

            except Exception as exc:
                self.body_errors[f"parse_{len(self.body_errors)}"] = str(exc)

        # Reading at loadingFinished avoids racing responseReceived. If Chrome
        # transiently refuses the body, retry on later polls instead of losing it.
        candidates = set(loading_finished) | set(self.finished_request_ids)
        for request_id in candidates:
            if request_id in self.response_bodies:
                continue
            if request_id not in self.response_meta:
                continue
            try:
                body_data = self.driver.execute_cdp_cmd(
                    "Network.getResponseBody",
                    {"requestId": request_id}
                )
                self.response_bodies[request_id] = decode_response_body(body_data)
                self.body_errors.pop(request_id, None)
            except Exception as exc:
                self.body_errors[request_id] = str(exc)

        return len(logs)

    def matching_requests(self, keyword):
        keyword = (keyword or "").lower()
        rows = [
            req for req in self.requests.values()
            if keyword in str(req.get("url", "")).lower()
        ]
        rows.sort(key=lambda item: item.get("timestamp", 0))
        return rows

    def latest_request(self, keyword, predicate=None):
        rows = self.matching_requests(keyword)
        if predicate:
            rows = [row for row in rows if predicate(row)]
        return rows[-1] if rows else None

    def matching_json_responses(self, keyword):
        keyword = (keyword or "").lower()
        rows = []
        for request_id, body_text in self.response_bodies.items():
            meta = self.response_meta.get(request_id, {})
            if keyword not in str(meta.get("url", "")).lower():
                continue
            data = safe_json_loads(body_text)
            if data is not None:
                rows.append((data, meta))
        return rows


def get_network_capture(driver):
    capture = getattr(driver, "_landuse_network_capture", None)
    if capture is None:
        capture = BrowserNetworkCapture(driver)
        setattr(driver, "_landuse_network_capture", capture)
    return capture


def wait_for_json_response(
    driver,
    url_keyword,
    wait_seconds=15,
    validator=None,
    request_predicate=None,
):
    capture = get_network_capture(driver)
    end_time = time.time() + wait_seconds
    last_meta = None

    while time.time() < end_time:
        capture.poll()
        # Inspect newest responses first. DPT may call the same endpoint while
        # bootstrapping the page before it sends the real coordinate request.
        responses = capture.matching_json_responses(url_keyword)
        responses.sort(
            key=lambda item: capture.requests.get(
                item[1].get("request_id"), {}
            ).get("timestamp", 0),
            reverse=True,
        )
        for api_data, meta in responses:
            last_meta = meta
            request_info = capture.requests.get(meta.get("request_id"), {})
            if request_predicate and not request_predicate(request_info):
                continue
            if validator is None or validator(api_data):
                return api_data, {
                    "success": True,
                    "url": meta.get("url"),
                    "status_code": meta.get("status"),
                    "source": "browser_network",
                }
        time.sleep(0.25)

    capture.poll()
    return None, {
        "success": False,
        "message": f"ไม่พบ JSON response ที่ใช้ได้สำหรับ {url_keyword}",
        "last_response": last_meta,
        "request_count": len(capture.matching_requests(url_keyword)),
        "body_error_count": len(capture.body_errors),
    }


def _sanitize_browser_fetch_headers(request_info):
    browser_headers = {}
    browser_headers.update(request_info.get("headers") or {})
    browser_headers.update(request_info.get("extra_headers") or {})

    blocked = {
        "host", "content-length", "connection", "accept-encoding", "cookie",
        "origin", "referer", "user-agent", ":authority", ":method", ":path", ":scheme",
    }
    headers = {}
    for key, value in browser_headers.items():
        key_text = str(key)
        key_lower = key_text.lower()
        if key_lower in blocked or key_lower.startswith("sec-") or key_lower.startswith(":"):
            continue
        headers[key_text] = str(value)
    return headers


def replay_request_in_browser(driver, request_info, timeout_seconds=30):
    """Replay the exact request from page context so browser session/CORS/auth are preserved."""
    url = request_info.get("url")
    if not url:
        raise Exception("REPLAY_REQUEST_URL_MISSING")

    method = (request_info.get("method") or "GET").upper()
    headers = _sanitize_browser_fetch_headers(request_info)
    body = request_info.get("post_data") or None
    if method in ("GET", "HEAD"):
        body = None

    previous_timeout = driver.timeouts.script
    try:
        driver.set_script_timeout(timeout_seconds + 5)
        result = driver.execute_async_script(
            r"""
            const url = arguments[0];
            const method = arguments[1];
            const headers = arguments[2];
            const body = arguments[3];
            const timeoutMs = arguments[4];
            const done = arguments[arguments.length - 1];

            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), timeoutMs);
            const options = {
                method,
                headers,
                credentials: 'include',
                signal: controller.signal,
            };
            if (body !== null && method !== 'GET' && method !== 'HEAD') {
                options.body = body;
            }

            fetch(url, options)
                .then(async response => {
                    const text = await response.text();
                    clearTimeout(timer);
                    done({
                        ok: true,
                        status: response.status,
                        statusText: response.statusText,
                        url: response.url,
                        text,
                    });
                })
                .catch(error => {
                    clearTimeout(timer);
                    done({ok: false, error: String(error)});
                });
            """,
            url,
            method,
            headers,
            body,
            int(timeout_seconds * 1000),
        )
    finally:
        try:
            driver.set_script_timeout(previous_timeout)
        except Exception:
            pass

    if not isinstance(result, dict) or not result.get("ok"):
        raise Exception("BROWSER_REPLAY_FAILED: " + str((result or {}).get("error")))

    data = safe_json_loads(result.get("text"))
    if data is None:
        raise Exception(
            f"BROWSER_REPLAY_NOT_JSON status={result.get('status')}: "
            + str(result.get("text", ""))[:1000]
        )
    return data, {
        "success": True,
        "source": "browser_fetch_replay",
        "status_code": result.get("status"),
        "url": result.get("url") or url,
    }


def build_replay_headers(driver, request_info, default_origin=None, default_referer=None):
    browser_headers = {}
    browser_headers.update(request_info.get("headers") or {})
    browser_headers.update(request_info.get("extra_headers") or {})
    blocked_headers = {
        "host", "content-length", "connection", "accept-encoding",
        ":authority", ":method", ":path", ":scheme"
    }
    headers = {}
    for key, value in browser_headers.items():
        if not key:
            continue
        key_lower = str(key).lower()
        if key_lower in blocked_headers or key_lower.startswith(":"):
            continue
        headers[str(key)] = str(value)
    headers.setdefault("User-Agent", driver.execute_script("return navigator.userAgent;"))
    headers.setdefault("Accept", "application/json, text/plain, */*")
    if default_referer:
        headers.setdefault("Referer", default_referer)
    if default_origin:
        headers.setdefault("Origin", default_origin)
    return headers


def replay_request_with_requests(driver, request_info, default_origin=None, default_referer=None, timeout=30):
    session = requests.Session()
    for cookie in driver.get_cookies():
        name = cookie.get("name")
        value = cookie.get("value")
        if not name:
            continue
        try:
            session.cookies.set(name, value, domain=cookie.get("domain"), path=cookie.get("path", "/"))
        except Exception:
            session.cookies.set(name, value)

    url = request_info.get("url")
    method = (request_info.get("method") or "GET").upper()
    headers = build_replay_headers(driver, request_info, default_origin, default_referer)
    post_data = request_info.get("post_data") or None

    kwargs = {"headers": headers, "timeout": timeout}
    if method not in ("GET", "HEAD") and post_data is not None:
        kwargs["data"] = post_data

    response = session.request(method, url, **kwargs)
    try:
        data = response.json()
    except Exception:
        raise Exception(
            f"REQUESTS_REPLAY_NOT_JSON status={response.status_code}: " + response.text[:1000]
        )

    return data, {
        "success": True,
        "source": "requests_replay",
        "status_code": response.status_code,
        "url": response.url,
    }


def replay_captured_json_request(driver, request_info, default_origin=None, default_referer=None):
    browser_error = None
    try:
        return replay_request_in_browser(driver, request_info)
    except Exception as exc:
        browser_error = str(exc)
        print("Browser replay failed:", browser_error)

    try:
        data, debug = replay_request_with_requests(
            driver,
            request_info,
            default_origin=default_origin,
            default_referer=default_referer,
        )
        debug["browser_replay_error"] = browser_error
        return data, debug
    except Exception as exc:
        raise Exception(
            "CAPTURED_REQUEST_REPLAY_FAILED: browser=" + str(browser_error)
            + "; requests=" + str(exc)
        )


def get_dpt_appdata_from_network_response(driver, wait_seconds=15):
    api_data, _debug = wait_for_json_response(
        driver,
        "/webservices/api/appdata",
        wait_seconds=wait_seconds,
        validator=is_valid_dpt_appdata,
        request_predicate=lambda req: str(req.get("url","")).split("?")[0].rstrip("/")==DPT_APPDATA_URL and req.get("method","").upper()=="POST" and isinstance(req.get("payload"),dict) and bool(req["payload"].get("APP_DATA_PROCEDURE")),
    )
    if api_data is None:
        raise Exception("DPT_APPDATA_VALID_RESPONSE_NOT_FOUND")
    return api_data


def replay_dpt_appdata_request_from_browser(driver, wait_seconds=5):
    capture = get_network_capture(driver)
    end_time = time.time() + wait_seconds
    request_info = None

    while time.time() < end_time:
        capture.poll()
        request_info = capture.latest_request(
            "/webservices/api/appdata",
            predicate=lambda req: isinstance(req.get("payload"), dict)
            and bool(req.get("payload", {}).get("APP_DATA_PROCEDURE"))
        )
        if request_info:
            break
        time.sleep(0.25)

    if not request_info:
        raise Exception("DPT_APPDATA_REQUEST_WITH_APP_DATA_PROCEDURE_NOT_FOUND")

    api_data, debug = replay_captured_json_request(
        driver,
        request_info,
        default_origin="https://landuseplan.dpt.go.th",
        default_referer=DPT_URL,
    )

    if isinstance(api_data, dict):
        message = str(api_data.get("Message") or api_data.get("message") or "")
        if "Authorization has been denied" in message:
            raise Exception(
                "DPT_APPDATA_AUTHORIZATION_DENIED: "
                + json.dumps({
                    "status_code": debug.get("status_code"),
                    "source": debug.get("source"),
                    "url": debug.get("url"),
                }, ensure_ascii=False)
            )

    if not is_valid_dpt_appdata(api_data):
        raise Exception("DPT_APPDATA_REPLAY_RESPONSE_INVALID: " + json.dumps(api_data, ensure_ascii=False)[:1000])
    return api_data


def get_dpt_appdata_from_browser(driver):
    return get_dpt_appdata_from_network_response(driver)


from legal_rag.dpt_identity import parse_dpt_appdata, merge_identity, complete
from legal_rag.dpt_symbol import decode_dpt_symbol, is_dpt_usecode_url

def extract_dpt_page_summary(driver, wait_seconds=10):
    """Read the human-facing DPT summary without depending on Angular IDs."""
    end_time = time.time() + wait_seconds
    summary = {}

    while time.time() < end_time:
        try:
            summary = driver.execute_script(
                r"""
                const clean = value => String(value || '')
                    .replace(/\u00a0/g, ' ')
                    .replace(/[ \t]+/g, ' ')
                    .replace(/\s*\n\s*/g, '\n')
                    .trim();
                const textOf = el => clean(el && (el.innerText || el.textContent));
                const all = selector => Array.from(document.querySelectorAll(selector)).filter(el=>el.getClientRects().length && getComputedStyle(el).visibility!=='hidden');

                const planTitle = all('div.title, h1, h2, h3, h4, span.title, p.title, strong, b, div, span')
                    .filter(el => el.children.length===0 || el.matches('div.title,h1,h2,h3,h4,span.title,p.title,strong,b'))
                    .map(textOf)
                    .filter(text=>text.length<220 && text.includes('ผังเมืองรวม'))
                    .sort((a,b)=>Number(b.includes('ปทุมธานี'))-Number(a.includes('ปทุมธานี')) || b.length-a.length)[0] || '';

                const effectiveDate = all('span')
                    .map(textOf)
                    .find(text => text.includes('ประกาศบังคับใช้')) || '';

                const officialIcons = all('img').filter(img => {
                    try {
                        const u = new URL(img.currentSrc || img.src);
                        return u.protocol === 'https:' && u.hostname === 'landuseplan.dpt.go.th' &&
                            u.pathname.startsWith('/files/images/usecode/') && img.complete && img.naturalWidth > 0;
                    } catch { return false; }
                });
                const icon = officialIcons.length === 1 ? officialIcons[0] : null;
                // Original app uses span.head, which may be just "ชุมชน".
                // Prefer the nearest result-card heading over unrelated sidebar text.
                let scope = icon?.parentElement;
                for (let n=0;scope && n<7;n++,scope=scope.parentElement) {
                    if (scope.querySelector('span.head') && scope.querySelector('span.text')) break;
                }
                const ownHead = scope ? Array.from(scope.querySelectorAll('span.head')).filter(el=>el.getClientRects().length).map(textOf).find(Boolean) : '';
                const landuseName = ownHead || all('span.head, div.head, .landuse-name').map(textOf).find(text=>text.includes('ที่ดินประเภท') || text.includes('สี')) || '';
                const iconURL = icon ? icon.currentSrc || icon.src : '';
                let symbolData = '';
                // Read the rendered original asset; do not request a guessed color file.
                // Canvas access is same-origin and will fail closed if the browser forbids it.
                if(icon && icon.naturalWidth<=512 && icon.naturalHeight<=512) {
                    try {
                        const c=document.createElement('canvas');
                        c.width=icon.naturalWidth;c.height=icon.naturalHeight;
                        c.getContext('2d').drawImage(icon,0,0);
                        symbolData=c.toDataURL('image/png');
                    } catch {}
                }

                const areas = all('span.text, div.text, p, span, div')
                    .map(textOf)
                    .filter(text => text.length<90)
                    .map(text=>text.match(/^(?:บริเวณ\s*(?:หมายเลข)?|หมายเลข\s*บริเวณ)\s*[:：]?\s*([๐-๙0-9]{1,3}(?:\s*\.\s*[๐-๙0-9]{1,3})?(?:\s*\/\s*[๐-๙0-9]{1,3})?)\s*$/))
                    .filter(Boolean).map(m=>m[1]);
                const unique = [...new Set(areas.map(a=>a.replace(/\s/g,'')))];
                const areaText = unique.length===1 ? unique[0] : '';

                return {
                    plan_name: planTitle,
                    effective_date: effectiveDate,
                    landuse_name: landuseName,
                    area_text: areaText,
                    color: icon ? clean(icon.getAttribute('alt') || icon.getAttribute('title')) : '',
                    symbol_url: iconURL,
                    symbol_data: symbolData
                };
                """
            ) or {}
        except Exception as exc:
            print("Cannot extract DPT page summary:", str(exc))
            summary = {}

        if (
            summary.get("plan_name")
            and summary.get("landuse_name")
            and summary.get("area_text")
            and (summary.get("symbol_data") or summary.get("color"))
        ):
            break
        time.sleep(0.25)

    url=summary.pop("symbol_url","")
    data=summary.pop("symbol_data","")
    # Keep only official same-result symbol evidence. If canvas was denied,
    # don't bypass it or fetch with borrowed session tokens.
    if summary.get("area_text") and is_dpt_usecode_url(url):
        summary["symbol"]=decode_dpt_symbol(data,url)
    return summary


def run_case_1_dpt(driver, wait, lat, lng, job_id):
    update_job(job_id, 10, "Case 1/3: กำลังเปิดเว็บ DPT...")
    # Detect a rendering failure before trying to click the map's search menu.
    # A successful WebGL test is not evidence of a DPT zoning result.
    driver.get("data:text/html,<title>DPT WebGL2 check</title>")
    WebDriverWait(driver, 8).until(lambda current: current.title == "DPT WebGL2 check")
    if not driver.execute_script('return Boolean(document.createElement("canvas").getContext("webgl2"))'):
        raise DptRenderingUnavailable("WebGL2 unavailable")
    driver.get(DPT_URL)
    update_job(job_id, 20, "Case 1/3: กำลังเปิดเมนูค้นหาใน DPT...")
    click_element(driver, wait, By.XPATH, "//div[contains(@class,'list-box')][.//svg-icon]")
    update_job(job_id, 30, "Case 1/3: กำลังเลือกหัวข้อค่าพิกัด...")
    click_element(driver, wait, By.XPATH, "//span[normalize-space()='ค่าพิกัด']/ancestor::a[@role='tab']")

    update_job(job_id, 40, "Case 1/3: กำลังเลือก Lat, Long และกรอกพิกัด...")
    latlong_radio = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input#latlong")))
    driver.execute_script("arguments[0].click();", latlong_radio)
    latitude_input = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "p-inputnumber#latitude input")))
    longitude_input = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "p-inputnumber#longitude input")))
    set_input_value(driver, latitude_input, lat)
    set_input_value(driver, longitude_input, lng)

    update_job(job_id, 50, "Case 1/3: กำลังกดค้นหาบน DPT...")
    if getattr(driver,"_landuse_cdp_enabled",False):
        get_network_capture(driver).poll()
        driver._landuse_network_capture = BrowserNetworkCapture(driver)
    click_element(driver, wait, By.XPATH, "//button[@type='submit'][.//span[normalize-space()='ค้นหา']]")
    update_job(job_id, 55, "Case 1/3: กำลังตรวจสอบผลลัพธ์จาก DPT...")
    time.sleep(2)

    if is_dpt_bangkok_alert(driver):
        raise BangkokAreaDetected("DPT_BANGKOK_ALERT")
    if is_dpt_no_result(driver):
        raise DptNoResult("DPT_NOT_FOUND")

    update_job(job_id, 60, "กำลังอ่านสีและหมายเลขจากผลค้นหาของ DPT")
    page = extract_dpt_page_summary(driver)
    parsed = {}
    if getattr(driver,"_landuse_cdp_enabled",False):
        try:
            api_data = get_dpt_appdata_from_browser(driver)
            parsed = parse_dpt_appdata(api_data)
        except Exception as api_error:
            print("DPT appdata error:", str(api_error))
    # Firefox reads the same official DPT use-code image/area as the original
    # app. Chrome also observes the corresponding appdata response. Neither
    # browser replays a denied API or substitutes a historical color.
    update_job(job_id, 70, "กำลังตรวจสอบความสอดคล้องของสีและหมายเลขบริเวณ")
    identity = merge_identity(parsed, page, allow_legend_candidate=False)
    found = complete(identity)
    message = ("พบสีและหมายเลขบริเวณ" if found else
               "DPT พบหมายเลข แต่ยังยืนยันสีไม่ได้ โปรดตรวจชื่อผังและสีใน DPT" if identity["zone_code"] else
               "DPT ยังไม่ส่งหมายเลขบริเวณและสีที่ใช้ได้")
    if identity["routing"].get("legend_conflict"):
        message = "ข้อมูลผังจาก API และผลหน้าจอไม่สอดคล้องกัน ต้องตรวจสอบอีกครั้ง"
    update_job(job_id, 75, message)
    return {
        "success": True, "found": found, "provider": "dpt",
        "source": "DPT", "case": "CASE_1_DPT",
        "message": message,
        "dpt": identity
    }


def latlng_to_web_mercator(lat, lng):
    lat = float(lat)
    lng = float(lng)
    x = lng * 20037508.34 / 180
    y = math.log(math.tan((90 + lat) * math.pi / 360)) / (math.pi / 180)
    y = y * 20037508.34 / 180
    return x, y


def get_bma_landuse_api(lat, lng):
    x, y = latlng_to_web_mercator(lat, lng)
    extent_buffer = 5000
    url = "https://cityplangis.bangkok.go.th/arcgis/rest/services/bma/ComprehensivePlan/MapServer/identify"
    params = {
        "f": "json",
        "tolerance": 0,
        "returnGeometry": "true",
        "returnFieldName": "true",
        "returnUnformattedValues": "false",
        "imageDisplay": "1920,383,96",
        "geometry": f'{{"x":{x},"y":{y}}}',
        "geometryType": "esriGeometryPoint",
        "sr": "102100",
        "mapExtent": f"{x - extent_buffer},{y - extent_buffer},{x + extent_buffer},{y + extent_buffer}",
        "layers": "all"
    }
    headers = {
        "Accept": "application/json, text/plain, */*",
        "User-Agent": "Mozilla/5.0",
        "Referer": BMA_URL,
    }
    response = requests.get(url, params=params, headers=headers, timeout=45)
    response.raise_for_status()
    data = response.json()
    if isinstance(data, dict) and data.get("error"):
        return [], None, {
            "success": False,
            "message": "BMA ArcGIS identify API returned an error",
            "status_code": response.status_code,
            "url": response.url,
            "raw": data,
        }
    results = data.get("results", [])
    target = None
    for item in results:
        layer_name = item.get("layerName", "")
        if layer_name == "ผังการใช้ประโยชน์ที่ดิน (Landuse Plan)":
            target = item
            break
    if not target:
        return [], None, {
            "success": False,
            "message": "ไม่พบ layer ผังการใช้ประโยชน์ที่ดิน (Landuse Plan)",
            "url": response.url,
            "raw": data
        }

    attributes = target.get("attributes", {})
    landuse = []
    zone = None

    hidden_lup_keys = {
        "LUP_SUBZONE",
        "LUP_SUBZONE_AREA",
        "LUP_SUBZONE_AREA_ADJ"
    }

    for key, value in attributes.items():
        if not key.startswith("LUP_"):
            continue
        if key in hidden_lup_keys:
            continue
        if is_empty_value(value):
            continue

        display_key = key.replace("LUP_", "")
        value_text = str(value).strip()
        landuse.append({"name": display_key, "value": value_text})

        if key == "LUP_ZONE":
            zone = value_text

    return landuse, zone, {
        "success": True,
        "url": response.url,
        "zone": zone,
        "raw": data,
        "landuse_count": len(landuse)
    }

def get_cpudd_api_from_network_response(driver, api_keyword="getCommandMent", wait_seconds=15):
    api_data, debug = wait_for_json_response(
        driver,
        api_keyword,
        wait_seconds=wait_seconds,
        validator=lambda data: data is not None,
    )
    if api_data is not None:
        return api_data, debug
    return None, {
        "success": False,
        "message": f"ไม่พบ response ของ API {api_keyword} จาก Browser Network",
        "source": "browser_network",
        "request_count": debug.get("request_count", 0),
        "body_error_count": debug.get("body_error_count", 0),
    }


def get_bma_commandment_api(driver, zone):
    if not zone:
        return [], {"success": False, "message": "ไม่พบค่า zone สำหรับเรียก CPUDD API"}

    capture = get_network_capture(driver)
    capture.poll()
    request_info = capture.latest_request("getCommandMent")

    if request_info:
        try:
            data, replay_debug = replay_captured_json_request(
                driver,
                request_info,
                default_origin="https://cityplangis.bangkok.go.th",
                default_referer=BMA_URL,
            )
            if isinstance(data, dict):
                message = str(data.get("Message") or data.get("message") or "")
                if "Authorization has been denied" in message:
                    return [], {
                        "success": False,
                        "message": "Authorization has been denied for CPUDD getCommandMent",
                        "status_code": replay_debug.get("status_code"),
                        "url": replay_debug.get("url"),
                        "zone": zone,
                        "source": replay_debug.get("source"),
                    }
            commands, rows = parse_commandment_rows(data)
            return commands, {
                "success": True,
                "url": replay_debug.get("url"),
                "zone": zone,
                "status_code": replay_debug.get("status_code"),
                "row_count": len(rows),
                "parsed_count": len(commands),
                "source": replay_debug.get("source"),
            }
        except Exception as exc:
            captured_replay_error = str(exc)
            print("Cannot replay captured CPUDD request:", captured_replay_error)
    else:
        captured_replay_error = "CAPTURED_CPUDD_REQUEST_NOT_FOUND"

    # Last-resort direct call. It may fail if CPUDD requires an application token,
    # but cookies and browser UA are still forwarded rather than sending a fake UA only.
    url = "https://cityplangisapi.bangkok.go.th/CPUDD_API/querycmpplan/getCommandMent"
    session = requests.Session()
    for cookie in driver.get_cookies():
        name = cookie.get("name")
        value = cookie.get("value")
        if not name:
            continue
        try:
            session.cookies.set(name, value, domain=cookie.get("domain"), path=cookie.get("path", "/"))
        except Exception:
            session.cookies.set(name, value)

    headers = {
        "Accept": "application/json, text/plain, */*",
        "User-Agent": driver.execute_script("return navigator.userAgent;"),
        "Referer": BMA_URL,
        "Origin": "https://cityplangis.bangkok.go.th",
    }
    try:
        response = session.get(url, params={"zone": zone}, headers=headers, timeout=45)
        data = safe_json_loads(response.text)
        if data is None:
            return [], {
                "success": False,
                "message": "CPUDD API ไม่ได้ส่ง JSON กลับมา",
                "status_code": response.status_code,
                "text_preview": response.text[:1000],
                "url": response.url,
                "zone": zone,
                "captured_replay_error": captured_replay_error,
            }
        if isinstance(data, dict):
            message = str(data.get("Message") or data.get("message") or "")
            if "Authorization has been denied" in message:
                return [], {
                    "success": False,
                    "message": "Authorization has been denied for CPUDD getCommandMent",
                    "status_code": response.status_code,
                    "url": response.url,
                    "zone": zone,
                    "source": "requests_direct_fallback",
                    "captured_replay_error": captured_replay_error,
                }
        commands, rows = parse_commandment_rows(data)
        return commands, {
            "success": True,
            "url": response.url,
            "zone": zone,
            "status_code": response.status_code,
            "row_count": len(rows),
            "parsed_count": len(commands),
            "source": "requests_direct_fallback",
            "captured_replay_error": captured_replay_error,
        }
    except Exception as exc:
        return [], {
            "success": False,
            "message": str(exc),
            "zone": zone,
            "url": url,
            "source": "requests_direct_fallback",
            "captured_replay_error": captured_replay_error,
        }


def extract_bma_railway_proximity(driver):
    """
    อ่านข้อมูลรถไฟฟ้าจากกล่อง "การใช้ประโยชน์ผังที่ดิน" ในเว็บ CPUDD
    แล้วคืนค่าให้แสดงในตารางเป็น 2 แถวเท่านั้น:
    - สถานีใกล้เคียง: BTS สถานีชิดลม
    - อยู่ในระยะ: 500 เมตร

    ถ้าไม่พบข้อมูล ให้คืนค่า '-' ตาม requirement
    """
    station_value = ""
    distance_value = ""

    def clean_text(value):
        return " ".join(str(value or "").replace("\xa0", " ").split()).strip()

    def set_distance(value):
        nonlocal distance_value
        value = clean_text(value)
        if value and value != "-" and not distance_value:
            distance_value = value

    def set_station(transit_type="", station_name=""):
        nonlocal station_value
        transit_type = clean_text(transit_type)
        station_name = clean_text(station_name)
        combined = clean_text(f"{transit_type} {station_name}")
        if combined and combined != "-" and not station_value:
            station_value = combined

    try:
        pairs = driver.execute_script(
            r"""
            const results = [];

            function cleanText(el) {
                return (el && el.innerText ? el.innerText : '')
                    .replace(/\s+/g, ' ')
                    .trim();
            }

            const allDivs = Array.from(document.querySelectorAll('div'));

            for (const row of allDivs) {
                const children = Array.from(row.children || []);
                if (children.length < 2) continue;

                const label = cleanText(children[0]);
                const value = cleanText(children[1]);
                if (!label || !value) continue;

                if (
                    label === 'อยู่ในระยะ' ||
                    label === 'BTS' ||
                    label === 'MRT' ||
                    label === 'ARL' ||
                    label.includes('รถไฟฟ้า')
                ) {
                    results.push({ label, value });
                }
            }

            for (const div of allDivs) {
                const label = cleanText(div);
                if (!(label === 'อยู่ในระยะ' || label === 'BTS' || label === 'MRT' || label === 'ARL')) continue;

                const parent = div.parentElement;
                if (!parent) continue;

                const siblings = Array.from(parent.children || []).map(cleanText).filter(Boolean);
                const idx = siblings.indexOf(label);
                if (idx >= 0 && siblings[idx + 1]) {
                    results.push({ label, value: siblings[idx + 1] });
                }
            }

            return results;
            """
        )

        for pair in pairs or []:
            label = clean_text(pair.get("label"))
            value = clean_text(pair.get("value"))

            if label == "อยู่ในระยะ":
                set_distance(value)
            elif label in ["BTS", "MRT", "ARL"]:
                set_station(label, value)
            elif "รถไฟฟ้า" in label and value:
                set_station("", value)

        if not distance_value or not station_value:
            body_text = driver.find_element(By.TAG_NAME, "body").text or ""
            lines = [clean_text(line) for line in body_text.splitlines() if clean_text(line)]

            for i, line in enumerate(lines):
                if line == "อยู่ในระยะ" and i + 1 < len(lines):
                    set_distance(lines[i + 1])

                    for j in range(i + 2, min(i + 10, len(lines))):
                        current = lines[j]
                        if current in ["BTS", "MRT", "ARL"]:
                            next_line = lines[j + 1] if j + 1 < len(lines) else ""
                            set_station(current, next_line)
                            break
                        if "สถานี" in current and not station_value:
                            set_station("", current)
                            break
                    break

    except Exception as e:
        print("Cannot extract BMA railway proximity:", str(e))

    return [
        {"name": "สถานีใกล้เคียง", "value": station_value or "-"},
        {"name": "อยู่ในระยะ", "value": distance_value or "-"},
    ]

def click_bma_short_requirement(driver, wait, job_id):
    update_job(job_id, 86, "Case 3/3: กำลังเปิดผังการใช้ประโยชน์ที่ดินและผังคมนาคมขนส่ง...")
    click_element(
        driver,
        wait,
        By.XPATH,
        "//div[@role='button' and contains(normalize-space(.),'ผังการใช้ประโยชน์ที่ดินและผังคมนาคม')]"
    )
    time.sleep(2)
    update_job(job_id, 88, "Case 3/3: กำลังกดข้อกำหนดฉบับย่อ...")
    click_element(driver, wait, By.XPATH, "//button[.//span[normalize-space()='ข้อกำหนดฉบับย่อ']]")
    time.sleep(4)


def run_case_3_bma(driver, wait, lat, lng, job_id):
    update_job(job_id, 70, "Case 3/3: DPT แจ้งว่าเป็นพื้นที่กรุงเทพมหานคร กำลังดึงข้อมูลผังสี...")
    landuse, zone, landuse_debug = get_bma_landuse_api(lat, lng)

    # สำหรับกรุงเทพฯ ต้องการเฉพาะข้อมูลที่อธิบายผังสี ไม่ต้องเปิดหน้า
    # ข้อกำหนดฉบับย่อหรือเรียก CPUDD TYPE1-TYPE73 อีกต่อไป
    bangkok_color_fields = {"USE", "ZONE", "COLOR"}
    landuse = [
        row for row in landuse
        if isinstance(row, dict)
        and str(row.get("name", "")).strip().upper() in bangkok_color_fields
    ]

    update_job(job_id, 90, f"Case 3/3: พบผังสี Zone {zone or '-'} กำลังจัดรูปแบบผลลัพธ์...")
    landuse_object = {}
    for item in landuse:
        if isinstance(item, dict):
            name = item.get("name")
            value = item.get("value")
            if name and not is_empty_value(value):
                landuse_object[name] = value

    return {
        "success": True,
        "provider": "bma",
        "source": "BMA",
        "case": "CASE_3_BANGKOK",
        "message": "ดึงข้อมูลผังสีจากระบบผังเมือง กทม. สำเร็จ",
        "zone": zone,
        "landuse": landuse,
        "landuse_object": landuse_object,
        "commands": [],
        "commandments": [],
        "api_details": {
            "landuse_count": len(landuse),
            "commandment_count": 0,
            "landuse_api": landuse_debug,
            "mode": "bangkok_color_only"
        }
    }

def is_probably_bangkok_coordinate(lat, lng):
    """Conservative Bangkok bounding box used only for fallback routing."""
    try:
        lat = float(lat)
        lng = float(lng)
    except (TypeError, ValueError):
        return False
    return 13.40 <= lat <= 14.10 and 100.25 <= lng <= 101.05


def empty_dpt_result(case_name, message):
    return {
        "success": True,
        "found": False,
        "provider": "dpt",
        "source": "DPT",
        "case": case_name,
        "message": message,
        "dpt": {"zone_color": None, "zone_code": None, "routing": {}}

    }


def run_case_2_fallback(driver, wait, lat, lng, job_id):
    # A bounding box is not administrative-boundary evidence. For example,
    # Rangsit in Pathum Thani also lies inside the old Bangkok bounding box.
    return empty_dpt_result(
        "CASE_2_DPT_NO_RESULT",
        "DPT ไม่พบข้อมูลสีและหมายเลขบริเวณสำหรับพิกัดนี้",
    )


def create_dpt_browser():
    """In Codespaces use Firefox (Chromium namespace sandbox cannot initialise).
    Never turn off sandboxing or TLS verification. Preserve Chrome on desktops.
    """
    configured=os.environ.get("DPT_BROWSER","auto").lower()
    if configured not in ("auto","firefox","chrome"):
        raise ValueError("DPT_BROWSER must be auto, firefox, or chrome")
    firefox_binary=os.environ.get("DPT_FIREFOX_BINARY") or shutil.which("firefox-esr") or shutil.which("firefox")
    prefer_firefox=configured=="firefox" or (configured=="auto" and os.environ.get("CODESPACES","").lower()=="true" and firefox_binary)
    def firefox():
        options=FirefoxOptions()
        options.accept_insecure_certs=False
        if os.environ.get("DPT_HEADLESS")=="1":options.add_argument("-headless")
        if firefox_binary:options.binary_location=firefox_binary
        options.page_load_strategy="none"
        driver_path=os.environ.get("DPT_GECKODRIVER")
        driver=webdriver.Firefox(service=FirefoxService(driver_path),options=options) if driver_path else webdriver.Firefox(options=options)
        driver._landuse_cdp_enabled=False
        return driver
    def chrome():
        options=Options()
        options.set_capability("goog:loggingPrefs", {"performance":"ALL"})
        options.page_load_strategy="none"
        if os.environ.get("DPT_HEADLESS")=="1":
            options.add_argument("--headless=new")
            options.add_argument("--window-size=1440,1000")
            options.add_argument("--disable-dev-shm-usage")
        else:options.add_argument("--start-maximized")
        chrome_binary=os.environ.get("DPT_CHROME_BINARY")
        if chrome_binary:options.binary_location=chrome_binary
        driver_path=os.environ.get("DPT_CHROMEDRIVER") or ChromeDriverManager().install()
        driver=webdriver.Chrome(service=Service(driver_path),options=options)
        try:
            driver.execute_cdp_cmd("Network.enable", {})
            driver._landuse_network_capture=BrowserNetworkCapture(driver)
            driver._landuse_cdp_enabled=True
        except Exception:
            driver.quit()
            raise
        return driver
    if prefer_firefox:driver=firefox()
    else:
        try:driver=chrome()
        except Exception:
            if configured!="auto" or not firefox_binary:raise
            driver=firefox()
    try:
        driver.set_page_load_timeout(18)
        driver.set_window_size(1440,1000)
    except Exception:
        driver.quit()
        raise
    return driver


def process_landuse_check(job_id, lat, lng):
    driver = None
    try:
        update_job(job_id, 5, "กำลังเริ่มต้นเบราว์เซอร์สำหรับตรวจสอบข้อมูล...")
        driver = create_dpt_browser()
        wait = WebDriverWait(driver, 19)

        try:
            result = run_case_1_dpt(driver, wait, lat, lng, job_id)
            update_job(job_id, 100, result["message"], result=result)

        except BangkokAreaDetected as bangkok_error:
            print("Case 3 Bangkok detected:", str(bangkok_error))
            result = run_case_3_bma(driver, wait, lat, lng, job_id)
            update_job(job_id, 100, "ตรวจสอบสำเร็จ: ใช้ Case 3 เว็บผังเมือง กทม.", result=result)

        except DptRenderingUnavailable:
            result = empty_dpt_result("CASE_1_DPT_WEBGL2_UNAVAILABLE", "เบราว์เซอร์ยังไม่รองรับ WebGL2 ที่แผนที่ DPT ต้องใช้ กรุณาตรวจการตั้งค่าเบราว์เซอร์ของระบบ")
            update_job(job_id, 100, result["message"], result=result)

        except DptNoResult as no_result_error:
            print("Case 2 DPT no result:", str(no_result_error))
            result = run_case_2_fallback(driver, wait, lat, lng, job_id)
            update_job(job_id, 100, result.get("message", "ตรวจสอบเสร็จสิ้น"), result=result)

        except Exception as dpt_error:
            print("DPT unexpected error:", repr(dpt_error))
            traceback.print_exc()

            # A timeout/driver error does not establish Bangkok jurisdiction.
            # Do not query BMA unless DPT produced an explicit visible alert.
            if isinstance(dpt_error, TimeoutException):
                result = empty_dpt_result(
                    "CASE_1_DPT_TIMEOUT",
                    "DPT ไม่ตอบกลับหรือเมนูค้นหาไม่พร้อมใช้งานภายในเวลาที่กำหนด กรุณาตรวจจากแหล่งข้อมูลผังเมืองที่ยืนยันได้",
                )
                update_job(job_id, 100, result["message"], result=result)
                return
            raise RuntimeError(f"DPT_FAILED: {dpt_error}") from dpt_error

    except Exception as exc:
        traceback.print_exc()
        update_job(
            job_id,
            100,
            "ตรวจสอบไม่สำเร็จ",
            error=f"{type(exc).__name__}: {exc}",
        )
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "success": True,
        "message": "Selenium DPT/BMA server is running",
        "endpoints": {"start": "POST /open-dpt", "status": "GET /job-status/<job_id>", "legal": "POST /api/v1/legal/assess"}
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"success": True, "status": "server_running", "dpt_health": "not_checked"})


@app.route("/open-dpt", methods=["POST"])
def open_dpt():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "JSON object required"}), 400
    transport = data.get("transport", "server")
    if transport not in ("server", "client_browser"):
        return jsonify({"success": False, "message": "Invalid DPT transport"}), 400
    lat = data.get("lat")
    lng = data.get("lng")
    if lat is None or lng is None:
        return jsonify({"success": False, "message": "Missing lat or lng"}), 400
    try:
        lat = float(lat)
        lng = float(lng)
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "lat and lng must be numbers"}), 400
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return jsonify({"success": False, "message": "lat or lng is out of range"}), 400

    # Optional whole-polygon context for the new Legal RAG panel. The existing
    # point-based DPT lookup still uses lat/lng and is not a full overlay.
    geometry_hash = None
    if data.get("geometry") is not None:
        try:
            geo, geometry_hash, _ = validate_polygon(data["geometry"])
            if not point_in_polygon({"lat":lat,"lng":lng},geo):
                point=shape(geo).representative_point()
                lat,lng=point.y,point.x
        except (ValueError,TypeError) as exc:
            return jsonify({"success": False, "message": str(exc), "error": "INVALID_GEOMETRY"}), 422
    job_id = str(uuid.uuid4())
    JOB_INPUTS[job_id] = {"geometry_hash": geometry_hash, "point":{"lat":lat,"lng":lng}}
    update_job(job_id, 0, "รับคำขอตรวจสอบการใช้งานแล้ว")
    if transport == "client_browser":
        # Link the connector's browser response to exactly this geometry/point.
        # Nonce is replay protection, NOT an assertion of DPT authenticity.
        with BROWSER_LOCK:
            now=time.monotonic()
            expired=[j for j,(_,deadline) in BROWSER_PENDING.items() if deadline<now]
            for j in expired:
                BROWSER_PENDING.pop(j,None)
                update_job(j,100,"หมดเวลารอผล Chrome ผู้ใช้",error="BROWSER_JOB_EXPIRED")
            if len(BROWSER_PENDING)>=20:
                JOBS.pop(job_id,None); JOB_INPUTS.pop(job_id,None)
                return jsonify({"success":False,"message":"Too many pending browser lookups"}),429
            token=secrets.token_urlsafe(32)
            BROWSER_PENDING[job_id]=(token,now+BROWSER_JOB_TTL)
        JOB_INPUTS[job_id]["transport"]="client_browser"
        return jsonify({"success":True,"job_id":job_id,"client_token":token,"lookup_point":{"lat":lat,"lng":lng}})
    thread = threading.Thread(target=process_landuse_check, args=(job_id, lat, lng))
    thread.daemon = True
    thread.start()
    return jsonify({"success": True, "job_id": job_id, "lookup_point":{"lat":lat,"lng":lng}})


@app.route("/api/v1/dpt-browser/complete/<job_id>", methods=["POST"])
def complete_dpt_browser(job_id):
    if request.content_length and request.content_length>600*1024:
        return jsonify({"success":False,"message":"Browser result too large"}),413
    body=request.get_json(silent=True)
    if not isinstance(body,dict) or set(body)!={"token","result"} or not isinstance(body["token"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",body["token"]):
        return jsonify({"success":False,"message":"Invalid browser result submission"}),400
    with BROWSER_LOCK:
        pending=BROWSER_PENDING.get(job_id)
        if not pending or pending[1]<time.monotonic() or not hmac.compare_digest(body["token"],pending[0]):
            return jsonify({"success":False,"message":"Invalid or expired browser job"}),403
        # Consume valid token even if the result is malformed.
        BROWSER_PENDING.pop(job_id,None)
    try:result=browser_result(body["result"])
    except ValueError:
        update_job(job_id,100,"ข้อมูล Browser Connector ไม่ผ่านการตรวจรูปแบบ",error="INVALID_BROWSER_RESULT")
        return jsonify({"success":False,"message":"Invalid DPT browser result"}),422
    update_job(job_id,100,result["message"],result=result)
    return jsonify(result)


@app.route("/job-status/<job_id>", methods=["GET"])
def job_status(job_id):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"success": False, "message": "Job not found"}), 404
    return jsonify(job)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True, use_reloader=False)


