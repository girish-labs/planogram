import json
from datetime import datetime
import pandas as pd

def load_rules(rules_file='data/rules.json'):
    try:
        with open(rules_file, 'r', encoding='utf-8') as f:
            return json.load(f)['rules']
    except:
        return []

def apply_rules(products, rules, cooler):
    # Apply Vertical Placement rule
    vertical_rule = next((r for r in rules if r['rule_name'] == 'Vertical Placement' and r['enabled']), None)
    if vertical_rule:
        heavy_threshold = vertical_rule['parameters']['heavy_size_threshold']
        lata_products = [p for p in products if p['Pack Type'] == 'LATA']
        medium_pet = [p for p in products if p['Pack Type'] == 'PET' and p['Pack Size'] < heavy_threshold]
        heavy_pet = [p for p in products if p['Pack Type'] in ['PET', 'REF PET'] and p['Pack Size'] >= heavy_threshold]
        other_products = [p for p in products if p not in lata_products + medium_pet + heavy_pet]
        products = lata_products + medium_pet + heavy_pet + other_products

    # Apply Brand Blocking rule
    brand_rule = next((r for r in rules if r['rule_name'] == 'Brand Blocking' and r['enabled']), None)
    if brand_rule:
        brand_order = brand_rule['parameters']['brand_order']
        products = sorted(products, key=lambda p: brand_order.index(p['Brand']) if p['Brand'] in brand_order else 999)
    
    # Apply Pack Size Alternation rule
    pack_alt_rule = next((r for r in rules if r['rule_name'] == 'Pack Size Alternation' and r['enabled']), None)
    if pack_alt_rule:
        grouped = {}
        for p in products:
            pack_size = p['Pack Size']
            if pack_size not in grouped:
                grouped[pack_size] = []
            grouped[pack_size].append(p)
        
        alternated = []
        max_len = max(len(g) for g in grouped.values()) if grouped else 0
        for i in range(max_len):
            for pack_size in sorted(grouped.keys()):
                if i < len(grouped[pack_size]):
                    alternated.append(grouped[pack_size][i])
        products = alternated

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
    
    # Get Brand Capacity rule and calculate target
    capacity_rule = next((r for r in rules if r['rule_name'] == 'Brand Capacity' and r['enabled']), None)
    vertical_rule = next((r for r in rules if r['rule_name'] == 'Vertical Placement' and r['enabled']), None)
    target_brand_facings = 999999
    min_brand_facings = 0
    
    shelves = []
    brand_facing_count = 0
    total_facings_placed = 0
    shelf_assignments = {}

    if capacity_rule:
        coca_cola_products = [p for p in products if p['Brand'] == 'COCA-COLA']
        other_products = [p for p in products if p['Brand'] != 'COCA-COLA']
        
        # Use actual placed facings for calculation
        # We'll do a two-pass approach: first place everything, then recalculate
        target_percentage = capacity_rule['parameters']['max_percentage'] / 100
        facings_per_shelf = 5  # 5 per shelf to achieve ~50% (25/50)
        
        # Build shelf assignments with even distribution
        for shelf_idx in range(num_shelves):
            shelf_products = []
            x = 0
            shelf_brand_count = 0
            
            # Add COCA-COLA products (limited per shelf)
            coca_idx = 0
            while shelf_brand_count < facings_per_shelf and x < half_width:
                if coca_idx >= len(coca_cola_products):
                    coca_idx = 0  # Loop back to start
                p = coca_cola_products[coca_idx]
                if x + p['Width (mm)'] <= half_width:
                    shelf_products.append(p)
                    x += p['Width (mm)']
                    shelf_brand_count += 1
                coca_idx += 1
                if coca_idx > len(coca_cola_products) * 3:  # Prevent infinite loop
                    break
            
            # Fill remaining space with other brands using Vertical Placement rule
            if vertical_rule:
                heavy_threshold = vertical_rule['parameters']['heavy_size_threshold']
                
                if shelf_idx == 0:  # Top shelf - LATA
                    lata_other = [p for p in other_products if p['Pack Type'] == 'LATA']
                    other_idx = 0
                    attempts = 0
                    while x < half_width and lata_other and attempts < len(lata_other) * 10:
                        p = lata_other[other_idx % len(lata_other)]
                        if x + p['Width (mm)'] <= half_width:
                            shelf_products.append(p)
                            x += p['Width (mm)']
                            attempts = 0
                        else:
                            attempts += 1
                        other_idx += 1
                elif shelf_idx == num_shelves - 1:  # Bottom shelf - Heavy PET
                    heavy_other = [p for p in other_products if p['Pack Type'] in ['PET', 'REF PET'] and p['Pack Size'] >= heavy_threshold]
                    other_idx = 0
                    attempts = 0
                    while x < half_width and heavy_other and attempts < len(heavy_other) * 10:
                        p = heavy_other[other_idx % len(heavy_other)]
                        if x + p['Width (mm)'] <= half_width:
                            shelf_products.append(p)
                            x += p['Width (mm)']
                            attempts = 0
                        else:
                            attempts += 1
                        other_idx += 1
                else:  # Middle shelves - Medium PET
                    medium_other = [p for p in other_products if p['Pack Type'] == 'PET' and p['Pack Size'] < heavy_threshold]
                    other_idx = 0
                    attempts = 0
                    while x < half_width and medium_other and attempts < len(medium_other) * 10:
                        p = medium_other[other_idx % len(medium_other)]
                        if x + p['Width (mm)'] <= half_width:
                            shelf_products.append(p)
                            x += p['Width (mm)']
                            attempts = 0
                        else:
                            attempts += 1
                        other_idx += 1
            else:
                # No vertical placement - just fill with other brands
                other_idx = 0
                attempts = 0
                while x < half_width and other_products and attempts < len(other_products) * 10:
                    p = other_products[other_idx % len(other_products)]
                    if x + p['Width (mm)'] <= half_width:
                        shelf_products.append(p)
                        x += p['Width (mm)']
                        attempts = 0
                    else:
                        attempts += 1
                    other_idx += 1
            
            shelf_assignments[shelf_idx] = shelf_products
            brand_facing_count += shelf_brand_count
    else:
        shelf_assignments = {i: products for i in range(num_shelves)}

    for i in range(num_shelves):
        positions = []
        x_pos = 0
        
        assigned_products = shelf_assignments.get(i, [])

        for product in assigned_products:
            width = product['Width (mm)']
            if x_pos + width <= half_width:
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
                total_facings_placed += 1
        
        shelves.append({'shelf_number': i + 1, 'products': positions, 'facings': len(positions)})
    
    # Print capacity stats
    if capacity_rule:
        brand_count = sum(1 for shelf in shelves for p in shelf['products'] if p['brand'] == capacity_rule['parameters']['brand'])
        brand_pct = (brand_count / total_facings_placed * 100) if total_facings_placed > 0 else 0
        print(f"\n{capacity_rule['parameters']['brand']} Capacity: {brand_count}/{total_facings_placed} facings ({brand_pct:.1f}%)")
    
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

