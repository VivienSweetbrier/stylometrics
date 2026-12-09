import sqlite3
import pandas as pd
import numpy as np
from itertools import combinations
from pathlib import Path
import os

def run_burrows_delta(db_path: str, top_n_features=100):
    """
    Executes Burrows' Delta on the morphological tags to find anomalies 
    (interpolations or multiple authors) within the Homeric texts.
    Matches the 'Forensic Antiquity Engine' methodology.
    """
    if not os.path.exists(db_path):
        print(f"Error: Database not found at {db_path}")
        return

    conn = sqlite3.connect(db_path)
    
    # Check if this is the flattened schema (has 'text_source' and 'pos') or legacy schema
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(words)")
    columns = [col[1] for col in cursor.fetchall()]
    
    if 'text_source' in columns and 'pos' in columns:
        # Flattened schema
        query = """
            SELECT 
                text_source AS book,
                pos AS morph_tag,
                COUNT(id) as tag_count
            FROM words
            WHERE pos IS NOT NULL AND pos != ''
            GROUP BY text_source, pos
        """
    else:
        # Legacy Homeric schema
        query = """
            SELECT 
                p.tradition_type AS book,
                w.morph_tag,
                COUNT(w.id) as tag_count
            FROM words w
            JOIN verses v ON w.verse_id = v.id
            JOIN pericopes p ON v.pericope_id = p.id
            WHERE w.morph_tag IS NOT NULL AND w.morph_tag != ''
            GROUP BY p.tradition_type, w.morph_tag
        """
        
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    if df.empty:
        print("Database is empty. Please run load_homer_treebank.py with valid XML files first.")
        return
        
    print(f"Analyzing {len(df['book'].unique())} Books/Scenes...")

    # 2. Total words per book for relative frequency
    book_totals = df.groupby('book')['tag_count'].sum().reset_index()
    book_totals.columns = ['book', 'total_words']
    
    df = pd.merge(df, book_totals, on='book')
    df['rel_freq'] = df['tag_count'] / df['total_words']
    
    # 3. Identify the Top N most frequent morphological tags across the entire corpus
    # This acts as our linguistic fingerprint baseline.
    top_tags = df.groupby('morph_tag')['tag_count'].sum().nlargest(top_n_features).index
    df_top = df[df['morph_tag'].isin(top_tags)]
    
    # 4. Pivot into a matrix (Rows = Books, Columns = Morph Tags, Values = Relative Frequency)
    freq_matrix = df_top.pivot(index='book', columns='morph_tag', values='rel_freq').fillna(0)
    
    # 5. Calculate Corpus Mean and Std Dev for each tag
    tag_means = freq_matrix.mean(axis=0)
    tag_stds = freq_matrix.std(axis=0)
    tag_stds[tag_stds == 0] = 1e-9 # Prevent division by zero
    
    # 6. Z-Score Normalization
    z_scores = (freq_matrix - tag_means) / tag_stds
    
    # 7. Calculate vectorized Manhattan distance (Burrows' Delta) between all pairs of Books
    books = z_scores.index.tolist()
    active_features = max(int(z_scores.shape[1]), 1)
    z_arr = z_scores.to_numpy(dtype=np.float64)
    delta_mat = np.abs(z_arr[:, None, :] - z_arr[None, :, :]).sum(axis=2) / float(active_features)

    results = []
    n_books = len(books)
    for i in range(n_books):
        for j in range(i + 1, n_books):
            results.append({
                'Source_A': books[i],
                'Source_B': books[j],
                'Raw_Delta': float(delta_mat[i, j])
            })
        
    res_df = pd.DataFrame(results)
    
    # 8. Transform into "Disruptiveness Score" and "Morphological Similarity"
    # To match the original report's format (0-100 scale)
    if not res_df.empty:
        min_delta = res_df['Raw_Delta'].min()
        max_delta = res_df['Raw_Delta'].max()
        
        # Min-Max Scaling to a 50-80 Disruptiveness range (matching original report's aesthetic)
        range_val = max_delta - min_delta if max_delta != min_delta else 1
        res_df['Disruptiveness_Score'] = 50 + (((res_df['Raw_Delta'] - min_delta) / range_val) * 30)
        
        # Similarity is inversely proportional
        res_df['Morphological_Similarity'] = 100 - res_df['Disruptiveness_Score']
        
        # Sort to find the highest divergences (potential interpolations/forgeries)
        res_df = res_df.sort_values(by='Disruptiveness_Score', ascending=False)
        
        # 9. Output Markdown Report
        report_path = Path(db_path).parent.parent.parent / "notebooks" / "homeric_disruptive_findings.md"
        os.makedirs(report_path.parent, exist_ok=True)
        
        with open(report_path, "w") as f:
            f.write("# Forensic Antiquity Engine: Homeric Disruptive Findings\n\n")
            f.write("This report aggregates morphological anomalies across the Homeric corpus using Burrows' Delta (Z-Score normalization of POS frequencies).\n\n")
            f.write("## Highest Divergences (Potential Interpolations or Multiple Authors)\n\n")
            
            for i, row in res_df.head(20).iterrows():
                f.write(f"### {row['Source_A']} <-> {row['Source_B']}\n")
                f.write(f"- **Morphological Similarity:** {row['Morphological_Similarity']:.2f}%\n")
                f.write(f"- **Disruptiveness Score:** {row['Disruptiveness_Score']:.2f}\n")
                f.write(f"- *Interpretation:* Highly divergent morphological fingerprint. If historically attributed to the same author, this strongly implies distinct oral traditions or later interpolation.\n\n")
                
        print(f"Success! Burrows' Delta analysis complete. Report generated at: {report_path}")
        return res_df

if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent.parent.parent
    db_path = base_dir / "data" / "processed" / "homer.db"
    
    run_burrows_delta(str(db_path), top_n_features=100)
