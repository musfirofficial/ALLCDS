"""Classify one cell image using the ALLCDS SavedModel."""
import argparse
from pathlib import Path

from allcds.classifier import predict_bytes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    if not args.image.is_file():
        parser.error(f"Image file does not exist: {args.image}")
    score, label = predict_bytes(args.image.read_bytes())
    print(f"HEM score: {score:.6f} | Predicted cell class: {label}")
