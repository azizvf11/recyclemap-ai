import os
import json
from flask import Flask, render_template, request, jsonify, send_from_directory
from google import genai
from google.genai import types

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

@app.route('/api/analyze', methods=['POST'])
def analyze():
    data = request.get_json()
    item = data.get('item', '').strip()
    
    if not item:
        return jsonify({'error': 'No item provided'}), 400

    try:
        prompt = f"""
        The user typed: "{item}" into a smart waste & recycling assistant.
        Respond in this exact JSON format:
        {{
            "item": "Clean capitalized name of the item",
            "status": "Disposal verdict (e.g., 'E-Waste / Trade-In', 'Recyclable', 'Compost')",
            "instructions": "1 short practical sentence on what to do.",
            "tip": "1 brief environmental tip."
        }}
        Return ONLY valid raw JSON without markdown code blocks or backticks.
        """

        response = client.models.generate_content(
            model='gemini-3.5-flash-lite',
            contents=prompt,
        )
        
        raw_text = response.text.strip()
        if raw_text.startswith("```json"):
            raw_text = raw_text[7:]
        if raw_text.startswith("```"):
            raw_text = raw_text[3:]
        if raw_text.endswith("```"):
            raw_text = raw_text[:-3]

        return jsonify(json.loads(raw_text.strip()))

    except Exception as e:
        print("Error:", e)
        return jsonify({
            'item': item,
            'status': 'General Waste',
            'instructions': 'Dispose according to local guidelines.',
            'tip': 'Check local sorting rules.'
        }), 200
        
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
        location_context = "in Istanbul, Turkey"

    prompt = f"""
    You are RecycleMap AI's local business and collection point finder.
    
    ITEM: {query}
    LOCATION: {location_context}

    Use Google Search to find real, active retail stores, service centers, electronic repair shops, or municipal/retail recycling collection points for this item in this location.

    Return a JSON object in this exact structure:
    {{
        "locations": [
            {{
                "name": "Name of the store, repair shop, or collection facility",
                "category": "Electronics Repair / Retail Store / Recycling Point",
                "address": "Street address or general neighborhood/district area from search results",
                "handling": "1 sentence describing how they handle or accept this item.",
                "source_url": "URL from Google search results supporting this"
            }}
        ]
    }}

    STRICT RULES:
    - Return raw JSON only, without Markdown formatting, code blocks, or backticks.
    - Max 5 locations.
    - If specific local shops cannot be verified, include legitimate electronics retailers, official brand service providers, or general e-waste drop-off locations found via search. Never fabricate fake addresses.
    """
    
    try:
        response = client.models.generate_content(
            model='gemini-3.5-flash-lite',
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[{"google_search": {}}],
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

        return jsonify(json.loads(ai_text.strip()))
        
    except Exception as e:
        print("Map error:", e)
        return jsonify({"locations": []})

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