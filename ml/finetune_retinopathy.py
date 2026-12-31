"""Fine-tunes the last ResNet-50 block to detect diabetic retinopathy.

The original model (ml/train_model.py) trained only the final classifier on an
unbalanced dataset, so it scored most healthy eyes as high risk. This script
starts from that model, trains the last convolutional block and the classifier
with balanced classes. The cut-off is chosen on validation images so that it
catches a target share of diseased eyes (95% by default): for screening, a missed
case is worse than a false alarm.

The earlier layers stay frozen, so their output is computed once and reused.
That makes training possible on a normal laptop CPU.

Output: models/retinopathy_finetune.pth (only the layers that changed).

Data (download first, not in the repository, all CC BY 4.0):
  retinamnist_224.npz            https://zenodo.org/records/10519652
  IDRiD "B. Disease Grading"     https://zenodo.org/records/17219542
  RFMiD 2.0 (unzipped)           https://zenodo.org/records/7505822

Usage:
  python ml/finetune_retinopathy.py --retinamnist FILE --idrid DIR --rfmid DIR
"""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms

ROOT = Path(__file__).resolve().parent.parent
EPOCHS = 8
SEED = 42

preprocess = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


def load_model():
    model = models.resnet50()
    model.fc = nn.Sequential(nn.Linear(2048, 256), nn.ReLU(), nn.Dropout(0.5), nn.Linear(256, 1), nn.Sigmoid())
    model.load_state_dict(torch.load(ROOT / "models" / "cardio_risk_model.h5", map_location="cpu"))
    return model.eval()


def side_bars(image):
    """RetinaMNIST is cropped square; real camera images have black side bars."""
    return cv2.copyMakeBorder(image, 0, 0, 38, 38, cv2.BORDER_CONSTANT)


def read(path):
    image = Image.open(path).convert("RGB")
    image.thumbnail((900, 900))
    return np.asarray(image)


def load_idrid(folder, split):
    folder = Path(folder)
    table = next(p for p in folder.rglob("*.csv") if split in p.name)
    images = {p.stem: p for p in folder.rglob("*.jpg") if split in str(p.parent)}
    rows = [(r["Image name"].strip(), int(r["Retinopathy grade"])) for r in csv.DictReader(open(table))]

    with ThreadPoolExecutor() as pool:
        return list(pool.map(read, [images[name] for name, _ in rows])), np.array([grade for _, grade in rows])


def load_rfmid(folder, split):
    """RFMiD has no grades: normal eyes become 0 and diabetic retinopathy becomes 2."""
    folder = Path(folder) / f"{split}_set"
    images = {p.stem: p for p in folder.iterdir()}
    paths, grades = [], []
    for row in csv.DictReader(open(next(folder.glob("*.csv")), encoding="latin-1")):
        normal, diabetic = [(row[c] or "").strip() == "1" for c in ("WNL", "DR")]
        if normal != diabetic and row["ID"].strip() in images:
            paths.append(images[row["ID"].strip()])
            grades.append(2 if diabetic else 0)
    with ThreadPoolExecutor() as pool:
        return list(pool.map(read, paths)), np.array(grades)


def frozen_features(model, images, flips):
    """Output of the frozen layers. With flips, returns the image and 3 flipped copies."""
    out = []
    with torch.no_grad():
        for i in range(0, len(images), 32):
            x = torch.stack([preprocess(Image.fromarray(a)) for a in images[i:i + 32]])
            views = [x, x.flip(3), x.flip(2), x.flip(2, 3)] if flips else [x]
            views = [model.layer3(model.layer2(model.layer1(
                model.maxpool(model.relu(model.bn1(model.conv1(v))))))).half() for v in views]
            out.append(torch.stack(views, 1))
    return torch.cat(out)


def logits(model, features):
    x = torch.flatten(model.avgpool(model.layer4(features.float())), 1)
    return model.fc[:-1](x).squeeze(1)


def predict(model, features):
    model.eval()
    with torch.no_grad():
        return torch.cat([logits(model, f[:, 0]) for f in features.split(64)]).numpy()


def auc(scores, positive):
    ranks = scores.argsort().argsort() + 1
    n = positive.sum()
    return (ranks[positive].sum() - n * (n + 1) / 2) / (n * (len(scores) - n))


