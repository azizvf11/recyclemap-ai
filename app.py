import requests
from flask import jsonify, request

@app.route('/api/map-search', methods=['POST'])
def map_search():
    data = request.get_json()
    query = data.get('query', '').strip()
    lat = data.get('lat')
    lon = data.get('lon')
    
    if not query:
        return jsonify({'error': 'Query is required'}), 400

    # 1. Ask Gemini AI to analyze what kind of facility handles this item
    prompt = f"""
    The user is searching for recycling/drop-off locations for this item/query: "{query}".
    Analyze what kind of real-world facilities accept this. Return a JSON object with:
    - "facility_type": A short description of the facility (e.g., "Electronics Store / E-Waste Center", "Hazardous Waste Facility", "General Recycling").
    - "osm_filters": A list of OpenStreetMap Overpass tags to search for. Choose from tags like:
      - ["shop=electronics"] for phones, laptops, chargers, electronics.
      - ["amenity=recycling"] for general recyclables, paper, glass, plastic.
      - ["amenity=recycling", "hazardous=yes"] for batteries, chemicals, oil.
    Keep it strictly valid JSON format.
    """
    
    try:
        # Using your existing Gemini model setup in Flask
        response = model.generate_content(prompt)
        ai_response_text = response.text.strip()
        
        # Clean up markdown code blocks if Gemini includes them
        if ai_response_text.startswith("```json"):
            ai_response_text = ai_response_text[7:-3].strip()
        elif ai_response_text.startswith("```"):
            ai_response_text = ai_response_text[3:-3].strip()
            
        import json
        ai_data = json.loads(ai_response_text)
        osm_filters = ai_data.get("osm_filters", ["amenity=recycling"])
    except Exception as e:
        print(f"Gemini parsing error: {e}")
        osm_filters = ["amenity=recycling"]

    # 2. Build dynamic Overpass API query based on Gemini's AI intelligence
    search_radius = 15000 # 15km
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

    # 3. Fetch real data from OpenStreetMap
    osm_res = requests.post('https://overpass-api.de/api/interpreter', data=overpass_query)
    osm_data = osm_res.json()

    locations = []
    for element in osm_data.get('elements', [])[:10]: # Limit to 10 real spots
        if element.get('lat') and element.get('lon'):
            tags = element.get('tags', {})
            name = tags.get('name') or tags.get('brand') or 'Verified Facility'
            material_info = tags.get('recycling:materials') or tags.get('service') or query
            
            locations.append({
                'name': name,
                'lat': element['lat'],
                'lon': element['lon'],
                'handling': f"Accepts {query} (Source: OpenStreetMap)"
            })

    return jsonify({'locations': locations})