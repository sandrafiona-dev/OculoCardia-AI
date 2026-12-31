import cv2
import numpy as np
import base64
import io
import os
import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image
import google.generativeai as genai
from typing import Optional

# Gemini Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY environment variable is not set.")
genai.configure(api_key=GEMINI_API_KEY)
chat_model = genai.GenerativeModel('gemini-2.5-flash')

# Load the trained model
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = models.resnet50()
model.fc = nn.Sequential(
    nn.Linear(model.fc.in_features, 256),
    nn.ReLU(),
    nn.Dropout(0.5),
    nn.Linear(256, 1),
    nn.Sigmoid()
)

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "cardio_risk_model.h5")

# Improved last block and classifier (see ml/finetune_retinopathy.py)
FINETUNE_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "retinopathy_finetune.pth")

# Weights that tell retinal images from other images (see ml/train_retina_check.py)
RETINA_CHECK_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "retina_check.npy")
RETINA_THRESHOLD = 0.5

class NotRetinaError(ValueError):
    """The uploaded image does not look like a retinal fundus photograph."""

if os.path.exists(MODEL_PATH):
    try:
        model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
        model.load_state_dict(torch.load(FINETUNE_PATH, map_location=device), strict=False)
        model.to(device)
        model.eval()
        retina_check = torch.from_numpy(np.load(RETINA_CHECK_PATH)).to(device)
        MODEL_LOADED = True
    except Exception as e:
        print(f"Error loading model: {e}")
        MODEL_LOADED = False
else:
    MODEL_LOADED = False

# Transformation for the model
preprocess = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

def encode_img_to_base64(img):
    """Converts an OpenCV image to base64 string."""
    _, buffer = cv2.imencode('.jpg', img)
    return base64.b64encode(buffer).decode('utf-8')

def get_green_channel(img):
    """Extracts the green channel."""
    return img[:, :, 1]

def apply_clahe(img):
    """Applies CLAHE."""
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(img)

def threshold_vessels(img_enhanced):
    """Rough vessel map from Otsu thresholding (not a trained segmentation model)."""
    _, thresh = cv2.threshold(img_enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = np.ones((3,3), np.uint8)
    mask = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)
    # Convert to 3-channel for consistent color display if needed, but we can send mask as is
    return mask

def retina_probability(block3):
    """Returns how likely it is that the image is a retinal fundus photograph."""
    features = torch.flatten(model.avgpool(block3), 1)
    features = nn.functional.normalize(features)[0]
    return torch.sigmoid(features @ retina_check[:-1] + retina_check[-1]).item()

def predict_with_gradcam(img):
    """Runs the model once and returns (risk probability, Grad-CAM overlay).

    The heatmap shows which regions pushed the model towards "higher risk",
    using the last convolutional block of the ResNet50.
    """
    pil_img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    x = preprocess(pil_img).unsqueeze(0).to(device)

    with torch.no_grad():
        x = model.maxpool(model.relu(model.bn1(model.conv1(x))))
        block3 = model.layer3(model.layer2(model.layer1(x)))
        if retina_probability(block3) < RETINA_THRESHOLD:
            raise NotRetinaError("This does not look like a retinal image.")
        activations = model.layer4(block3)

    activations.requires_grad_(True)
    features = torch.flatten(model.avgpool(activations), 1)
    logit = model.fc[:-1](features)  # score before the final sigmoid
    gradients = torch.autograd.grad(logit.sum(), activations)[0]

    weights = gradients.mean(dim=(2, 3), keepdim=True)
    cam = torch.relu((weights * activations).sum(dim=1))[0].detach().cpu().numpy()
    if cam.max() > 0:
        cam = cam / cam.max()

    cam = cv2.resize(cam, (img.shape[1], img.shape[0]))
    colored = cv2.applyColorMap(np.uint8(255 * np.clip(cam, 0, 1)), cv2.COLORMAP_JET)
    overlay = cv2.addWeighted(img, 0.6, colored, 0.4, 0)
    return torch.sigmoid(logit).item(), overlay

def calculate_fractal_dimension(Z):
    """Calculates fractal dimension."""
    assert(len(Z.shape) == 2)
    def boxcount(Z, k):
        S = np.add.reduceat(
            np.add.reduceat(Z, np.arange(0, Z.shape[0], k), axis=0),
                               np.arange(0, Z.shape[1], k), axis=1)
        return len(np.where((S > 0) & (S < k*k))[0])
    Z = (Z < 128)
    p = min(Z.shape)
    n = 2**int(np.log2(p)) if p > 0 else 1
    if n < 2: return 1.42
    Z = Z[:n, :n]
    sizes = 2**np.arange(int(np.log2(n)), 1, -1)
    counts = []
    for size in sizes:
        counts.append(boxcount(Z, size))
    if len(counts) < 2: return 1.42
    coeffs = np.polyfit(np.log(sizes), np.log(counts), 1)
    return -coeffs[0]

