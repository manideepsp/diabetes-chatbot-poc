// Use a distinct constant to avoid collisions with app.js
const AUTH_API_BASE = (typeof window !== 'undefined' && window.API_BASE_URL) ? window.API_BASE_URL : '/api';

function saveUser(user) {
  localStorage.setItem('user_id', user.user_id);
}

function getUserId() {
  return localStorage.getItem('user_id');
}

async function signupSubmit(e) {
  e.preventDefault();
  const form = e.target;
  const payload = {
    username: form.username.value.trim(),
    password: form.password.value.trim(),
    name: form.name.value.trim() || null,
    dob: form.dob.value || null,
    gender: form.gender.value || null,
    place: form.place.value.trim() || null,
    industry: (form.industry ? form.industry.value : '').trim() || null,
  };
  const res = await fetch(`${AUTH_API_BASE}/auth/signup`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    return showAuthError(data.error || 'Signup failed');
  }
  saveUser(data);
  window.location.href = '/';
}

async function loginSubmit(e) {
  e.preventDefault();
  const form = e.target;
  const payload = {
    username: form.username.value.trim(),
    password: form.password.value.trim(),
  };
  const res = await fetch(`${AUTH_API_BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    return showAuthError(data.error || 'Login failed');
  }
  saveUser(data);
  window.location.href = '/';
}

function showAuthError(msg) {
  const el = document.getElementById('auth-error');
  if (el) {
    el.textContent = msg;
    el.style.display = 'block';
  } else {
    alert(msg);
  }
}

function logout() {
  localStorage.removeItem('user_id');
  window.location.href = '/login.html';
}