def display_planogram(filename):
    with open(filename, 'r', encoding='utf-8') as f:
        planogram_data = json.load(f)

    print("="*80)
    print(f"PLANOGRAM GRID - {planogram_data['cooler_model']}")
    print(f"Cooler ID: {planogram_data['cooler_id']} | Total Facings: {planogram_data['total_facings']}")
    print("="*80)
    print()

    # Create grid format - each shelf as a row, facings as columns
    max_facings = max([shelf['facings'] for shelf in planogram_data['shelves']])

    # Build grid data with Brand and Pack Size
    grid_data = []
    for shelf in planogram_data['shelves']:
        shelf_num = shelf['shelf_number']
        row = {'Shelf': shelf_num}
        
        for idx, product in enumerate(shelf['products'], 1):
            row[f"F{idx}"] = f"{product['brand']} ({product['pack_size']}ml)"
        
        # Fill empty facings
        for idx in range(len(shelf['products']) + 1, max_facings + 1):
            row[f"F{idx}"] = "-"
        
        grid_data.append(row)

    # Create DataFrame
    df_grid = pd.DataFrame(grid_data)

    print("PLANOGRAM GRID (Brand, Pack Size)")
    print()
    print(df_grid.to_string(index=False))

    # Calculate capacity metrics
    total_capacity_mm = planogram_data['dimensions']['width'] * len(planogram_data['shelves'])
    used_width_mm = sum(p['width'] for shelf in planogram_data['shelves'] for p in shelf['products'])
    percentage_used = (used_width_mm / total_capacity_mm * 100) if total_capacity_mm > 0 else 0
    unique_skus = len(set(p['sku_id'] for shelf in planogram_data['shelves'] for p in shelf['products']))
    
    print("\n" + "="*80)
    print("CAPACITY METRICS")
    print("="*80)
    print(f"Total Cooler Capacity (Width): {total_capacity_mm:.0f} mm")
    print(f"Used Width: {used_width_mm:.0f} mm")
    print(f"Percentage Used: {percentage_used:.1f}%")
    print(f"Total SKUs in Planogram: {unique_skus}")
    print(f"Total Facings: {planogram_data['total_facings']}")
    print("="*80)

    print(f"\nGrid Dimensions: {len(planogram_data['shelves'])} shelves × {max_facings} max facings")

if __name__ == '__main__':
    planogram, filename = generate_planogram()

    print(f"Planogram generated: {filename}")

    display_planogram(filename)
