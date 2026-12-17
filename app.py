# Backend: Flask API that translates many texts in parallel.
# Run: pip install -r requirements.txt && python app.py
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from deep_translator import GoogleTranslator
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # allow the frontend (opened from a file or another port) to call this API

LANGUAGES = {
    "te": "Telugu",
    "hi": "Hindi",
    "ta": "Tamil",
    "kn": "Kannada",
    "ml": "Malayalam",
    "en": "English",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
    "ja": "Japanese",
}


def translate_one(text, target):
    return GoogleTranslator(source="auto", target=target).translate(text)


def translate_sequential(texts, target):
    start = time.perf_counter()
    out = []
    for t in texts:
        try:
            out.append(translate_one(t, target))
        except Exception as e:
            out.append(f"Error: {e}")
    return out, time.perf_counter() - start


def translate_parallel(texts, target, workers):
    start = time.perf_counter()
    results = [None] * len(texts)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(translate_one, t, target): i for i, t in enumerate(texts)}
        for future in as_completed(futures):
            i = futures[future]
            try:
                results[i] = future.result()
            except Exception as e:
                results[i] = f"Error: {e}"
    return results, time.perf_counter() - start


@app.get("/api/languages")
def languages():
    return jsonify(LANGUAGES)


@app.post("/api/translate")
def translate():
    data = request.get_json(silent=True) or {}
    texts = [t.strip() for t in data.get("texts", []) if isinstance(t, str) and t.strip()]
    target = data.get("target", "te")
    compare = bool(data.get("compare", True))

    if not texts:
        return jsonify({"error": "Send at least one non-empty sentence in 'texts'."}), 400
    if target not in LANGUAGES:
        return jsonify({"error": f"Unsupported target language: {target}"}), 400
    if len(texts) > 50:
        return jsonify({"error": "Maximum 50 sentences per request."}), 400

    workers = min(8, len(texts))
    parallel_results, parallel_time = translate_parallel(texts, target, workers)

    response = {
        "target": target,
        "workers": workers,
        "parallel_time": round(parallel_time, 3),
        "results": [{"original": o, "translated": t} for o, t in zip(texts, parallel_results)],
    }

    if compare:
        _, seq_time = translate_sequential(texts, target)
        response["sequential_time"] = round(seq_time, 3)

    return jsonify(response)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