def report(name, scores, grades, cutoff=0.0):
    sick, flagged = grades > 0, scores >= cutoff
    severe = grades >= 3
    severe_text = f" | severe cases caught {flagged[severe].mean():.1%}" if severe.any() else ""
    print(f"  {name:22s} AUC {auc(scores, sick):.3f} | accuracy {(flagged == sick).mean():.1%}"
          f" | sensitivity {flagged[sick].mean():.1%} | specificity {(~flagged[~sick]).mean():.1%}"
          + severe_text, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--retinamnist", required=True)
    parser.add_argument("--idrid", required=True)
    parser.add_argument("--rfmid", required=True)
    parser.add_argument("--sensitivity", type=float, default=0.95,
                        help="share of diseased validation images the cut-off must catch")
    args = parser.parse_args()
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)

    data = np.load(args.retinamnist)
    mnist = {s: ([side_bars(a) if i % 2 else a for i, a in enumerate(data[f"{s}_images"])],
                 data[f"{s}_labels"].ravel().astype(int)) for s in ("train", "val", "test")}
    idrid_images, idrid_grades = load_idrid(args.idrid, "Training")
    order = rng.permutation(len(idrid_grades))
    held_out, kept = order[:80], order[80:]

    rfmid = load_rfmid(args.rfmid, "Training")
    sets = {
        "train": (mnist["train"][0] + [idrid_images[i] for i in kept] + rfmid[0],
                  np.concatenate([mnist["train"][1], idrid_grades[kept], rfmid[1]])),
        "RetinaMNIST validation": mnist["val"],
        "IDRiD validation": ([idrid_images[i] for i in held_out], idrid_grades[held_out]),
        "RFMiD validation": load_rfmid(args.rfmid, "Validation"),
        "RetinaMNIST test": mnist["test"],
        "IDRiD test": load_idrid(args.idrid, "Testing"),
        "RFMiD test": load_rfmid(args.rfmid, "Test"),
    }
    validation = [name for name in sets if name.endswith("validation")]
    model = load_model()
    features = {name: frozen_features(model, images, flips=name == "train") for name, (images, _) in sets.items()}
    grades = {name: g for name, (_, g) in sets.items()}

    print("Before fine-tuning:")
    for name in list(sets)[1:]:
        report(name, predict(model, features[name]), grades[name])

    for p in model.parameters():
        p.requires_grad = False
    for p in [*model.layer4.parameters(), *model.fc.parameters()]:
        p.requires_grad = True
    optimizer = torch.optim.AdamW([
        {"params": model.layer4.parameters(), "lr": 1e-4},
        {"params": model.fc.parameters(), "lr": 5e-4},
    ], weight_decay=0.05)
    steps = EPOCHS * (len(grades["train"]) // 32)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, steps)

    sick = torch.tensor(grades["train"] > 0)
    # Balanced classes: healthy and diseased images count equally overall
    class_weight = torch.where(sick, len(sick) / (2 * sick.sum()), len(sick) / (2 * (~sick).sum()))
    best, best_state = 0, None
    for epoch in range(EPOCHS):
        model.eval()  # keeps the batch-norm statistics fixed; only dropout is active
        model.fc.train()
        total = 0
        for batch in torch.randperm(len(sick)).split(32)[:len(sick) // 32]:
            view = torch.randint(0, 4, (len(batch),))
            out = logits(model, features["train"][batch, view])
            target = sick[batch].float() * 0.9 + 0.05
            loss = nn.functional.binary_cross_entropy_with_logits(out, target, weight=class_weight[batch])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            schedule.step()
            total += loss.item()
        score = np.mean([auc(predict(model, features[n]), grades[n] > 0) for n in validation])
        print(f"Epoch {epoch + 1}/{EPOCHS} - loss {total / (len(sick) // 32):.3f} - validation AUC {score:.3f}", flush=True)
        if score > best:
            best = score
            best_state = {k: v.clone() for k, v in model.state_dict().items() if k.startswith(("layer4", "fc"))}
    model.load_state_dict(best_state, strict=False)

    # Choose the cut-off on validation images only (each dataset counts equally),
    # then shift the bias so that it sits at 0.5
    sick_scores = [predict(model, features[n])[grades[n] > 0] for n in validation]
    cutoff = max(c for c in np.concatenate(sick_scores)
                 if np.mean([(s >= c).mean() for s in sick_scores]) >= args.sensitivity)
    best_state["fc.3.bias"] -= float(cutoff)
    model.load_state_dict(best_state, strict=False)

    print("After fine-tuning:")
    for name in list(sets)[1:]:
        report(name, predict(model, features[name]), grades[name])
    torch.save({k: v.half() if v.is_floating_point() else v for k, v in best_state.items()},
               ROOT / "models" / "retinopathy_finetune.pth")


if __name__ == "__main__":
    main()
