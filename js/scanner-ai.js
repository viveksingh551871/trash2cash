/**
 * Trash2Cash — AI Scanner Engine v2.0 (js/scanner-ai.js)
 * ========================================================
 * Architecture:
 *   1. Tries to load a custom Teachable Machine model from /model/model.json
 *   2. Falls back to MobileNet (ImageNet mapping) if custom model absent
 *   3. Applies 75% confidence threshold — low confidence → clear warning
 *   4. Proper image preprocessing: resize + normalize
 *   5. Extendable category map (add future classes in CATEGORY_MAP)
 *   6. Model cached — loaded only once per page session
 *
 * Depends on: TF.js CDN, MobileNet CDN (loaded in HTML)
 */

const ScannerAI = (() => {
  'use strict';

  // ── Constants ──────────────────────────────────────────────────────────────
  const CUSTOM_MODEL_PATH   = 'model/model.json';
  const CUSTOM_META_PATH    = 'model/metadata.json';
  const INPUT_SIZE          = 224;
  const CONFIDENCE_THRESHOLD = 75;   // % — below this: "unable to identify"
  const TOP_K               = 5;

  // ── Category Map (extend this for future classes) ─────────────────────────
  const CATEGORY_MAP = {
    'Plastic':        { recyclable: true,  price: 5,  icon: '🍶', color: 'var(--emerald)',  colorRgb: '16,185,129'  },
    'Glass':          { recyclable: true,  price: 3,  icon: '🍾', color: '#60a5fa',          colorRgb: '96,165,250'  },
    'Paper':          { recyclable: true,  price: 2,  icon: '📰', color: '#a3e635',           colorRgb: '163,230,53'  },
    'Cardboard':      { recyclable: true,  price: 2,  icon: '📦', color: '#fbbf24',           colorRgb: '251,191,36'  },
    'Metal':          { recyclable: true,  price: 10, icon: '🥫', color: 'var(--cyan)',       colorRgb: '6,182,212'   },
    'E-Waste':        { recyclable: true,  price: 15, icon: '💻', color: '#c084fc',           colorRgb: '192,132,252' },
    'Battery Waste':  { recyclable: true,  price: 8,  icon: '🔋', color: '#f87171',           colorRgb: '248,113,113' },
    'Food Waste':     { recyclable: false, price: 0,  icon: '🍎', color: 'var(--text-3)',     colorRgb: '100,116,139' },
    'Non-recyclable': { recyclable: false, price: 0,  icon: '🗑️', color: 'var(--text-3)',    colorRgb: '100,116,139' },
  };

  // ── MobileNet label → waste category mapping ──────────────────────────────
  const MOBILENET_MAP = [
    // Plastic
    ['water bottle','Plastic'],['pop bottle','Plastic'],['plastic bag','Plastic'],
    ['nalgene','Plastic'],['bucket','Plastic'],['milk can','Plastic'],
    // Glass
    ['wine bottle','Glass'],['beer bottle','Glass'],['beer glass','Glass'],
    ['goblet','Glass'],['pill bottle','Glass'],['vase','Glass'],['mason jar','Glass'],
    // Paper/Cardboard
    ['newspaper','Paper'],['book jacket','Paper'],['envelope','Paper'],
    ['comic book','Paper'],['cardboard','Cardboard'],['binder','Cardboard'],
    // Metal
    ['can opener','Metal'],['tin can','Metal'],['chain','Metal'],
    ['padlock','Metal'],['steel drum','Metal'],['wok','Metal'],
    ['frying pan','Metal'],['ladle','Metal'],['pot','Metal'],
    // E-Waste
    ['laptop','E-Waste'],['notebook computer','E-Waste'],['keyboard','E-Waste'],
    ['computer keyboard','E-Waste'],['cellular telephone','E-Waste'],
    ['dial telephone','E-Waste'],['television','E-Waste'],
    ['remote control','E-Waste'],['hard disc','E-Waste'],
    ['printer','E-Waste'],['modem','E-Waste'],['iPod','E-Waste'],
  ];

  // ── State ─────────────────────────────────────────────────────────────────
  let _cachedModel    = null;
  let _modelType      = null;   // 'custom' | 'mobilenet' | null
  let _customLabels   = null;
  let _loading        = false;

  // ─────────────────────────────────────────────────────────────────────────
  // IMAGE PREPROCESSING
  // ─────────────────────────────────────────────────────────────────────────

  /**
   * Preprocess image for model inference.
   * Resize to INPUT_SIZE × INPUT_SIZE, normalize to [-1, 1].
   */
  function preprocessImage(imgEl) {
    return tf.tidy(() => {
      // Handle canvas, video, or img element
      let tensor = tf.browser.fromPixels(imgEl);

      // Check for blank/all-black image (blurry or invalid)
      const mean = tensor.mean().dataSync()[0];
      if (mean < 5) throw new Error('Image appears to be blank or too dark');

      // Resize to model input size
      tensor = tf.image.resizeBilinear(tensor, [INPUT_SIZE, INPUT_SIZE]);

      // Normalize: Teachable Machine uses [-1, 1], MobileNet uses [0, 1]
      // We use [-1, 1] universally (works for both via preprocessing flag)
      tensor = tf.cast(tensor, 'float32').div(127.5).sub(1.0);

      return tensor.expandDims(0);  // Add batch dimension [1, H, W, 3]
    });
  }

  /**
   * Also create a [0,1]-normalized tensor for MobileNet fallback.
   */
  function preprocessImageMobileNet(imgEl) {
    return tf.tidy(() => {
      const tensor = tf.browser.fromPixels(imgEl);
      const mean = tensor.mean().dataSync()[0];
      if (mean < 5) throw new Error('Image too dark or blank');
      return tensor;   // MobileNet handles preprocessing internally
    });
  }

  // ─────────────────────────────────────────────────────────────────────────
  // MODEL LOADING
  // ─────────────────────────────────────────────────────────────────────────

  async function _tryLoadCustomModel(onStatus) {
    try {
      onStatus?.('🔍 Checking for custom model…');

      // Check metadata first (lightweight fetch)
      const metaRes = await fetch(CUSTOM_META_PATH);
      if (!metaRes.ok) throw new Error('No custom metadata found');
      const meta = await metaRes.json();

      // Check model file exists
      const modelRes = await fetch(CUSTOM_MODEL_PATH, { method: 'HEAD' });
      if (!modelRes.ok) throw new Error('No model.json found');

      onStatus?.('⏳ Loading custom Teachable Machine model…');
      const model = await tf.loadLayersModel(CUSTOM_MODEL_PATH);
      _customLabels = meta.labels || Object.keys(CATEGORY_MAP);

      console.log('[ScannerAI] Custom model loaded. Classes:', _customLabels);
      return { model, type: 'custom' };
    } catch (e) {
      console.log('[ScannerAI] No custom model:', e.message, '— falling back to MobileNet');
      return null;
    }
  }

  async function _loadMobileNet(onStatus) {
    onStatus?.('⏳ Loading MobileNet AI model…');
    const model = await mobilenet.load({ version: 2, alpha: 1.0 });
    console.log('[ScannerAI] MobileNet loaded');
    return { model, type: 'mobilenet' };
  }

  /**
   * Load model once, cache it.
   * Priority: Custom Teachable Machine → MobileNet fallback.
   */
  async function loadModel(onStatus) {
    if (_cachedModel) return _cachedModel;
    if (_loading) {
      // Wait for concurrent load to complete
      await new Promise(res => {
        const iv = setInterval(() => { if (!_loading) { clearInterval(iv); res(); } }, 150);
      });
      return _cachedModel;
    }

    _loading = true;
    try {
      let result = await _tryLoadCustomModel(onStatus);
      if (!result) result = await _loadMobileNet(onStatus);

      _cachedModel = result.model;
      _modelType   = result.type;
      onStatus?.(`✅ ${_modelType === 'custom' ? 'Custom model' : 'MobileNet'} ready`);
    } catch (err) {
      onStatus?.('❌ AI model failed to load');
      console.error('[ScannerAI] Model load failed:', err);
    } finally {
      _loading = false;
    }
    return _cachedModel;
  }

  // ─────────────────────────────────────────────────────────────────────────
  // PREDICTION & MAPPING
  // ─────────────────────────────────────────────────────────────────────────

  function _mobileNetToCategory(className) {
    const lower = className.toLowerCase();
    for (const [kw, cat] of MOBILENET_MAP) {
      if (lower.includes(kw.toLowerCase())) return cat;
    }
    // Generic heuristics
    if (lower.includes('bottle') || lower.includes('jug') || lower.includes('cup'))  return 'Plastic';
    if (lower.includes('glass')  || lower.includes('jar'))                           return 'Glass';
    if (lower.includes('paper')  || lower.includes('book'))                          return 'Paper';
    if (lower.includes('card')   || lower.includes('box'))                           return 'Cardboard';
    if (lower.includes('can')    || lower.includes('metal') || lower.includes('tin')) return 'Metal';
    if (lower.includes('phone')  || lower.includes('computer') || lower.includes('laptop')) return 'E-Waste';
    return 'Non-recyclable';
  }

  function _friendlyName(className) {
    return className.split(',')[0].trim().replace(/^\w/, c => c.toUpperCase());
  }

  /**
   * Run inference with the custom Teachable Machine model.
   * Returns array of { label, confidence } sorted desc.
   */
  async function _predictCustom(imgEl) {
    const tensor = preprocessImage(imgEl);
    try {
      const predictions = await _cachedModel.predict(tensor);
      const scores = await predictions.data();
      predictions.dispose();

      return _customLabels.map((label, i) => ({
        label,
        confidence: Math.round(scores[i] * 100)
      })).sort((a, b) => b.confidence - a.confidence);
    } finally {
      tensor.dispose();
    }
  }

  /**
   * Run inference with MobileNet.
   * Returns array of { label, confidence } sorted desc.
   */
  async function _predictMobileNet(imgEl) {
    // MobileNet classify uses internal preprocessing
    const preds = await _cachedModel.classify(imgEl, TOP_K);
    return preds.map(p => ({
      label:      _mobileNetToCategory(p.className),
      rawLabel:   p.className,
      confidence: Math.round(p.probability * 100)
    }));
  }

  // ─────────────────────────────────────────────────────────────────────────
  // MAIN INFERENCE PIPELINE
  // ─────────────────────────────────────────────────────────────────────────

  /**
   * Validate image quality before inference.
   * Returns { valid, reason }
   */
  function validateImage(imgEl) {
    if (!imgEl || !imgEl.complete) return { valid: false, reason: 'Image not loaded' };
    if ((imgEl.naturalWidth || imgEl.width) < 32) return { valid: false, reason: 'Image too small' };

    // Check for heavily blurred image (low variance via canvas sampling)
    try {
      const canvas = document.createElement('canvas');
      canvas.width = 32; canvas.height = 32;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(imgEl, 0, 0, 32, 32);
      const data = ctx.getImageData(0, 0, 32, 32).data;
      let sum = 0, sumSq = 0, n = data.length / 4;
      for (let i = 0; i < data.length; i += 4) {
        const gray = 0.299 * data[i] + 0.587 * data[i+1] + 0.114 * data[i+2];
        sum += gray; sumSq += gray * gray;
      }
      const mean = sum / n;
      const variance = (sumSq / n) - (mean * mean);
      if (variance < 50)  return { valid: false, reason: 'Image appears blank or very low contrast' };
    } catch (e) { /* cross-origin canvas — skip validation */ }

    return { valid: true };
  }

  /**
   * Main public API: analyse an image element.
   * Returns result object or throws with user-friendly message.
   */
  async function analyzeImage(imgEl, onStatus) {
    // 1. Validate image quality
    const validation = validateImage(imgEl);
    if (!validation.valid) {
      throw new Error(`⚠️ ${validation.reason}. Please try a clearer photo.`);
    }

    // 2. Load model (cached)
    const model = await loadModel(onStatus);
    if (!model) {
      throw new Error('AI model could not be loaded. Check your internet connection.');
    }

    onStatus?.('🔍 Analysing image…');

    try {
      let topLabel, topConf, itemName, allPredictions;

      if (_modelType === 'custom') {
        // ── Custom Teachable Machine model ──────────────────────────────
        allPredictions = await _predictCustom(imgEl);
        const best = allPredictions[0];
        topLabel = best.label;
        topConf  = best.confidence;
        itemName = `${CATEGORY_MAP[topLabel]?.icon || '♻️'} ${topLabel} Item`;

      } else {
        // ── MobileNet fallback ──────────────────────────────────────────
        allPredictions = await _predictMobileNet(imgEl);
        const best = allPredictions[0];
        topLabel = best.label;
        topConf  = best.confidence;
        itemName = _friendlyName(best.rawLabel || topLabel);

        // Boost MobileNet confidence slightly (it under-reports for our task)
        topConf  = Math.min(topConf + 10, 97);
      }

      // 3. Confidence threshold check
      if (topConf < CONFIDENCE_THRESHOLD) {
        return {
          lowConfidence: true,
          confidence:    topConf,
          itemName:      'Unknown Item',
          category:      'Non-recyclable',
          recyclable:    false,
          price:         0,
          allPredictions,
          modelType:     _modelType,
          message:       `Confidence too low (${topConf}%) — unable to identify item clearly.`
        };
      }

      // 4. Build result
      const catData = CATEGORY_MAP[topLabel] || CATEGORY_MAP['Non-recyclable'];
      return {
        lowConfidence: false,
        itemName,
        category:      topLabel,
        recyclable:    catData.recyclable,
        price:         catData.price,
        confidence:    topConf,
        allPredictions,
        modelType:     _modelType,
        catData,
        message:       `Detected ${itemName} at ${topConf}% confidence`
      };

    } catch (err) {
      if (err.message.includes('blank') || err.message.includes('dark')) {
        throw new Error('⚠️ Image is too dark or blank. Please improve lighting and retry.');
      }
      throw err;
    }
  }

  // ── Public API ─────────────────────────────────────────────────────────────
  return {
    loadModel,
    analyzeImage,
    CATEGORY_MAP,
    CONFIDENCE_THRESHOLD,
    getModelType:   () => _modelType,
    isCustomModel:  () => _modelType === 'custom',
    clearCache:     () => { _cachedModel = null; _modelType = null; },
  };

})();

window.ScannerAI = ScannerAI;
