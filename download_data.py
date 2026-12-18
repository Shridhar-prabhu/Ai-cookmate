"""Step 1: download the recipe datasets (about 830 MB) into data/."""
from huggingface_hub import snapshot_download

snapshot_download("corbt/all-recipes", repo_type="dataset", local_dir="data/world", allow_patterns="*.parquet")
snapshot_download("nf-analyst/indian_recipe", repo_type="dataset", local_dir="data/indian", allow_patterns="*.csv")
