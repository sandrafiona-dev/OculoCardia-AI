"""Trains the "is this a retinal image?" check used by the backend.

It is a logistic regression on features the ResNet-50 already computes, so it
adds almost no work at prediction time. It uses the third block, which stays
frozen during fine-tuning, so new fine-tuned weights do not affect it. Output: models/retina_check.npy
(1024 weights followed by the bias).

Data (download these first, they are not in the repository):
  retinamnist_224.npz   https://zenodo.org/records/10519652   (CC BY 4.0)
  RFMiD 2.0, unzipped   https://zenodo.org/records/7505822    (CC BY 4.0)
  any folder of ordinary photos, e.g. TensorFlow's flower_photos

Usage:
  python ml/train_retina_check.py --retinamnist FILE --rfmid DIR --photos DIR
"""
import argparse
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms

ROOT = Path(__file__).resolve().parent.parent
THRESHOLD = 0.5  # keep in step with RETINA_THRESHOLD in backend/utils.py
rng = np.random.default_rng(42)

preprocess = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


def load_backbone():
    model = models.resnet50()
    model.fc = nn.Sequential(nn.Linear(2048, 256), nn.ReLU(), nn.Dropout(0.5), nn.Linear(256, 1), nn.Sigmoid())
    model.load_state_dict(torch.load(ROOT / "models" / "cardio_risk_model.h5", map_location="cpu"))
    model.layer4 = nn.Identity()
    model.fc = nn.Identity()
    return model.eval()


def features(model, images):
    out = []
    with torch.no_grad():
        for i in range(0, len(images), 32):
            batch = torch.stack([preprocess(Image.fromarray(a)) for a in images[i:i + 32]])
            out.append(model(batch))
    return nn.functional.normalize(torch.cat(out)).double()


def load_folder(folder, limit):
    paths = sorted(p for p in Path(folder).rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    paths = [paths[i] for i in rng.permutation(len(paths))[:limit]]
    images = []
    for path in paths:
        image = Image.open(path).convert("RGB")
        image.thumbnail((900, 900))
        images.append(np.asarray(image))
    return images


def round_orange(photo):
    """Hard negative: an ordinary photo tinted and cropped to look like a fundus image."""
    grey = cv2.resize(photo, (400, 400)).mean(axis=2, keepdims=True)
    tinted = np.clip(grey * np.array([1.1, 0.55, 0.25]), 0, 255).astype(np.uint8)
    mask = np.zeros((400, 400, 1), np.uint8)
    cv2.circle(mask, (200, 200), 195, 1, -1)
    return tinted * mask


def cartoon_eye(_):
    """Hard negative: a drawn orange disc with lines and a bright spot."""
    image = np.zeros((420, 500, 3), np.uint8)
    cv2.circle(image, (250, 210), 190, tuple(int(v) for v in rng.integers((150, 50, 10), (230, 130, 70))), -1)
    for _ in range(rng.integers(0, 6)):
        start, end = rng.integers(80, 340, (2, 2)).tolist()
        cv2.line(image, start, end, (90, 20, 10), 4)
    cv2.circle(image, (150, 150), 30, (250, 240, 120), -1)
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--retinamnist", required=True)
    parser.add_argument("--rfmid", required=True)
    parser.add_argument("--photos", required=True)
    args = parser.parse_args()

    retinamnist = np.load(args.retinamnist)["train_images"]
    photos = load_folder(args.photos, 400)
    groups = {  # name: (label, images)
        "RetinaMNIST": (1, list(retinamnist[rng.permutation(len(retinamnist))[:400]])),
        "RFMiD": (1, load_folder(args.rfmid, 300)),
        "photos": (0, photos),
        "round orange photos": (0, [round_orange(p) for p in photos[:150]]),
        "cartoon eyes": (0, [cartoon_eye(i) for i in range(60)]),
    }

    model = load_backbone()
    train, test = {}, {}
    for name, (label, images) in groups.items():
        x = features(model, images)
        # Tinted photos reuse the first photos, so split by position to keep them on the same side
        order = torch.arange(len(x))
        train[name], test[name] = (label, x[order % 4 != 0]), (label, x[order % 4 == 0])

    x = torch.cat([v for _, v in train.values()])
    y = torch.cat([torch.full((len(v),), float(label), dtype=torch.float64) for label, v in train.values()])
    class_groups = {label: sum(1 for other, _ in train.values() if other == label) for label in (0, 1)}
    w = torch.cat([torch.full((len(v),), 1 / len(v) / class_groups[label], dtype=torch.float64)
                   for label, v in train.values()])

    weights = torch.zeros(x.shape[1], dtype=torch.float64, requires_grad=True)
    bias = torch.zeros(1, dtype=torch.float64, requires_grad=True)
    optimizer = torch.optim.LBFGS([weights, bias], max_iter=300, line_search_fn="strong_wolfe")

    def closure():
        optimizer.zero_grad()
        losses = nn.functional.binary_cross_entropy_with_logits(x @ weights + bias, y, reduction="none")
        loss = (w * losses).sum() + 1e-4 * (weights @ weights)
        loss.backward()
        return loss

    optimizer.step(closure)

    print("Held-out images accepted as retinas:")
    with torch.no_grad():
        for name, (label, v) in test.items():
            accepted = (torch.sigmoid(v @ weights + bias) >= THRESHOLD).sum().item()
            print(f"  {name:22s} {accepted}/{len(v)} (should be {'all' if label else 'none'})")
        out = torch.cat([weights, bias]).numpy().astype(np.float32)
    np.save(ROOT / "models" / "retina_check.npy", out)


if __name__ == "__main__":
    main()
