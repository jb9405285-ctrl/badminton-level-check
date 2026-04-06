import json
import os
import posixpath
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BADMINTON_ITEM_CODE = "36.1"
UPSTREAM_SEARCH_URL = "https://www.univsport.com/index.php?m=api&c=rank&a=search"
UPSTREAM_DETAIL_URL = "https://www.univsport.com/index.php?m=api&c=rank&a=rank_detail"
UPSTREAM_REFERER = "https://www.univsport.com/html/ydy_search.html?show_tb=Y"


class QueryHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=PROJECT_ROOT, **kwargs)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/":
            self.send_response(302)
            self.send_header("Location", "/01-%E5%8E%9F%E5%9E%8B%E9%A1%B5%E9%9D%A2/")
            self.end_headers()
            return

        if parsed.path == "/healthz":
            self.send_json({"ok": True, "message": "service is healthy"})
            return

        if parsed.path == "/api/search":
            self.handle_search(parsed)
            return

        self.path = parsed.path
        super().do_GET()

    def translate_path(self, path):
        parsed = urllib.parse.urlparse(path)
        clean_path = posixpath.normpath(urllib.parse.unquote(parsed.path))
        words = [word for word in clean_path.split("/") if word]
        translated = PROJECT_ROOT

        for word in words:
            if word in (os.curdir, os.pardir):
                continue
            translated = os.path.join(translated, word)

        return translated

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def fetch_upstream(self, search_params):
        query_string = urllib.parse.urlencode(search_params)
        request = urllib.request.Request(
            f"{UPSTREAM_SEARCH_URL}&{query_string}",
            headers={
                "User-Agent": "Mozilla/5.0",
                "Accept": "application/json,text/plain,*/*",
                "Referer": UPSTREAM_REFERER,
            },
        )

        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))

    def fetch_detail(self, detail_id):
        if not detail_id:
            return {}

        query_string = urllib.parse.urlencode({"athletes_info_id": detail_id})
        request = urllib.request.Request(
            f"{UPSTREAM_DETAIL_URL}&{query_string}",
            headers={
                "User-Agent": "Mozilla/5.0",
                "Accept": "application/json,text/plain,*/*",
                "Referer": UPSTREAM_REFERER,
            },
        )

        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
            return (payload.get("data") or {}).get("data") or {}

    def handle_search(self, parsed):
        params = urllib.parse.parse_qs(parsed.query)
        raw_name = params.get("name", [""])[0].strip()

        if not raw_name:
            self.send_json({"ok": False, "message": "请输入运动员姓名。"}, status=400)
            return

        upstream_params = {
            "page": "1",
            "page_size": "20",
            "number": "",
            "name": raw_name,
            "rank": "",
            "dict_value": "",
            "danwei": "",
            "nation_danwei": "",
            "item": BADMINTON_ITEM_CODE,
            "starttime": "",
            "endtime": "",
            "type": "",
        }
        try:
            upstream_data = self.fetch_upstream(upstream_params)
        except urllib.error.URLError as error:
            self.send_json(
                {
                    "ok": False,
                    "message": "实时查询失败，当前无法连接到上游查询服务。",
                    "error": str(error.reason),
                },
                status=502,
            )
            return
        except json.JSONDecodeError:
            self.send_json(
                {
                    "ok": False,
                    "message": "实时查询失败，上游返回的数据格式无法解析。",
                },
                status=502,
            )
            return

        if upstream_data.get("error") != 0:
            self.send_json(
                {
                    "ok": False,
                    "message": upstream_data.get("message") or "上游查询服务返回异常。",
                },
                status=502,
            )
            return

        data = upstream_data.get("data") or {}
        list_data = data.get("list_data") or []
        detail_map = {}

        detail_ids = [item.get("athletes_info_id", "") for item in list_data if item.get("athletes_info_id")]

        if detail_ids:
            with ThreadPoolExecutor(max_workers=min(6, len(detail_ids))) as executor:
                future_map = {executor.submit(self.fetch_detail, detail_id): detail_id for detail_id in detail_ids}
                for future, detail_id in future_map.items():
                    try:
                        detail_map[detail_id] = future.result()
                    except (urllib.error.URLError, json.JSONDecodeError):
                        detail_map[detail_id] = {}

        results = []

        for item in list_data:
            detail_id = item.get("athletes_info_id", "")
            detail = detail_map.get(detail_id, {})
            results.append(
                {
                    "name": item.get("athlete_realname", ""),
                    "certificateNo": item.get("athlete_number", ""),
                    "level": item.get("rank", ""),
                    "organization": item.get("audit_danwei", ""),
                    "gender": item.get("sex", ""),
                    "sport": item.get("item", ""),
                    "status": "实时查询",
                    "detailId": detail_id,
                    "awardDate": detail.get("audit_danwei_time", ""),
                    "sourceTitle": "体教联盟运动员技术等级查询",
                    "sourceUrl": UPSTREAM_REFERER,
                }
            )

        results.sort(key=lambda item: (item.get("awardDate") or "", item.get("certificateNo") or ""), reverse=True)

        hint_message = ""

        if not results:
            try:
                fallback_params = dict(upstream_params)
                fallback_params["item"] = ""
                fallback_data = self.fetch_upstream(fallback_params)
                fallback_list = ((fallback_data.get("data") or {}).get("list_data")) or []
            except (urllib.error.URLError, json.JSONDecodeError):
                fallback_list = []

            if fallback_list:
                other_items = sorted({item.get("item", "") for item in fallback_list if item.get("item")})
                item_preview = "、".join(other_items[:3])
                if len(other_items) > 3:
                    item_preview += "等"
                hint_message = (
                    f"公开接口当前没有返回“{raw_name}”的羽毛球记录，但查到了同名其他项目记录。"
                    f"这些记录涉及：{item_preview}。"
                )
            else:
                hint_message = (
                    f"公开接口当前没有返回“{raw_name}”的羽毛球记录。"
                    "这通常意味着上游公开库里暂无该姓名的羽毛球条目，或历史数据并未完整收录。"
                )

        self.send_json(
            {
                "ok": True,
                "query": raw_name,
                "total": data.get("total", "0"),
                "results": results,
                "hintMessage": hint_message,
            }
        )


def main():
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), QueryHandler)
    print(f"Serving project at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
