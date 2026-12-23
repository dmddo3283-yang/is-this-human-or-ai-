"""입력 길이에 맞춰 Train에서 학습한 SVM으로 숫자열을 분류한다."""

import argparse
import csv
import io
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import pandas as pd

from extract_features import extract
from modeling import ROOT, fit_model, load_features, read_json, score_people, sha256, versions


WEB = ROOT / "web"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
MAX_BODY_BYTES = 8192


class DemoModel:
    def __init__(self, length=30):
        if length not in (30, 100):
            raise ValueError("시연 길이는 30 또는 100이어야 합니다.")
        self.length = length
        self.spec = read_json(ROOT / "results/modeling/frozen_candidate.json")
        validation = read_json(ROOT / "results/modeling/validation.json")
        if self.spec != validation["candidate"] or self.spec["versions"] != versions():
            raise ValueError("저장된 후보 설정과 실험 환경을 확인하세요.")
        train = load_features("train", self.spec["length"])
        if sha256(ROOT / f"data/features/train_L{self.spec['length']}.csv") != self.spec["train_features_sha256"]:
            raise ValueError("후보를 정한 뒤 Train 특징 파일이 바뀌었습니다.")
        if self.length != self.spec["length"]:
            digits = [f"digit_{i:03}" for i in range(1, self.length + 1)]
            train = pd.DataFrame([
                {**extract([int(row[key]) for key in digits]), "label": int(row["label"])}
                for row in self.load_rows("train")
            ])
        self.model = fit_model(self.spec["model"], train, self.spec["features"])
        self.examples = self.load_examples(validation)

    def load_rows(self, split):
        if split not in ("train", "valid"):
            raise ValueError("시연에는 Train과 Valid 자료를 사용합니다.")
        info = read_json(ROOT / "metadata/split_report.json")["splits"][split]
        source = ROOT / info["file"]
        if sha256(source) != info["sha256"]:
            raise ValueError(f"{split} 원자료가 기존 분할과 다릅니다.")
        return list(csv.DictReader(io.StringIO(source.read_text(encoding="utf-8"))))

    def load_examples(self, validation):
        rows = {row["sample_id"]: row for row in self.load_rows("valid")}
        examples = []
        for label, name in ((1, "사람 예시"), (0, "컴퓨터 예시")):
            chosen = next(row for row in validation["predictions"]
                          if row["actual"] == label and row["prediction"] == label)
            original = rows[chosen["sample_id"]]
            digits = [original[f"digit_{i:03}"] for i in range(1, self.length + 1)]
            examples.append({"name": name, "sample_id": original["sample_id"],
                             "sequence": " ".join(digits)})
        return examples

    def predict(self, sequence):
        if not isinstance(sequence, str):
            raise ValueError("숫자열을 문자로 입력하세요.")
        if not re.fullmatch(r"[1-9\s,]+", sequence):
            raise ValueError("1~9 숫자와 공백, 쉼표만 입력할 수 있습니다.")
        digits = [int(char) for char in re.sub(r"[\s,]", "", sequence)]
        if len(digits) != self.length:
            raise ValueError(f"숫자를 정확히 {self.length}개 입력하세요. 현재 {len(digits)}개입니다.")
        features = extract(digits)
        frame = pd.DataFrame([features])
        score = float(score_people(self.model, frame, self.spec["features"])[0])
        human = score >= self.spec["threshold"]
        return {"label": "사람" if human else "컴퓨터", "people_score": score,
                "threshold": self.spec["threshold"], "features": features}


class DemoHandler(BaseHTTPRequestHandler):
    def send_body(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_body(status, body, "application/json; charset=utf-8")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/config":
            demo = self.server.demo
            self.send_json(200, {"model": demo.spec["name"], "length": demo.length,
                                 "threshold": demo.spec["threshold"], "examples": demo.examples})
        elif path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            self.send_body(200, (WEB / filename).read_bytes(), content_type)
        else:
            self.send_json(404, {"error": "페이지를 찾을 수 없습니다."})

    def do_POST(self):
        if urlsplit(self.path).path != "/api/predict":
            self.send_json(404, {"error": "페이지를 찾을 수 없습니다."})
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "JSON 형식으로 요청하세요."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "요청 길이가 올바르지 않습니다."})
            return
        if not 0 < size <= MAX_BODY_BYTES:
            self.close_connection = True
            self.send_json(413, {"error": "입력 길이를 확인하세요."})
            return
        try:
            self.connection.settimeout(10)
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError("숫자열을 입력하세요.")
            result = self.server.demo.predict(payload.get("sequence"))
        except (ValueError, UnicodeError, TimeoutError) as error:
            self.send_json(400, {"error": str(error)})
            return
        self.send_json(200, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--length", type=int, choices=(30, 100), default=30)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("포트는 0~65535 범위여야 합니다.")
    print(f"Train 숫자열 앞 {args.length}자리로 SVM을 학습하는 중입니다.", flush=True)
    demo = DemoModel(args.length)
    with ThreadingHTTPServer(("127.0.0.1", args.port), DemoHandler) as server:
        server.demo = demo
        print(f"시연 화면 http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n서버를 종료합니다.")


if __name__ == "__main__":
    main()
