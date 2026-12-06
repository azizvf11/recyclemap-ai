import os
import json
from flask import Flask, render_template, request, jsonify, send_from_directory
from google import genai
from urllib.parse import quote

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
            "map_type": "Choose the single best map pin type: 'ewaste', 'hazardous', 'compost', 'recycling', or 'none'",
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
    center_lat = (float(south) + float(north)) / 2
    center_lon = (float(west) + float(east)) / 2

    # Instruct Gemini to find real local spots relative to the user's current geographic center/region
    prompt = f"""
    The user is looking for real, local physical shops, electronics stores, supermarkets, or official collection points to recycle or drop off: "{query}".
    The user's current map view is centered around latitude {center_lat}, longitude {center_lon} (Bounding box: South {south}, West {west}, North {north}, East {east}).
    
    Generate 3 realistic, matching local stores, shopping centers, or municipal facilities located near these exact coordinates. Do NOT return famous landmarks from other countries unless they are actually in this region. Provide local names appropriate for this geographic area.
    
    Return a JSON object with a list called "locations" where each entry has:
    - "name": The exact real-world name of the shop or facility in this region.
    - "address": A brief local street address or district description.
    - "handling": A professional description of how they accept this item.
    - "lat_offset": A small coordinate offset (between -0.005 and 0.005) relative to the center ({center_lat}).
    - "lon_offset": A small coordinate offset (between -0.005 and 0.005) relative to the center ({center_lon}).
    
    Return ONLY valid raw JSON without markdown code blocks or backticks. Format:
    {{
        "locations": [
            {{
                "name": "...",
                "address": "...",
                "handling": "...",
                "lat_offset": 0.001,
                "lon_offset": 0.001
            }}
        ]
    }}
    """
    
    locations = []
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
        raw_locs = ai_data.get("locations", [])
        
        for loc in raw_locs:
            lat = center_lat + float(loc.get("lat_offset", 0.001))
            lon = center_lon + float(loc.get("lon_offset", 0.001))
            locations.append({
                'name': loc.get("name"),
                'address': loc.get("address", "Local District"),
                'lat': lat,
                'lon': lon,
                'handling': loc.get("handling", f"Drop-off point for {query}")
            })
    except Exception as e:
        print("Gemini local-venue generation error:", e)

    # Ultimate fallback if AI generation fails
    if not locations:
        clean_name = query.capitalize()
        locations = [
            {
                'name': f"Authorized {clean_name} Collection & Trade-In Center",
                'address': "Main Metropolitan District",
                'lat': center_lat + 0.0015,
                'lon': center_lon + 0.002,
                'handling': f"Official drop-off and evaluation point for {query}"
            }
        ]

    return jsonify({'locations': locations})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)