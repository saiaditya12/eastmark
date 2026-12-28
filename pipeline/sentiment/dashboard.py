"""Render a portable React dashboard from this run alone, without a server."""
from base64 import b64encode
from pathlib import Path
from urllib.parse import urlsplit
import json
import re
from .normalize import dedupe
from .universe import DAY, utc

DIST = Path(__file__).resolve().parents[2]/"website"/"dist"


def safe_link(url):
    try:
        u = urlsplit(url)
        if (u.scheme=="https" and u.hostname and not u.username and not u.password
                and not re.search(r"[\s\\]",url)
                and not re.search(r"(?i)(token|secret|signature|key|auth)=",u.query)):
            return url
    except (TypeError, ValueError, AttributeError):
        pass
    return None


def references(snapshot, clock):
    end = utc(snapshot["asof"])
    result = {}
    for p in dedupe(snapshot["posts"]):
        if not end-10*DAY < utc(p["published"]) <= end:
            continue
        if clock=="seen" and utc(p["seen"])>end:
            continue
        result.setdefault(p["ticker"],[]).append(dict(source=p["source"],
            published=p["published"], score=p["score"], terms=p["terms"][:6],
            url=safe_link(p.get("url")),
            **({"text":p["text"]} if snapshot["mode"]=="demo" else {})))
    return result


def data_uri(path, mime):
    return "data:"+mime+";base64,"+b64encode(path.read_bytes()).decode()


def render_dashboard(folder, report, snapshot):
    data = dict(report, references=references(snapshot,report["clock"]))
    payload = json.dumps(data, ensure_ascii=True,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    css = "\n".join((DIST/name).read_text(encoding="utf8") for name in ("style.css","landing.css","research.css"))
    css = css.replace("url(font.woff2)","url("+data_uri(DIST/"font.woff2","font/woff2")+")")
    js = (DIST/"research.js").read_text(encoding="utf8")
    csv = data_uri(folder/"validation.csv","text/csv")
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="referrer" content="no-referrer"><title>Eastmark | Research report</title>'
            '<style>'+css+'</style></head><body><div id="root"></div>'
            '<script type="application/json" id="snapshot">'+payload+'</script>'
            '<script>window.validationFile="'+csv+'";</script><script>'+js+'</script></body></html>')
    tmp = folder/"dashboard.tmp"
    tmp.write_text(page,encoding="utf8")
    tmp.replace(folder/"dashboard.html")
