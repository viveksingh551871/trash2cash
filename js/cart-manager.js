/**
 * Trash2Cash — Cart Manager v2.0 (js/cart-manager.js)
 * ====================================================
 * Manages cart state: fetch, add (with waste details), remove, clear, render.
 * New in v2: weight, quantity, price_per_kg, pickup scheduling per item.
 * Depends on: js/api.js, js/auth.js
 */

const CartManager = (() => {

  let _cartData = { items: [], total: 0, total_weight: 0, count: 0 };

  // ── Fetch cart from API ──────────────────────────────────────────────────
  async function fetchCart() {
    try {
      _cartData = await window.T2C_API.get('/cart');
      _cartData.total_weight = _cartData.total_weight || 0;
      return _cartData;
    } catch (e) {
      console.error('Cart fetch error:', e);
      return { items: [], total: 0, total_weight: 0, count: 0 };
    }
  }

  // ── Add item to cart (full waste-details payload) ────────────────────────
  async function addItem(item) {
    if (!window.Auth.isLoggedIn()) {
      window.Auth.requireLogin();
      return null;
    }
    const data = await window.T2C_API.post('/cart', item);
    await fetchCart();
    updateCartBadge();
    return data;
  }

  // ── Remove item ──────────────────────────────────────────────────────────
  async function removeItem(itemId) {
    await window.T2C_API.delete(`/cart/${itemId}`);
    _cartData.items        = _cartData.items.filter(i => i.id !== itemId);
    _cartData.total        = _cartData.items.reduce((s, i) => s + (i.total_price || i.price), 0);
    _cartData.total_weight = _cartData.items.reduce((s, i) => s + (i.weight || 0), 0);
    _cartData.count        = _cartData.items.length;
    updateCartBadge();
    return _cartData;
  }

  // ── Clear entire cart ────────────────────────────────────────────────────
  async function clearCart() {
    await window.T2C_API.delete('/cart');
    _cartData = { items: [], total: 0, total_weight: 0, count: 0 };
    updateCartBadge();
  }

  // ── Update navbar cart badge ─────────────────────────────────────────────
  function updateCartBadge() {
    document.querySelectorAll('.cart-badge').forEach(el => {
      el.textContent = _cartData.count;
      el.style.display = _cartData.count > 0 ? 'inline' : 'none';
    });
  }

  // ── Category helpers ─────────────────────────────────────────────────────
  const EMOJI = { Plastic:'🍶', Glass:'🍾', Paper:'📰', Cardboard:'📦',
                  Metal:'🥫', 'E-Waste':'💻', 'Battery Waste':'🔋', 'Food Waste':'🍎' };
  const COLOR = {
    Plastic:'var(--emerald)', Glass:'#60a5fa', Paper:'#a3e635',
    Cardboard:'#fbbf24', Metal:'var(--cyan)', 'E-Waste':'#c084fc',
    'Battery Waste':'#f87171', 'Food Waste':'var(--text-3)',
  };

  function _emoji(cat) { return EMOJI[cat] || '♻️'; }
  function _color(cat) { return COLOR[cat] || 'var(--emerald)'; }

  // ── Render cart items (upgraded v2 rows) ─────────────────────────────────
  function renderCartItems(container, onRemove) {
    if (!container) return;

    if (!_cartData.items.length) {
      container.innerHTML = `
        <div style="text-align:center;padding:60px 20px;color:var(--text-3);">
          <div style="font-size:3rem;margin-bottom:16px;">🛒</div>
          <div style="font-size:1.1rem;margin-bottom:8px;color:var(--text-2);">Your cart is empty</div>
          <div style="font-size:.85rem;margin-bottom:20px;">Scan waste items to start earning</div>
          <a href="scanner.html" class="btn btn-primary" style="display:inline-block;">
            📱 Start Scanning
          </a>
        </div>`;
      return;
    }

    container.innerHTML = _cartData.items.map(item => {
      const price        = (item.total_price || item.price || 0).toFixed(2);
      const basePrice    = (item.price || 0).toFixed(2);
      const weightKg     = (item.weight || 0).toFixed(2);
      const qty          = item.quantity || 1;
      const ppkg         = item.price_per_kg || 0;
      const col          = _color(item.category);
      const weightLabel  = weightKg > 0 ? `${weightKg} kg` : '—';
      const ppkgLabel    = ppkg > 0 ? `₹${ppkg}/kg` : '';
      const dateStr      = item.pickup_date ? `📅 ${item.pickup_date}` : '';
      const timeStr      = item.pickup_time ? `⏰ ${item.pickup_time}` : '';
      const addrStr      = item.address ? `📍 ${item.address.substring(0, 45)}${item.address.length > 45 ? '…' : ''}` : '';

      return `
        <div class="cart-item-row" id="ci-${item.id}" style="
          display:flex;flex-direction:column;gap:0;
          border-bottom:1px solid rgba(255,255,255,.05);
          transition:background .2s;">
          <!-- Top row -->
          <div style="display:flex;align-items:center;gap:14px;padding:16px 20px 10px;">
            <div style="width:48px;height:48px;background:rgba(16,185,129,.08);border:1px solid rgba(16,185,129,.15);
              border-radius:14px;display:flex;align-items:center;justify-content:center;
              font-size:1.4rem;flex-shrink:0;">
              ${_emoji(item.category)}
            </div>
            <div style="flex:1;min-width:0;">
              <div style="font-weight:700;font-size:.92rem;margin-bottom:3px;">${item.item_name}</div>
              <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;">
                <span style="display:inline-flex;align-items:center;gap:4px;padding:2px 9px;border-radius:50px;
                  font-size:.7rem;font-weight:700;background:rgba(${_colorRgb(item.category)},.12);
                  color:${col};border:1px solid rgba(${_colorRgb(item.category)},.25);">
                  ${_emoji(item.category)} ${item.category}
                </span>
                ${item.recyclable ? '<span style="font-size:.7rem;color:var(--emerald);">✅ Recyclable</span>' : '<span style="font-size:.7rem;color:var(--text-3);">🗑️ Non-recyclable</span>'}
              </div>
            </div>
            <div style="text-align:right;flex-shrink:0;">
              <div style="font-size:1.1rem;font-weight:900;color:var(--emerald);">₹${price}</div>
              ${ppkgLabel ? `<div style="font-size:.68rem;color:var(--text-3);">${ppkgLabel}</div>` : ''}
            </div>
            <button onclick="(async()=>{await CartManager.removeItem(${item.id});CartManager.renderCartItems(document.getElementById('cart-items-container'));window.dispatchEvent(new Event('cart:updated'));})()"
              style="background:rgba(239,68,68,.08);border:1px solid rgba(239,68,68,.18);color:#f87171;
              padding:7px 11px;border-radius:9px;cursor:pointer;font-size:.8rem;flex-shrink:0;
              transition:background .2s;" onmouseover="this.style.background='rgba(239,68,68,.18)'"
              onmouseout="this.style.background='rgba(239,68,68,.08)'">✕</button>
          </div>
          <!-- Detail chips row -->
          <div style="display:flex;flex-wrap:wrap;gap:6px;padding:0 20px 14px;margin-left:62px;">
            <span style="display:inline-flex;align-items:center;gap:4px;padding:3px 9px;border-radius:6px;
              font-size:.72rem;background:rgba(255,255,255,.04);border:1px solid var(--border);color:var(--text-3);">
              ⚖️ ${weightLabel}
            </span>
            <span style="display:inline-flex;align-items:center;gap:4px;padding:3px 9px;border-radius:6px;
              font-size:.72rem;background:rgba(255,255,255,.04);border:1px solid var(--border);color:var(--text-3);">
              📦 Qty: ${qty}
            </span>
            ${dateStr ? `<span style="display:inline-flex;align-items:center;gap:4px;padding:3px 9px;border-radius:6px;font-size:.72rem;background:rgba(255,255,255,.04);border:1px solid var(--border);color:var(--text-3);">${dateStr}</span>` : ''}
            ${timeStr ? `<span style="display:inline-flex;align-items:center;gap:4px;padding:3px 9px;border-radius:6px;font-size:.72rem;background:rgba(255,255,255,.04);border:1px solid var(--border);color:var(--text-3);">${timeStr}</span>` : ''}
            ${addrStr ? `<span style="display:inline-flex;align-items:center;gap:4px;padding:3px 9px;border-radius:6px;font-size:.72rem;background:rgba(255,255,255,.04);border:1px solid var(--border);color:var(--text-3);">${addrStr}</span>` : ''}
          </div>
        </div>`;
    }).join('');
  }

  // ── Color RGB helpers for badge styling ──────────────────────────────────
  const _RGB = {
    Plastic:'16,185,129', Glass:'96,165,250', Paper:'163,230,53',
    Cardboard:'251,191,36', Metal:'6,182,212', 'E-Waste':'192,132,252',
    'Battery Waste':'248,113,113', 'Food Waste':'100,116,139',
  };
  function _colorRgb(cat) { return _RGB[cat] || '16,185,129'; }

  return {
    fetchCart, addItem, removeItem, clearCart,
    renderCartItems, updateCartBadge,
    get data() { return _cartData; },
  };
})();

window.CartManager = CartManager;
