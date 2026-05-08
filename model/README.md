# 🤖 Trash2Cash — Custom AI Model

This folder holds your **TensorFlow.js waste classification model** trained with [Teachable Machine](https://teachablemachine.withgoogle.com/).

## Required Files

Place these 3 files in this `/model/` folder:

| File | Description |
|------|-------------|
| `model.json` | Model architecture + weight manifest |
| `weights.bin` | Binary weight data |
| `metadata.json` | Class labels and config (already provided) |

## How to Train Your Custom Model

1. Go to **[Teachable Machine](https://teachablemachine.withgoogle.com/)**
2. Choose **Image Project → Standard Image Model**
3. Create classes: `Plastic`, `Glass`, `Paper`, `Metal`, `Non-recyclable`
4. Upload or capture 80–200 images per class
5. Click **Train Model**
6. Export as **TensorFlow.js → Floating Point**
7. Download and extract into this `/model/` folder

## Without Custom Model

If `model.json` is missing, the scanner **automatically falls back to MobileNet** (ImageNet label mapping). The system is always functional.

## Adding Future Classes

Edit `metadata.json` to add new classes:
```json
"E-Waste":        { "recyclable": true,  "price": 15, "icon": "💻" },
"Cardboard":      { "recyclable": true,  "price": 2,  "icon": "📦" },
"Battery Waste":  { "recyclable": true,  "price": 8,  "icon": "🔋" },
"Food Waste":     { "recyclable": false, "price": 0,  "icon": "🍎" }
```

Re-train the Teachable Machine model with the new classes and replace the files here.

## Model Performance Tips

- Use **consistent lighting** when capturing training images
- Include images from **multiple angles** per item
- Balance class sizes (similar number of images per class)
- Add negative examples to the `Non-recyclable` class
- Aim for **150+ images per class** for best results
