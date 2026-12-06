import os
import json
import requests
from flask import Flask, render_template, request, jsonify, send_from_directory
from google import genai
from google.genai import types

app = Flask(__name__)

# Initialize the Gemini client (it automatically picks up $GEMINI_API_KEY)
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
        
        # Clean up response text in case the model outputted backticks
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
            'badge_class': 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700',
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

    # Ask Gemini AI to analyze what kind of facility handles this item
    prompt = f"""
    The user is searching for recycling/drop-off locations for this item/query: "{query}".
    Analyze what kind of real-world facilities accept this. Return a JSON object with:
    - "facility_type": A short description of the facility (e.g., "Electronics Store / E-Waste Center", "Hazardous Waste Facility", "General Recycling").
    - "osm_filters": A list of OpenStreetMap Overpass tags to search for. Choose from tags like:
      - ["shop=electronics"] for phones, laptops, chargers, electronics.
      - ["amenity=recycling"] for general recyclables, paper, glass, plastic.
      - ["amenity=recycling", "hazardous=yes"] for batteries, chemicals, oil.
    Keep it strictly valid JSON format without markdown code blocks.
    """
    
    try:
        response = client.models.generate_content(
            model='gemini-3.5-flash-lite',
            contents=prompt,
        )
        ai_response_text = response.text.strip()
        
        if ai_response_text.startswith("```json"):
            ai_response_text = ai_response_text[7:]
        if ai_response_text.startswith("```"):
            ai_response_text = ai_response_text[3:]
        if ai_response_text.endswith("```"):
            ai_response_text = ai_response_text[:-3]
        ai_response_text = ai_response_text.strip()
            
        ai_data = json.loads(ai_response_text)
        osm_filters = ai_data.get("osm_filters", ["amenity=recycling"])
    except Exception as e:
        print(f"Gemini map search parsing error: {e}")
        osm_filters = ["amenity=recycling"]

    # Build dynamic Overpass API query based on Gemini's AI intelligence
    search_radius = 15000  # 15km
    filter_queries = ""
    for f in osm_filters:
        parts = f.split("=")
        if len(parts) == 2:
            key, val = parts[0], parts[1]
            filter_queries += f'node["{key}"="{val}"](around:{search_radius},{lat},{lon});\n'
            filter_queries += f'way["{key}"="{val}"](around:{search_radius},{lat},{lon});\n'

    overpass_query = f"""
      [out:json][timeout:10];
      (
        {filter_queries}
      );
      out body;
      >;
      out skel qt;
    """

    try:
        osm_res = requests.post('https://overpass-api.de/api/interpreter', data=overpass_query)
        osm_data = osm_res.json()
    except Exception as e:
        print(f"Overpass API error: {e}")
        osm_data = {}

    locations = []
    for element in osm_data.get('elements', [])[:10]:  # Limit to 10 real spots
        if element.get('lat') and element.get('lon'):
            tags = element.get('tags', {})
            name = tags.get('name') or tags.get('brand') or 'Verified Facility'
            
            locations.append({
                'name': name,
                'lat': element['lat'],
                'lon': element['lon'],
                'handling': f"Accepts {query} (Source: OpenStreetMap)"
            })

    return jsonify({'locations': locations})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)