import streamlit as st
import json
import os
import pandas as pd

st.set_page_config(layout="wide")
st.title("Planogram Viewer")

planogram_dir = "generated_planogram"
json_files = [f for f in os.listdir(planogram_dir) if f.endswith('.json')]

if not json_files:
    st.warning("No planogram files found")
else:
    selected_file = st.selectbox("Select Planogram", json_files)
    
    if selected_file:
        with open(os.path.join(planogram_dir, selected_file), 'r', encoding='utf-8') as f:
            planogram = json.load(f)
        
        st.subheader(f"Cooler: {planogram['cooler_model']}")
        st.write(f"**Cooler ID:** {planogram['cooler_id']}")
        st.write(f"**Generated:** {planogram['generated_at']}")
        st.write(f"**Dimensions (mm):** W:{planogram['dimensions']['width']} x H:{planogram['dimensions']['height']} x D:{planogram['dimensions']['depth']}")
        
        max_facings = max(len(shelf['products']) for shelf in planogram['shelves'])
        
        data = {}
        for i in range(max_facings):
            data[f"Facing {i+1}"] = []
        
        for shelf in planogram['shelves']:
            for i in range(max_facings):
                if i < len(shelf['products']):
                    p = shelf['products'][i]
                    data[f"Facing {i+1}"].append(f"{p['brand']} {p['flavour']} {p['pack_size']}ml")
                else:
                    data[f"Facing {i+1}"].append("")
        
        df = pd.DataFrame(data, index=[f"Shelf {s['shelf_number']}" for s in planogram['shelves']])
        st.dataframe(df, use_container_width=True)
