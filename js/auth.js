/**
 * Trash2Cash — Auth Manager (js/auth.js)
 * Handles login, signup, logout, token storage, and navbar state.
 * Depends on: js/api.js (window.T2C_API)
 */

const Auth = (() => {
  const TOKEN_KEY = 't2c_token';
  const USER_KEY  = 't2c_user';
  const VTOKEN_KEY = 't2c_vendor_token';
  const VENDOR_KEY  = 't2c_vendor';

  // ── Storage helpers ────────────────────────────────────────────────────
  const getToken   = () => localStorage.getItem(TOKEN_KEY);
  const getUser    = () => JSON.parse(localStorage.getItem(USER_KEY) || 'null');
  const isLoggedIn = () => !!getToken();

  const getVendorToken = () => localStorage.getItem(VTOKEN_KEY);
  const getVendor      = () => JSON.parse(localStorage.getItem(VENDOR_KEY) || 'null');
  const isVendor       = () => !!getVendorToken();

  const _saveUser   = (token, user)     => {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  };
  const _saveVendor = (token, vendor) => {
    localStorage.setItem(VTOKEN_KEY, token);
    localStorage.setItem(VENDOR_KEY, JSON.stringify(vendor));
  };

  // ── Auth actions ────────────────────────────────────────────────────────
  async function signup(name, email, password) {
    const data = await window.T2C_API.post('/signup', { name, email, password });
    _saveUser(data.token, data.user);
    return data;
  }

  async function login(email, password) {
    const data = await window.T2C_API.post('/login', { email, password });
    _saveUser(data.token, data.user);
    return data;
  }

  async function vendorLogin(email, password) {
    const data = await window.T2C_API.post('/vendor/login', { email, password });
    _saveVendor(data.token, data.vendor);
    return data;
  }

  function logout() {
    [TOKEN_KEY, USER_KEY, VTOKEN_KEY, VENDOR_KEY].forEach(k => localStorage.removeItem(k));
    window.location.href = 'login.html';
  }

  // ── Navbar injection ────────────────────────────────────────────────────
  function updateNavbar() {
    const actions = document.querySelector('.navbar-actions');
    if (!actions) return;

    if (isLoggedIn()) {
      const user = getUser();
      actions.innerHTML = `
        <span style="color:var(--text-2);font-size:0.85rem;margin-right:8px;">
          Hi, ${user?.name?.split(' ')[0] || 'User'}
        </span>
        <a href="cart.html" class="btn btn-ghost" style="padding:8px 16px;font-size:0.85rem;margin-right:4px;">
          🛒 Cart
        </a>
        <a href="dashboard.html" class="btn btn-ghost" style="padding:8px 16px;font-size:0.85rem;margin-right:4px;">
          📊 Dashboard
        </a>
        <button onclick="window.Auth.logout()" class="btn btn-ghost"
          style="padding:8px 16px;font-size:0.85rem;background:rgba(239,68,68,0.1);border-color:rgba(239,68,68,0.3);color:#f87171;">
          Logout
        </button>`;
    } else {
      actions.innerHTML = `
        <a href="login.html" class="btn btn-ghost" style="padding:10px 20px;font-size:0.88rem;margin-right:8px;">Login</a>
        <a href="login.html?mode=signup" class="btn btn-primary" style="padding:10px 22px;font-size:0.88rem;">🚀 Get Started</a>`;
    }
  }

  // ── Guard: redirect to login if not authenticated ─────────────────────
  function requireLogin(redirectAfter) {
    if (!isLoggedIn()) {
      const dest = redirectAfter || window.location.href;
      window.location.href = `login.html?next=${encodeURIComponent(dest)}`;
      return false;
    }
    return true;
  }

  function requireVendor() {
    if (!isVendor()) {
      window.location.href = 'login.html?mode=vendor';
      return false;
    }
    return true;
  }

  // Auto-update navbar on script load
  document.addEventListener('DOMContentLoaded', updateNavbar);

  return {
    signup, login, vendorLogin, logout,
    isLoggedIn, isVendor,
    getUser, getToken, getVendor, getVendorToken,
    updateNavbar, requireLogin, requireVendor
  };
})();

window.Auth = Auth;