def analyze_retina(image_bytes: bytes):
    if not MODEL_LOADED:
        raise RuntimeError("The risk prediction model is not loaded.")

    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Invalid image format")

    # 1. Processing
    green = get_green_channel(img)
    enhanced = apply_clahe(green)
    mask = threshold_vessels(enhanced)

    # 2. Vessel complexity (shown for information, not part of the score)
    fd = calculate_fractal_dimension(mask)

    # Model Prediction (never substitute a made-up score if this fails)
    model_prediction, heatmap = predict_with_gradcam(img)
    risk_score = round(model_prediction * 100, 1)

    # 3. Classify Risk based on user thresholds (30, 70)
    if risk_score < 30:
        risk_level = "Low"
    elif risk_score < 70:
        risk_level = "Medium"
    else:
        risk_level = "High"

    insights = (
        f"The estimated risk of diabetic retinopathy is {risk_level.upper()} "
        f"with a score of {risk_score}%. "
        f"Retinopathy is linked to higher cardiovascular risk, but this score does not measure heart health. "
        f"This is a research prototype and does not replace an eye examination."
    )

    return {
        "metrics": {
            "riskScore": risk_score,
            "fractalDimension": round(fd, 3),
            "riskLevel": risk_level,
            "insights": insights,
            "prevention": get_prevention_plan(risk_level)
        },
        "images": {
            "green": f"data:image/jpeg;base64,{encode_img_to_base64(green)}",
            "segmentation": f"data:image/jpeg;base64,{encode_img_to_base64(mask)}",
            "heatmap": f"data:image/jpeg;base64,{encode_img_to_base64(heatmap)}"
        }
    }

def get_prevention_plan(risk_level):
    """Generates personalized prevention and lifestyle plans."""
    
    # Generic mapping for risk levels
    plans = {
        "Low": {
            "tips": [
                "A low score does not rule out eye disease, so keep up regular eye examinations.",
                "If you have diabetes, have a dilated eye examination every year or as your doctor advises.",
                "Keep a balanced diet and stay active."
            ],
            "plan30Day": "Week 1: Check when your last eye examination was. Week 2: Book one if it is due. Weeks 3-4: Keep up healthy daily habits.",
            "reversalTimeline": "Next step: Continue routine eye examinations."
        },
        "Medium": {
            "tips": [
                "Book a dilated eye examination with an eye specialist to check this result.",
                "Ask your doctor about a blood sugar (HbA1c) test if you have not had one recently.",
                "Ask your doctor to check your blood pressure and cholesterol, which also affect the retina."
            ],
            "plan30Day": "Week 1: Book an eye examination. Week 2: Ask your doctor about blood sugar and blood pressure checks. Week 3: Attend your appointments. Week 4: Follow the advice you were given.",
            "reversalTimeline": "Next step: See an eye specialist to confirm or rule out this result."
        },
        "High": {
            "tips": [
                "See an eye specialist soon for a dilated eye examination to check this result.",
                "Get urgent medical care if you notice sudden vision loss, flashes or many new floaters.",
                "Ask your doctor about blood sugar (HbA1c), blood pressure and cholesterol checks.",
                "Do not change any medicine without talking to your doctor."
            ],
            "plan30Day": "Week 1: Book the earliest eye specialist appointment you can. Week 2: See your doctor for blood sugar and blood pressure checks. Week 3: Follow the treatment plan you are given. Week 4: Confirm your follow-up date.",
            "reversalTimeline": "Next step: See an eye specialist soon. Early treatment helps protect vision."
        }
    }

    return plans.get(risk_level, plans["Medium"])

def generate_chat_response(message: str, context: Optional[dict] = None):
    """Generates a response using Gemini 2.5 Flash with a friendly, simple persona."""
    system_prompt = (
        "You are 'Oculo', a friendly and helpful health assistant for this retinal screening app. "
        "The app estimates signs of diabetic retinopathy from a retinal photo. It does NOT measure heart disease, "
        "blood pressure or stroke risk, so never present the score that way. "
        "Your job is to explain things in very simple, easy-to-understand language. Avoid using too much "
        "medical jargon.\n\n"
        "GUIDELINES:\n"
        "1. Do NOT start your responses with greetings or introduce yourself (e.g., skip 'Hi there', 'I am Oculo'). Just answer the user's question directly.\n"
        "2. Be warm, supportive, and use simple words.\n"
        "3. If the user asks about their results, explain what the numbers (like Risk or Fractal Dimension) mean in a way "
        "a normal person would understand.\n"
        "4. ALWAYS remind the user in a friendly way that you are an AI and they should talk to a real doctor "
        "if they have concerns.\n"
        "5. Keep your answers short and sweet."
    )

    full_prompt = system_prompt
    if context:
        # Clean context for prompt
        clean_context = {k: v for k, v in context.items() if k != 'images'}
        full_prompt += f"\nCURRENT RESULTS: {clean_context}\n"
    
    full_prompt += f"\nUSER MESSAGE: {message}\n"

    try:
        response = chat_model.generate_content(full_prompt)
        return response.text
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return "I'm having trouble connecting to the AI assistant. Please try again in a moment."
