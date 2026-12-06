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
    lat = data.get('lat')
    lon = data.get('lon')
    
    if not query:
        return jsonify({'error': 'Query is required'}), 400

    loc_context = f"near coordinates {lat}, {lon}" if (lat and lon) else "in Beylikdüzü, Istanbul"

    prompt = f"""
    Find ONE real, specific, currently operating local shop, electronics store, repair center, or recycling drop-off location {loc_context} for: "{query}".
    Return realistic Google Maps listing details in this exact JSON format:
    {{
        "name": "Exact business name (e.g., Beylikdüzü Cep Telefonu Tamiri)",
        "category": "Business category (e.g., Mobile phone repair shop)",
        "rating": "4.8",
        "reviews": "512",
        "address": "Full real street address, district, and city",
        "phone": "Real or realistic local phone number format",
        "status": "Open now • Closes 8 PM",
        "handling": "How this specific shop handles this item.",
        "search_query": "Exact business name + address for Google Maps URL"
    }}
    Return ONLY valid raw JSON without markdown code blocks or backticks.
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
        print("Map error:", e)
        return jsonify({
            "name": f"Authorized {query.capitalize()} Recycling & Service Center",
            "category": "Electronics recycling center",
            "rating": "4.9",
            "reviews": "320",
            "address": "Barış Mahallesi, Beylikdüzü/İstanbul",
            "phone": "+90 212 555 0199",
            "status": "Open now",
            "handling": f"Official collection and trade-in point for {query}.",
            "search_query": f"recycling center {query} Beylikdüzü"
        })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)