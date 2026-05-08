/**
 * Trash2Cash — API Client (js/api.js)
 * Centralised fetch wrapper that attaches JWT auth headers and handles errors.
 * Usage: import { api } from './api.js'  OR  window.T2C_API
 */

const API_BASE = 'http://localhost:5000/api';

const api = {
  /** Return stored JWT token */
  _token() {
    return localStorage.getItem('t2c_token') || '';
  },

  /** Build headers with optional auth */
  _headers(extra = {}) {
    const h = { 'Content-Type': 'application/json', ...extra };
    const tok = this._token();
    if (tok) h['Authorization'] = `Bearer ${tok}`;
    return h;
  },

  /** Core request helper */
  async _request(method, path, body = null, isFormData = false) {
    const opts = { method, headers: {} };
    const tok = this._token();
    if (tok) opts.headers['Authorization'] = `Bearer ${tok}`;

    if (isFormData) {
      opts.body = body; // FormData — don't set Content-Type (browser adds boundary)
    } else if (body) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }

    try {
      const res  = await fetch(`${API_BASE}${path}`, opts);
      const data = await res.json().catch(() => ({}));

      if (res.status === 401) {
        // Token expired or missing — redirect to login
        localStorage.removeItem('t2c_token');
        localStorage.removeItem('t2c_user');
        if (!window.location.pathname.endsWith('login.html')) {
          window.location.href = 'login.html';
        }
        throw new Error(data.error || 'Authentication required');
      }

      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      return data;
    } catch (err) {
      if (err.message.includes('Failed to fetch') || err.message.includes('NetworkError')) {
        throw new Error('Cannot reach backend. Make sure Flask is running on localhost:5000');
      }
      throw err;
    }
  },

  get:    (path)             => api._request('GET',    path),
  post:   (path, body)       => api._request('POST',   path, body),
  patch:  (path, body)       => api._request('PATCH',  path, body),
  delete: (path)             => api._request('DELETE', path),
  upload: (path, formData)   => api._request('POST',   path, formData, true),
};

window.T2C_API = api;
