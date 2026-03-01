from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route("/health")
def health():
    return {"status": "ok"}

@app.route("/enrich", methods=["POST"])
def enrich():
    data = request.json
    
    category = data.get("category", "").lower()
    
    sensitivity_map = {
        "cybersecurity": "high",
        "finance": "high",
        "hr": "medium",
        "general": "low"
    }
    
    enriched = {
        **data,
        "sensitivity": sensitivity_map.get(category, "low"),
        "processed_by": "metadata-api"
    }
    
    return jsonify(enriched)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
