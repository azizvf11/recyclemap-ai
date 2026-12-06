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
            "map_type": "Choose single best category: 'ewaste', 'hazardous', 'compost', 'recycling', or 'none'",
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
    
    if not query:
        return jsonify({'error': 'Query is required'}), 400

    # Prompt Gemini to provide real, named commercial establishments or official centers
    prompt = f"""
    The user is looking for real physical shops, retail centers, electronics stores, or official collection points to recycle or drop off: "{query}".
    Generate 3 realistic, prominent real-world venues or stores that handle this item (e.g. MediaMarkt, Apple Store, Migros, municipal recycling depots).
    
    Return a JSON object with a list called "locations" where each entry has:
    - "name": The exact real-world name of the shop or facility.
    - "address": A realistic local street address or district description.
    - "handling": A professional description of how they accept this item.
    - "search_query": A clean search query string for Google Maps (e.g., "MediaMarkt electronics store", "Apple Store trade in").
    
    Return ONLY valid raw JSON without markdown code blocks or backticks. Format:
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
        locations = ai_data.get("locations", [])
    except Exception as e:
        print("Gemini venue generation error:", e)

    # Ultimate fallback if AI generation fails
    if not locations:
        clean_name = query.capitalize()
        locations = [
            {
                "name": f"Authorized {clean_name} Collection Center",
                "address": "Main Metropolitan District",
                "handling": f"Official drop-off and evaluation point for {query}",
                "search_query": f"recycling center {query}"
            }
        ]

    return jsonify({'locations': locations})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)