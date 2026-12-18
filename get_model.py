"""Download the trained model (about 2 GB) into model/, so you can skip download_data.py and train.py."""
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://github.com/Shridhar-prabhu/Ai-cookmate/releases/download/model-v1/cookmate-model.zip"
HERE = Path(__file__).parent
ZIP = HERE / "cookmate-model.zip"


def progress(blocks, block_size, total):
    print(f"\rDownloading... {min(blocks * block_size, total) / 1e6:,.0f} of {total / 1e6:,.0f} MB", end="", flush=True)


if __name__ == "__main__":
    if (HERE / "model" / "food_vectors.npy").exists():
        sys.exit("model/ is already there. Run: python app.py")
    urllib.request.urlretrieve(URL, ZIP, progress)
    print("\nUnpacking...")
    with zipfile.ZipFile(ZIP) as z:
        z.extractall(HERE)
    ZIP.unlink()
    print("Done. Now run: python app.py")
