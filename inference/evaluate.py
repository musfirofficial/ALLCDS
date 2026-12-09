"""Evaluate a labeled directory containing all/ and hem/ image folders."""
import argparse
from pathlib import Path

from allcds.classifier import MODEL_VERSION, predict_bytes


def evaluate(root):
    counts = {}
    for label in ("ALL", "HEM"):
        folder = root / label.lower()
        images = sorted(path for path in folder.rglob("*")
                        if path.is_file() and path.suffix.lower() in {".bmp", ".png", ".jpg", ".jpeg"})
        if not images:
            raise ValueError(f"No supported labeled images in {folder}")
        for image in images:
            try:
                _, predicted = predict_bytes(image.read_bytes())
            except ValueError as error:
                raise ValueError(f"{image}: {error}") from error
            pair = (label, predicted)
            counts[pair] = counts.get(pair, 0) + 1
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        counts = evaluate(args.directory)
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    tp = counts.get(("ALL", "ALL"), 0)
    fn = counts.get(("ALL", "HEM"), 0)
    fp = counts.get(("HEM", "ALL"), 0)
    tn = counts.get(("HEM", "HEM"), 0)
    total = tp + fn + fp + tn
    print(f"Model: {MODEL_VERSION} | Images: {total}")
    print("Actual class    Predicted ALL    Predicted HEM")
    print(f"ALL             {tp:13}    {fn:13}")
    print(f"HEM             {fp:13}    {tn:13}")
    print(f"Accuracy: {(tp + tn) / total:.2%}")
    print(f"ALL sensitivity: {tp / (tp + fn):.2%}")
    print(f"HEM specificity (ALL is positive): {tn / (tn + fp):.2%}")
