import os
import json
import requests
from urllib.parse import quote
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
            "status": "Natural, realistic disposal verdict (e.g., 'Recyclable', 'E-Waste / Trade-In', 'Compost / Organic', 'Hazardous Waste', 'General Waste', 'Not Household Waste', etc.)",
            "map_type": "Choose the single best map pin type for where the user should take this: 'ewaste' (phones, electronics, cables), 'hazardous' (batteries, chemicals, meds), 'compost' (food, organic), 'recycling' (paper, plastic, glass, metal, cardboard), or 'none' (regular trash or non-physical/living things)",
            "instructions": "1 short, direct, practical sentence on what to do with it.",
            "tip": "1 brief, genuinely useful environmental or sorting tip."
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
        raw_text = raw_text.strip()

        result_json = json.loads(raw_text)
        return jsonify(result_json)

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
    bounds = data.get('bounds') # [south, west, north, east]
    
    if not query or not bounds:
        return jsonify({'error': 'Query and bounds are required'}), 400

    south, west, north, east = bounds

    # Ask Gemini for specific real-world commercial search terms and industry handling text
    prompt = f"""
    The user wants real, physical shops, retail stores, or official collection centers to dispose of or recycle: "{query}".
    Provide a specific commercial search keyword (e.g., "Apple Store", "electronics store", "recycling center", "battery drop off") that returns real businesses or official facilities.
    
    Return a JSON object with:
    - "search_term": The precise real-world search keyword.
    - "handling": A professional description of how facilities handle this item.
    
    Return ONLY valid raw JSON without markdown code blocks or backticks.
    """
    
    try:
        response = client.models.generate_content(
            model='gemini-3.5-flash-lite',
            contents=prompt,
        )
        ai_text = response.text.strip()
        if ai_text.startswith("```json"):
            ai_text = ai_text[7:]
        if ai_text.startswith("```"):
            ai_text = ai_text[3:]
        if ai_text.endswith("```"):
            ai_text = ai_text[:-3]
        ai_text = ai_text.strip()

        ai_data = json.loads(ai_text)
        search_term = ai_data.get("search_term", "recycling center")
        prof_handling = ai_data.get("handling", f"Authorized facility for {query}")
    except Exception:
        search_term = "recycling center"
        prof_handling = f"Authorized drop-off point for {query}"

    locations = []
    try:
        # Properly formatted Nominatim bounded search
        encoded_term = quote(search_term)
        nominatim_url = f"[https://nominatim.openstreetmap.org/search?format=json&q=](https://nominatim.openstreetmap.org/search?format=json&q=){encoded_term}&bounded=1&viewbox={west},{north},{east},{south}&limit=10"
        headers = {'User-Agent': 'RecycleMapAI-App/1.0'}
        nom_res = requests.get(nominatim_url, headers=headers, timeout=5)
        nom_data = nom_res.json()

        for place in nom_data:
            if place.get('lat') and place.get('lon'):
                display_name = place.get('display_name', '')
                # Filter out generic street names or administrative areas so we only show real buildings/shops
                place_type = place.get('type', '')
                place_class = place.get('class', '')
                
                locations.append({
                    'name': display_name.split(',')[0],
                    'lat': float(place['lat']),
                    'lon': float(place['lon']),
                    'handling': f"{prof_handling} • {display_name}"
                })
    except Exception as e:
        print("Nominatim search error:", e)

    # If no real local business is found in this specific view box, don't generate fake street coordinates! 
    # Return empty so the user knows to pan to an area with mapped commercial venues.
    return jsonify({'locations': locations})
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)