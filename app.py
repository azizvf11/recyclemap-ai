from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/analyze', methods=['POST'])
def analyze():
    data = request.get_json()
    item = data.get('item', '').strip().lower()
    
    if not item:
        return jsonify({'error': 'No item provided'}), 400

    # Simulated AI logic or real integration placeholder
    # For a hackathon MVP, we can categorize intelligently or hook up Gemini API
    result = generate_recycling_advice(item)
    
    return jsonify(result)

def generate_recycling_advice(item):
    # Rule-based fallback/smart AI mock that feels authentic for a demo
    item_lower = item.lower()
    
    if 'pizza' in item_lower or 'greasy' in item_lower:
        return {
            'item': item,
            'status': 'Conditional / Mixed',
            'badge_class': 'bg-amber-500/10 text-amber-400 border-amber-500/30',
            'instructions': 'Rip off the clean top half into recycling; compost or trash the greasy bottom half to avoid contaminating other paper pulp.',
            'tip': 'Preventing food oil contamination saves tons of paper stock during municipal recycling processing.'
        }
    elif 'battery' in item_lower or 'lithium' in item_lower or 'phone' in item_lower:
        return {
            'item': item,
            'status': 'Hazardous - Special Drop-off',
            'badge_class': 'bg-rose-500/10 text-rose-400 border-rose-500/30',
            'instructions': 'Do NOT put in standard curbside bins. Take to a designated municipal e-waste collection point or retail recycling box.',
            'tip': 'Lithium-ion batteries cause severe facility fires if crushed in standard sorting trucks.'
        }
    elif 'plastic bottle' in item_lower or 'glass' in item_lower or 'cardboard' in item_lower:
        return {
            'item': item,
            'status': 'Recyclable',
            'badge_class': 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
            'instructions': 'Rinse clean of any liquids or food residue, flatten if cardboard or plastic, and place directly into your blue recycling bin.',
            'tip': 'Clean, dry materials maintain high market value for secondary manufacturing.'
        }
    else:
        return {
            'item': item,
            'status': 'General Waste / Landfill',
            'badge_class': 'bg-slate-500/10 text-slate-400 border-slate-500/30',
            'instructions': f'This item ({item}) is currently non-recyclable through standard municipal streams. Dispose of it in general household waste.',
            'tip': 'Consider re-using or repurposing this item before throwing it away to minimize landfill volume.'
        }

if __name__ == '__main__':
    app.run(debug=True, port=5000)