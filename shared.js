/* shared.js — sidebar injection + toast + auth guard */

// ── Auth guard: redirect to signin if not logged in ──────────────
async function requireAuth() {
  try {
    const res  = await fetch('/api/me');
    const data = await res.json();
    if (!data.ok) { window.location.href = '/signin.html'; return null; }
    // populate welcome name
    document.querySelectorAll('.js-user-name').forEach(el => el.textContent = data.name);
    document.querySelectorAll('.js-user-initial').forEach(el => el.textContent = data.name.charAt(0).toUpperCase());
    return data;
  } catch {
    window.location.href = '/signin.html';
    return null;
  }
}

// ── Sidebar HTML ─────────────────────────────────────────────────
function buildSidebar(activePage) {
  const links = [
    { href: '/dashboard',    icon: 'fa-chart-line',    label: 'Dashboard'    },
    { href: '/customer.html',icon: 'fa-users',         label: 'Customers'    },
    { href: '/vehical.html', icon: 'fa-car',           label: 'Vehicles'     },
    { href: '/trans.html',   icon: 'fa-exchange-alt',  label: 'Transactions' },
    { href: '/payment.html', icon: 'fa-credit-card',   label: 'Payments'     },
    { href: '/dealer.html',  icon: 'fa-handshake',     label: 'Dealers'      },
    { href: '/staff.html',   icon: 'fa-user-tie',      label: 'Staff'        },
  ];

  const navHTML = links.map(l => `
    <a href="${l.href}" class="${l.label === activePage ? 'active' : ''}">
      <i class="fas ${l.icon}"></i> ${l.label}
    </a>`).join('');

  return `
    <div class="sidebar-logo">
      <div class="logo-icon"><i class="fas fa-car"></i></div>
      <div class="logo-text">AutoCenter <span>Vehicle Management</span></div>
    </div>
    <div class="nav-section">Main Menu</div>
    <nav class="nav-links">${navHTML}</nav>
    <div class="sidebar-footer">
      <a href="#"><i class="fas fa-user-circle"></i> <span class="js-user-name">Admin</span></a>
      <a href="/api/signout" class="logout"><i class="fas fa-sign-out-alt"></i> Sign Out</a>
    </div>`;
}

function injectSidebar(activePage) {
  const el = document.getElementById('sidebar');
  if (el) el.innerHTML = buildSidebar(activePage);
}

// ── Toast ─────────────────────────────────────────────────────────
function toast(msg, type = 'success') {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  const icons = { success: 'fa-check-circle', error: 'fa-times-circle', warning: 'fa-exclamation-triangle' };
  t.innerHTML = `<i class="fas ${icons[type] || 'fa-info-circle'}"></i> ${msg}`;
  container.appendChild(t);
  setTimeout(() => { t.style.opacity = '0'; t.style.transform = 'translateX(120%)'; t.style.transition = '.3s'; setTimeout(() => t.remove(), 300); }, 3000);
}

// ── Generic table loader ──────────────────────────────────────────
async function loadTable(apiUrl, tbodyId, rowFn) {
  try {
    const res  = await fetch(apiUrl);
    if (res.status === 401) { window.location.href = '/signin.html'; return; }
    const data = await res.json();
    const tbody = document.getElementById(tbodyId);
    if (!tbody) return;
    tbody.innerHTML = data.length
      ? data.map(rowFn).join('')
      : `<tr><td colspan="99" style="text-align:center;color:var(--text-muted);padding:32px">No records found</td></tr>`;
  } catch (err) {
    console.error(err);
  }
}

// ── Generic form submit ───────────────────────────────────────────
async function submitForm(apiUrl, formId, onSuccess) {
  const form = document.getElementById(formId);
  if (!form) return;
  form.addEventListener('submit', async function(e) {
    e.preventDefault();
    const inputs = form.querySelectorAll('input, select');
    const body   = {};
    inputs.forEach(i => { if (i.name) body[i.name] = i.value; });

    try {
      const res  = await fetch(apiUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const data = await res.json();
      if (data.ok) {
        toast('Saved successfully!', 'success');
        form.reset();
        if (onSuccess) onSuccess();
      } else {
        toast(data.msg || 'Error saving record.', 'error');
      }
    } catch {
      toast('Network error.', 'error');
    }
  });
}

// ── Delete helper ─────────────────────────────────────────────────
async function deleteRecord(apiUrl, onSuccess) {
  if (!confirm('Are you sure you want to delete this record?')) return;
  try {
    const res  = await fetch(apiUrl, { method: 'DELETE' });
    const data = await res.json();
    if (data.ok) { toast('Deleted successfully.', 'success'); if (onSuccess) onSuccess(); }
    else toast(data.msg || 'Delete failed.', 'error');
  } catch {
    toast('Network error.', 'error');
  }
}

// ── Tab switcher ──────────────────────────────────────────────────
function initTabs() {
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', function() {
      const target = this.dataset.tab;
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
      this.classList.add('active');
      const pane = document.getElementById(target);
      if (pane) pane.classList.add('active');
    });
  });
}

// ── Search filter ─────────────────────────────────────────────────
function initSearch(inputId, tbodyId) {
  const input = document.getElementById(inputId);
  if (!input) return;
  input.addEventListener('input', function() {
    const q = this.value.toLowerCase();
    document.querySelectorAll(`#${tbodyId} tr`).forEach(row => {
      row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  });
}
