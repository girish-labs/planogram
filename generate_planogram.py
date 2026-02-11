import json
from datetime import datetime

def load_rules(rules_file='data/rules.json'):
    try:
        with open(rules_file, 'r', encoding='utf-8') as f:
            return json.load(f)['rules']
    except:
        return []

def apply_rules(products, rules, cooler):
    # Apply Vertical Placement rule first
    vertical_rule = next((r for r in rules if r['rule_name'] == 'Vertical Placement' and r['enabled']), None)
    if vertical_rule:
        heavy_threshold = vertical_rule['parameters']['heavy_size_threshold']
        lata_products = [p for p in products if p['Pack Type'] == 'LATA']
        medium_pet = [p for p in products if p['Pack Type'] == 'PET' and p['Pack Size'] < heavy_threshold]
        heavy_pet = [p for p in products if p['Pack Type'] in ['PET', 'REF PET'] and p['Pack Size'] >= heavy_threshold]
        other_products = [p for p in products if p not in lata_products + medium_pet + heavy_pet]
        products = lata_products + medium_pet + heavy_pet + other_products

    # Apply Brand Blocking rule after Vertical Placement
    brand_rule = next((r for r in rules if r['rule_name'] == 'Brand Blocking' and r['enabled']), None)
    if brand_rule:
        brand_order = brand_rule['parameters']['brand_order']
        products = sorted(products, key=lambda p: brand_order.index(p['Brand']) if p['Brand'] in brand_order else 999)

    return products

def generate_planogram(input_file='data/input.json', rules_file='data/rules.json'):
    with open(input_file, 'r', encoding='utf-8') as f:
        input_data = json.load(f)
    
    cooler = input_data['cooler_specifications']
    products = input_data['assortment_data']['skus']
    
    rules = load_rules(rules_file)
    products = apply_rules(products, rules, cooler)
    num_shelves = int(cooler['Number of Shelves'])
    shelf_width = cooler['MaxWidth (mm) (Internal dimension)']
    shelf_height = cooler['MaxHeight (mm) (Internal dimension)'] / num_shelves
    half_width = shelf_width / cooler['Number of Doors']

    # Apply vertical placement rule
    vertical_rule = next((r for r in rules if r['rule_name'] == 'Vertical Placement' and r['enabled']), None)
    
    if vertical_rule:
        heavy_threshold = vertical_rule['parameters']['heavy_size_threshold']
        
        lata_products = [p for p in products if p['Pack Type'] == 'LATA']
        medium_pet = [p for p in products if p['Pack Type'] == 'PET' and p['Pack Size'] < heavy_threshold]
        heavy_pet = [p for p in products if p['Pack Type'] in ['PET', 'REF PET'] and p['Pack Size'] >= heavy_threshold]
        other_products = [p for p in products if p not in lata_products + medium_pet + heavy_pet]
        
        shelf_assignments = {}
        shelf_assignments[0] = lata_products  # Top shelf

        print(f"Top shelf products: {[p['SKU'] for p in lata_products]}")
        for i in range(1, num_shelves - 1):
            shelf_assignments[i] = medium_pet  # Middle shelves
        shelf_assignments[num_shelves - 1] = heavy_pet + other_products  # Bottom shelf
    else:
        coca_cola_products = [p for p in products if p['Brand'] == 'COCA-COLA']
        # # print(f"COCA-COLA products: {[p['SKU'] for p in coca_cola_products]}")
        # print()
        # print(coca_cola_products)
        other_products = [p for p in products if p['Brand'] != 'COCA-COLA']
        shelf_assignments = {i: coca_cola_products + other_products for i in range(num_shelves)}
    
    shelves = []
    
    for i in range(num_shelves):
        positions = []
        x_pos = 0
        
        assigned_products = shelf_assignments.get(i, [])
        # print(f"Shelf {i + 1} assigned products:")
        # for product in assigned_products:
        #     print(f" - {product['SKU']} ({product['Brand']})")

        for product in assigned_products:
            width = product['Width (mm)']
            if x_pos + width <= half_width:## 20 facing of 4 products
                positions.append({
                    'sku_id': product['SKU'],
                    'brand': product['Brand'],
                    'flavour': product['Flavour'],
                    'pack_size': product['Pack Size'],
                    'x_position': x_pos,
                    'y_position': i * shelf_height,
                    'width': width,
                    'height': product['Height (mm)']
                })
                x_pos += width
        
        shelves.append({'shelf_number': i + 1, 'products': positions, 'facings': len(positions)})
    
    planogram = {
        'cooler_id': cooler['Cooler ID'],
        'cooler_model': cooler['Cooler Model Name'],
        'generated_at': datetime.now().isoformat(),
        'dimensions': {
            'width': shelf_width,
            'height': cooler['MaxHeight (mm) (Internal dimension)'],
            'depth': cooler['MaxDepth (mm) (Internal dimension)']
        },
        'shelves': shelves,
        'total_facings': sum(s['facings'] for s in shelves)
    }
    
    filename = f"generated_planogram/planogram_{cooler['Cooler ID']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(planogram, f, indent=2, ensure_ascii=False)
    
    return planogram, filename

if __name__ == '__main__':
    planogram, filename = generate_planogram()
    print(f"Planogram generated: {filename}")
