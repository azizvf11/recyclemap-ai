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
        Understand their true intent regardless of typos, lowercase, slang, or unusual phrasing.
        Respond naturally, concisely, and helpfully in this exact JSON format:
        {{
            "item": "Clean, properly capitalized name of what the user meant",
            "status": "Natural, realistic disposal verdict (e.g., 'Recyclable', 'E-Waste / Trade-In', 'Compost / Organic', 'Hazardous Waste', 'General Waste')",
            "map_type": "Choose single best category: 'ewaste', 'hazardous', 'compost', 'recycling', or 'none'",
            "instructions": "1 short, direct, practical sentence on what to do with it.",
            "tip": "1 brief, genuinely useful environmental or sorting tip."
        }}
        Return ONLY valid raw JSON without markdown code blocks or backticks.
        """

        response = client.models.generate_content(
            model='gemini-2.5-flash',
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
        print("Error communicating with Gemini:", e)
        return jsonify({
            'item': item,
            'status': 'General Waste / Landfill',
            'map_type': 'recycling',
            'instructions': 'Could not reach AI classification server. Please dispose according to local guidelines.',
            'tip': 'Always check local municipal sorting regulations when in doubt.'
        }), 200

@app.route('/api/map-search', methods=['POST'])
def map_search():
    data = request.get_json()
    query = data.get('query', '').strip()
    lat = data.get('lat')
    lon = data.get('lon')
    
    if not query:
        return jsonify({'error': 'Query is required'}), 400

    loc_context = f"near coordinates {lat}, {lon}" if (lat and lon) else "in Istanbul, Turkey"

    prompt = f"""
    Find 3 real, specific, currently operating local shops, electronics stores, or recycling centers {loc_context} where a person can drop off or recycle: "{query}".
    Use Google Search to verify real local branches with their exact street addresses.
    
    Return a JSON object with a list called "locations" where each entry has:
    - "name": Exact real-world shop name (e.g., "MediaMarkt Marmara Park")
    - "address": Full real local street address and district
    - "handling": 1 concise sentence on how this location handles the item.
    - "search_query": Exact name + address for Google Maps directions
    
    Return ONLY valid raw JSON without markdown code blocks or backticks:
    {{
        "locations": [
            {{
                "name": "...",
                "address": "...",
                "handling": "...",
                "search_query": "..."
            }}
        ]
    }}
    """
    
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[{"google_search": {}}],
                temperature=0.1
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
        print("Location grounding error:", e)
        return jsonify({
            'locations': [
                {
                    "name": f"Authorized {query.capitalize()} Collection Center",
                    "address": "Metropolitan District, Istanbul",
                    "handling": f"Official drop-off and evaluation point for {query}.",
                    "search_query": f"recycling center {query} Istanbul"
                }
            ]
        })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)