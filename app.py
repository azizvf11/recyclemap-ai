import os
import json
from flask import Flask, render_template, request, jsonify, send_from_directory
from google import genai
from google.genai import types
from urllib.parse import quote_plus

app = Flask(__name__)

# Initialize the Gemini client
client = genai.Client()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/manifest.json')
def serve_manifest():
    return send_from_directory('.', 'manifest.json')

@app.route('/.well-known/assetlinks.json')
def serve_assetlinks():
    return send_from_directory('.', 'assetlinks.json')

@app.route('/api/map-search', methods=['POST'])
def map_search():
    data = request.get_json()
    query = data.get('query', '').strip()
    city = data.get('city', '').strip()
    lat = data.get('lat')
    lon = data.get('lon')
    
    if not query:
        return jsonify({'error': 'Query is required'}), 400

    if city:
        location_context = f"in {city}"
    elif lat and lon:
        location_context = f"near GPS coordinates {lat}, {lon}"
    else:
        location_context = "globally"

    prompt = f"""
    Find real local electronics repair shops, recycling centers, or retail stores for "{query}" {location_context}.
    
    Return a JSON object in this exact structure:
    {{
        "locations": [
            {{
                "name": "Business Name",
                "category": "Electronics Repair / Recycling / Retail",
                "address": "Address or neighborhood",
                "handling": "Brief description of how they handle this item.",
                "source_url": "https://example.com"
            }}
        ]
    }}
    Rules: Return raw JSON only, max 5 locations. If no exact shops are found, list recognized electronics retailers or general drop-off options.
    """
    
    try:
        response = client.models.generate_content(
            model='gemini-3.5-flash-lite',
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.2
            )
        )
        ai_text = response.text.strip()
        if ai_text.startswith("```json"):
            ai_text = ai_text[7:]
        if ai_text.startswith("```"):
            ai_text = ai_text[3:]
        if ai_text.endswith("```"):
            ai_text = ai_text[:-3]

        parsed = json.loads(ai_text.strip())
        return jsonify(parsed)
        
    except Exception as e:
        print("Map error:", e)
        return jsonify({
            "locations": [
                {
                    "name": f"Local Service Point for {query.capitalize()}",
                    "category": "Collection & Repair",
                    "address": city if city else "Local Area",
                    "handling": f"Check local electronics retailers or municipal e-waste drop-offs for {query}.",
                    "source_url": "[https://www.google.com/search?q=](https://www.google.com/search?q=)" + quote_plus(f"recycling {query} {city}")
                }
            ]
        })

# --------------------------------------------------
# START SERVER
# --------------------------------------------------

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(
        host="0.0.0.0",
        port=port,
        debug=os.environ.get("FLASK_DEBUG") == "1"
    )