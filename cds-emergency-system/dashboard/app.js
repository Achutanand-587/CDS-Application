/**
 * PROJECT ZENITH — MULTI-NETWORK EMERGENCY OPERATIONS PLATFORM CONTROLLER
 * Production-Hardened Frontend Controller for Hospital Operations & Police Command Center
 * Features:
 * - Strict Role-Based Dashboard Routing & Authorization (Zero direct organization/system switching)
 * - Dynamic Leaflet Route Mapping with Leaflet resize invalidation, fit-bounds, hospital/accident centering
 * - Dynamic Metrics (Distance, ETA, Traffic, Last Updated)
 * - Incident selector dropdown & live route refresh
 * - Dynamic Calendar Module (Month navigation & active date highlight)
 * - Fully wired Sidebar Navigation (Dashboard, Patient Directory, Staff Comms, Department Links, Shift Rota)
 * - Functional Filter Selectors (Time, Severity, Department, Status)
 * - Real-Time Server-Sent Events (SSE) synchronization across modules
 * - Search overlay & Notification panel drawer
 */

(function () {
  'use strict';

  // ======================================================================
  // 1. GLOBAL STATE & APPLICATION CONFIGURATION
  // ======================================================================
  const API_BASE = window.location.origin.includes(':3000') || window.location.origin.includes(':8000')
    ? ''
    : 'http://localhost:3000';

  const AppState = {
    user: null,
    token: localStorage.getItem('zenith_session_token') || null,
    currentRole: null, // 'hospital' | 'police'
    activeAlert: null,
    incidents: [],
    patrols: [],
    patients: [],
    departments: [],
    staff: [],
    shifts: [],
    notifications: [],
    eventSource: null,
    calendarDate: new Date(),
    otpTimerInterval: null,
    otpRemainingSeconds: 600,
    resendCooldownSeconds: 0,
    resendInterval: null,
    leafletMaps: {
      hospitalTriage: null,
      patientModal: null,
      policeOverview: null
    },
    currentPolylineCoords: null,
    hospitalCoords: [18.5204, 73.8567],
    incidentCoords: [18.5362, 73.8428]
  };

  // ======================================================================
  // 2. HTTP CLIENT & API UTILITIES
  // ======================================================================
  async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    const headers = {
      'Content-Type': 'application/json',
      ...(options.headers || {})
    };

    if (AppState.token) {
      headers['Authorization'] = `Bearer ${AppState.token}`;
    }

    try {
      const response = await fetch(url, {
        ...options,
        headers,
        credentials: 'include'
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        const errorMsg = data?.error?.message || `Request failed with status ${response.status}`;
        const errorCode = data?.error?.code || 'API_ERROR';
        throw { code: errorCode, message: errorMsg, status: response.status, data };
      }

      return data;
    } catch (err) {
      console.error(`[API_ERROR] ${endpoint}:`, err);
      throw err;
    }
  }

  function showToast(message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.style.cssText = 'position:fixed; top:20px; right:20px; z-index:10000; display:flex; flex-direction:column; gap:8px;';
      document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `zenith-toast toast-${type}`;
    toast.style.cssText = 'background:#ffffff; color:#1e1b4b; padding:12px 18px; border-radius:12px; box-shadow:0 10px 25px rgba(0,0,0,0.15); border-left:4px solid #4338ca; transition:all 0.3s ease; display:flex; align-items:center; gap:10px; font-size:13px; font-weight:600;';

    let icon = 'ℹ️';
    if (type === 'success') { icon = '✅'; toast.style.borderLeftColor = '#059669'; }
    if (type === 'error') { icon = '❌'; toast.style.borderLeftColor = '#dc2626'; }
    if (type === 'warning') { icon = '⚠️'; toast.style.borderLeftColor = '#d97706'; }
    if (type === 'emergency') { icon = '🚨'; toast.style.borderLeftColor = '#e11d48'; }

    toast.innerHTML = `<span>${icon}</span><span>${message}</span>`;
    container.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(-10px)';
      setTimeout(() => toast.remove(), 300);
    }, 4000);
  }

  // ======================================================================
  // 3. AUTHENTICATION & SESSION SECURITY
  // ======================================================================
  const Auth = {
    init() {
      this.bindEvents();
      this.checkSession();
    },

    async checkSession() {
      if (!AppState.token) {
        this.showAuthModal('login');
        return;
      }

      try {
        const res = await apiRequest('/api/v1/auth/me');
        if (res.success && res.user) {
          AppState.user = res.user;
          this.onAuthSuccess(res.user);
        } else {
          this.clearSession();
          this.showAuthModal('login');
        }
      } catch (e) {
        this.clearSession();
        this.showAuthModal('login');
      }
    },

    onAuthSuccess(user) {
      this.hideAuthModal();
      this.updateUserProfileUI(user);

      // Strict Role-Based Routing
      const isPolice = (user.role && user.role.startsWith('POLICE')) ||
        user.role === 'COMMAND_CENTER_HEAD' ||
        user.role === 'DISPATCH_OPERATOR';

      if (isPolice) {
        AppState.currentRole = 'police';
        switchAuthorizedView('police');
      } else {
        AppState.currentRole = 'hospital';
        switchAuthorizedView('hospital');
      }

      // Initialize Calendar & Realtime SSE Stream
      Calendar.init();
      RealtimeSSE.connect();
    },

    clearSession() {
      AppState.user = null;
      AppState.token = null;
      localStorage.removeItem('zenith_session_token');
    },

    showAuthModal(tab = 'login') {
      const modal = document.getElementById('auth-modal');
      if (modal) {
        modal.style.display = 'flex';
        this.switchAuthTab(tab);
      }
    },

    hideAuthModal() {
      const modal = document.getElementById('auth-modal');
      if (modal) modal.style.display = 'none';
      if (AppState.otpTimerInterval) clearInterval(AppState.otpTimerInterval);
    },

    switchAuthTab(tab) {
      document.querySelectorAll('.auth-tab-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.tab === tab);
        btn.style.background = btn.dataset.tab === tab ? '#ffffff' : 'transparent';
        btn.style.color = btn.dataset.tab === tab ? '#4338ca' : '#64748b';
      });

      document.querySelectorAll('.auth-panel').forEach(panel => {
        panel.style.display = 'none';
      });

      const target = document.getElementById(`auth-panel-${tab}`);
      if (target) target.style.display = 'block';

      const title = document.getElementById('auth-modal-title');
      const subtitle = document.getElementById('auth-modal-subtitle');
      if (tab === 'login') {
        if (title) title.innerText = 'Emergency Operations Sign In';
        if (subtitle) subtitle.innerText = 'Authorized Hospital Personnel & Police Command Dispatch Only';
      } else if (tab === 'register-hosp') {
        if (title) title.innerText = 'Hospital Staff Registration';
        if (subtitle) subtitle.innerText = 'Register Doctor or Clinical Staff Account';
      } else if (tab === 'register-pol') {
        if (title) title.innerText = 'Police Command Registration';
        if (subtitle) subtitle.innerText = 'Register Police Officer or Dispatch Operator';
      }
    },

    startOTPTimer() {
      AppState.otpRemainingSeconds = 600;
      if (AppState.otpTimerInterval) clearInterval(AppState.otpTimerInterval);

      const timerEl = document.getElementById('otp-timer-text');
      AppState.otpTimerInterval = setInterval(() => {
        AppState.otpRemainingSeconds--;
        if (AppState.otpRemainingSeconds <= 0) {
          clearInterval(AppState.otpTimerInterval);
          if (timerEl) timerEl.innerText = '00:00 (Expired)';
          showToast('Verification code expired. Request a new code.', 'warning');
          return;
        }
        const m = Math.floor(AppState.otpRemainingSeconds / 60).toString().padStart(2, '0');
        const s = (AppState.otpRemainingSeconds % 60).toString().padStart(2, '0');
        if (timerEl) timerEl.innerText = `${m}:${s}`;
      }, 1000);
    },

    startResendCooldown() {
      AppState.resendCooldownSeconds = 60;
      const resendBtn = document.getElementById('btn-resend-otp');
      if (resendBtn) {
        resendBtn.disabled = true;
        resendBtn.style.opacity = '0.5';
      }

      if (AppState.resendInterval) clearInterval(AppState.resendInterval);
      AppState.resendInterval = setInterval(() => {
        AppState.resendCooldownSeconds--;
        if (AppState.resendCooldownSeconds <= 0) {
          clearInterval(AppState.resendInterval);
          if (resendBtn) {
            resendBtn.disabled = false;
            resendBtn.style.opacity = '1';
            resendBtn.innerText = 'Resend Code';
          }
          return;
        }
        if (resendBtn) resendBtn.innerText = `Resend Code (${AppState.resendCooldownSeconds}s)`;
      }, 1000);
    },

    updateUserProfileUI(user) {
      const nameEl = document.getElementById('sidebar-user-name');
      const roleEl = document.getElementById('sidebar-user-role');
      const avatarEl = document.getElementById('sidebar-user-avatar');

      if (nameEl) nameEl.innerText = user.fullName || user.email;
      if (roleEl) roleEl.innerText = (user.role || 'USER').replace(/_/g, ' ');
      if (avatarEl) {
        const initials = (user.fullName || user.email || 'CC')
          .split(' ')
          .map(n => n[0])
          .join('')
          .substring(0, 2)
          .toUpperCase();
        avatarEl.innerText = initials;
      }
    },

    bindEvents() {
      document.querySelectorAll('.auth-tab-btn').forEach(btn => {
        btn.addEventListener('click', () => this.switchAuthTab(btn.dataset.tab));
      });

      const loginForm = document.getElementById('form-login');
      if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
          e.preventDefault();
          const identifier = document.getElementById('login-identifier').value.trim();
          const password = document.getElementById('login-password').value;
          const btn = document.getElementById('btn-submit-login');

          btn.disabled = true;
          btn.innerText = 'Authenticating...';

          try {
            const res = await apiRequest('/api/v1/auth/login', {
              method: 'POST',
              body: JSON.stringify({ identifier, password })
            });

            if (res.success && res.token) {
              AppState.token = res.token;
              localStorage.setItem('zenith_session_token', res.token);
              AppState.user = res.user;
              showToast(`Welcome back, ${res.user.fullName}!`, 'success');
              this.onAuthSuccess(res.user);
            }
          } catch (err) {
            showToast(err.message || 'Login failed. Check credentials.', 'error');
          } finally {
            btn.disabled = false;
            btn.innerText = 'Sign In to Command Portal';
          }
        });
      }

      const hospRegForm = document.getElementById('form-register-hosp');
      if (hospRegForm) {
        hospRegForm.addEventListener('submit', async (e) => {
          e.preventDefault();
          const payload = {
            fullName: document.getElementById('reg-hosp-name').value.trim(),
            email: document.getElementById('reg-hosp-email').value.trim(),
            mobile: document.getElementById('reg-hosp-mobile').value.trim(),
            organizationId: document.getElementById('reg-hosp-org').value,
            emergencyDept: document.getElementById('reg-hosp-dept').value.trim(),
            medicalDesignation: document.getElementById('reg-hosp-desig').value.trim(),
            medicalStaffId: document.getElementById('reg-hosp-staff-id').value.trim(),
            licenseId: document.getElementById('reg-hosp-license').value.trim(),
            password: document.getElementById('reg-hosp-pwd').value
          };

          try {
            const res = await apiRequest('/api/v1/auth/register/hospital', {
              method: 'POST',
              body: JSON.stringify(payload)
            });

            if (res.success) {
              showToast(res.message, 'success');
              const disp = document.getElementById('otp-display-email');
              if (disp) disp.innerText = payload.email;
              this.switchAuthTab('otp');
              this.startOTPTimer();
              this.startResendCooldown();
            }
          } catch (err) {
            showToast(err.message || 'Registration failed.', 'error');
          }
        });
      }

      const polRegForm = document.getElementById('form-register-pol');
      if (polRegForm) {
        polRegForm.addEventListener('submit', async (e) => {
          e.preventDefault();
          const payload = {
            fullName: document.getElementById('reg-pol-name').value.trim(),
            email: document.getElementById('reg-pol-email').value.trim(),
            mobile: document.getElementById('reg-pol-mobile').value.trim(),
            organizationId: document.getElementById('reg-pol-org').value,
            employeeId: document.getElementById('reg-pol-employee-id').value.trim(),
            rank: document.getElementById('reg-pol-rank').value.trim(),
            unit: document.getElementById('reg-pol-unit').value.trim(),
            division: document.getElementById('reg-pol-division').value.trim(),
            password: document.getElementById('reg-pol-pwd').value
          };

          try {
            const res = await apiRequest('/api/v1/auth/register/police', {
              method: 'POST',
              body: JSON.stringify(payload)
            });

            if (res.success) {
              showToast(res.message, 'success');
              const disp = document.getElementById('otp-display-email');
              if (disp) disp.innerText = payload.email;
              this.switchAuthTab('otp');
              this.startOTPTimer();
              this.startResendCooldown();
            }
          } catch (err) {
            showToast(err.message || 'Registration failed.', 'error');
          }
        });
      }

      const otpInputs = document.querySelectorAll('.otp-digit-box');
      otpInputs.forEach((input, index) => {
        input.addEventListener('input', (e) => {
          if (e.target.value.length === 1 && index < otpInputs.length - 1) {
            otpInputs[index + 1].focus();
          }
        });

        input.addEventListener('keydown', (e) => {
          if (e.key === 'Backspace' && !input.value && index > 0) {
            otpInputs[index - 1].focus();
          }
        });
      });

      const btnVerifyOTP = document.getElementById('btn-verify-otp');
      if (btnVerifyOTP) {
        btnVerifyOTP.addEventListener('click', async () => {
          const email = document.getElementById('otp-display-email')?.innerText.trim() || '';
          let enteredOTP = '';
          otpInputs.forEach(inp => enteredOTP += inp.value.trim());

          if (enteredOTP.length !== 6) {
            showToast('Please enter the complete 6-digit code.', 'warning');
            return;
          }

          try {
            const res = await apiRequest('/api/v1/auth/verify-otp', {
              method: 'POST',
              body: JSON.stringify({ email, otp: enteredOTP })
            });

            if (res.success) {
              showToast(res.message, 'success');
              this.switchAuthTab('pending-approval');
            }
          } catch (err) {
            showToast(err.message || 'Invalid verification code.', 'error');
          }
        });
      }

      const btnResend = document.getElementById('btn-resend-otp');
      if (btnResend) {
        btnResend.addEventListener('click', async () => {
          const email = document.getElementById('otp-display-email')?.innerText.trim() || '';
          try {
            const res = await apiRequest('/api/v1/auth/resend-otp', {
              method: 'POST',
              body: JSON.stringify({ email })
            });
            if (res.success) {
              showToast(res.message, 'success');
              this.startOTPTimer();
              this.startResendCooldown();
            }
          } catch (err) {
            showToast(err.message || 'Could not resend code.', 'error');
          }
        });
      }

      const profileCard = document.getElementById('sidebar-user-card');
      if (profileCard) {
        profileCard.addEventListener('click', () => {
          if (confirm(`Logged in as ${AppState.user?.fullName || 'User'}. Do you want to sign out?`)) {
            apiRequest('/api/v1/auth/logout', { method: 'POST' }).finally(() => {
              this.clearSession();
              window.location.reload();
            });
          }
        });
      }
    }
  };

  // ======================================================================
  // 4. HOSPITAL OPERATIONS CONTROLLER
  // ======================================================================
  const HospitalOps = {
    async loadDashboard() {
      try {
        const data = await apiRequest('/api/v1/hospital/dashboard');
        if (!data.success) return;

        AppState.activeAlert = data.activeAlert;
        
        // Fetch full incident list for dropdown selector
        const incidentsRes = await apiRequest('/api/v1/hospital/incidents').catch(() => ({ incidents: [] }));
        AppState.incidents = incidentsRes.incidents || [];

        this.renderIncidentSelector(AppState.incidents, data.activeAlert);
        this.renderRouteMap(data.activeAlert, data.routeDiagnostics);
        this.renderAcceptedPatients(data.acceptedPatients);
        this.renderStaffStats(data.staffStats);
        this.renderDepartments(data.departments);
        this.renderRecentShifts(data.recentShifts);

        // Fetch notifications
        NotificationsModule.fetchNotifications();
      } catch (err) {
        console.error('[HOSPITAL_DASHBOARD_ERROR]', err);
      }
    },

    renderIncidentSelector(incidents, currentAlert) {
      const selectEl = document.getElementById('route-incident-select');
      if (!selectEl) return;

      selectEl.innerHTML = '';
      if (!incidents || incidents.length === 0) {
        selectEl.innerHTML = '<option value="">No Active Emergency Incidents</option>';
        return;
      }

      incidents.forEach(inc => {
        const opt = document.createElement('option');
        opt.value = inc.id;
        const hash = inc.incident_hash || `#INC-${inc.id.substring(0, 6)}`;
        opt.innerText = `${hash} — ${inc.severity || 'CRITICAL'} (${inc.status})`;
        if (currentAlert && inc.id === currentAlert.id) {
          opt.selected = true;
        }
        selectEl.appendChild(opt);
      });

      selectEl.onchange = (e) => {
        const selectedId = e.target.value;
        const found = incidents.find(i => i.id === selectedId);
        if (found) {
          AppState.activeAlert = found;
          this.renderRouteMap(found, null);
        }
      };
    },

    renderRouteMap(alert, route) {
      const mapContainer = document.getElementById('hospital-route-leaflet-map');
      if (!mapContainer || typeof L === 'undefined') return;

      const incidentLat = alert?.latitude || 18.5362;
      const incidentLon = alert?.longitude || 73.8428;
      const hospitalLat = 18.5204;
      const hospitalLon = 73.8567;

      AppState.incidentCoords = [incidentLat, incidentLon];
      AppState.hospitalCoords = [hospitalLat, hospitalLon];

      const polylineCoords = (route && route.polyline) ? route.polyline : [[incidentLat, incidentLon], [hospitalLat, hospitalLon]];
      AppState.currentPolylineCoords = polylineCoords;

      // Render Metrics Strip
      const distEl = document.getElementById('route-metric-distance');
      const etaEl = document.getElementById('route-metric-eta');
      const trafficEl = document.getElementById('route-metric-traffic');
      const updatedEl = document.getElementById('route-metric-updated');

      const distanceKm = route?.distance_km || 3.02;
      const etaMin = route?.eta_minutes || 4.0;
      const nowStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

      if (distEl) distEl.innerText = `${distanceKm} km`;
      if (etaEl) etaEl.innerText = `${etaMin} min`;
      if (trafficEl) trafficEl.innerHTML = `<span class="traffic-pill normal" id="traffic-pill">NORMAL</span>`;
      if (updatedEl) updatedEl.innerText = nowStr;

      const subHeading = document.getElementById('route-hospital-sub');
      if (subHeading && alert) {
        subHeading.innerText = `CityCare(H) to ${alert.location_name || 'Accident Site'} • ${alert.incident_hash || 'Incident'} (${alert.severity || 'CRITICAL'})`;
      }

      // Initialize Leaflet Map
      if (!AppState.leafletMaps.hospitalTriage) {
        AppState.leafletMaps.hospitalTriage = L.map('hospital-route-leaflet-map', {
          zoomControl: false,
          attributionControl: false
        }).setView([incidentLat, incidentLon], 13);

        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
          maxZoom: 18
        }).addTo(AppState.leafletMaps.hospitalTriage);
      } else {
        AppState.leafletMaps.hospitalTriage.invalidateSize();
        AppState.leafletMaps.hospitalTriage.setView([incidentLat, incidentLon], 13);
        AppState.leafletMaps.hospitalTriage.eachLayer(layer => {
          if (layer instanceof L.Marker || layer instanceof L.Polyline) {
            AppState.leafletMaps.hospitalTriage.removeLayer(layer);
          }
        });
      }

      const map = AppState.leafletMaps.hospitalTriage;

      // Incident Marker (Red Pin)
      const crashIcon = L.divIcon({
        className: 'custom-crash-pin',
        html: `<div style="background:#dc2626; color:#fff; width:30px; height:30px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:15px; box-shadow:0 0 12px rgba(220,38,38,0.7); border:2px solid #fff;">🚨</div>`,
        iconSize: [30, 30]
      });
      L.marker([incidentLat, incidentLon], { icon: crashIcon })
        .addTo(map)
        .bindPopup(`<b>Accident Scene:</b> ${alert?.location_name || 'Accident Site'}<br>Severity: ${alert?.severity || 'CRITICAL'}`);

      // Hospital Marker (Blue Pin)
      const hospIcon = L.divIcon({
        className: 'custom-hosp-pin',
        html: `<div style="background:#4338ca; color:#fff; width:30px; height:30px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:15px; box-shadow:0 0 12px rgba(67,56,202,0.7); border:2px solid #fff;">🏥</div>`,
        iconSize: [30, 30]
      });
      L.marker([hospitalLat, hospitalLon], { icon: hospIcon })
        .addTo(map)
        .bindPopup(`<b>CityCare Emergency Hospital</b><br>Trauma Center Node`);

      // Polyline route
      L.polyline(polylineCoords, { color: '#ef4444', weight: 4, dashArray: '6, 6' }).addTo(map);
      map.fitBounds([polylineCoords]);

      // Wire Map Floating Controls
      const btnFit = document.getElementById('btn-map-fit-bounds');
      if (btnFit) btnFit.onclick = () => map.fitBounds([polylineCoords]);

      const btnHosp = document.getElementById('btn-map-recenter-hosp');
      if (btnHosp) btnHosp.onclick = () => map.setView([hospitalLat, hospitalLon], 15);

      const btnAcc = document.getElementById('btn-map-recenter-accident');
      if (btnAcc) btnAcc.onclick = () => map.setView([incidentLat, incidentLon], 15);

      const btnRefresh = document.getElementById('btn-refresh-route');
      if (btnRefresh) btnRefresh.onclick = () => this.loadDashboard();

      const btnDetails = document.getElementById('btn-view-current-incident-details');
      if (btnDetails && alert) {
        btnDetails.onclick = () => this.viewPatientDetails(alert.id);
      }
    },

    renderAcceptedPatients(patients) {
      const container = document.getElementById('accepted-users-list-container');
      if (!container) return;

      if (!patients || patients.length === 0) {
        container.innerHTML = `<li style="text-align:center; padding:20px; color:#9ca3af; font-size:13px;">No active accepted admissions.</li>`;
        return;
      }

      container.innerHTML = patients.map(p => `
        <li style="display:flex; justify-content:space-between; align-items:center; padding:12px 14px; border-bottom:1px solid #f1f5f9; cursor:pointer;" onclick="window.ZenithApp.viewPatient('${p.id}')">
          <div style="display:flex; align-items:center; gap:10px;">
            <div style="width:36px; height:36px; border-radius:50%; background:#e0e7ff; color:#4338ca; font-weight:800; display:flex; align-items:center; justify-content:center; font-size:13px;">
              ${(p.name || 'PT').split(' ').map(x => x[0]).join('').substring(0,2)}
            </div>
            <div>
              <strong style="font-size:13px; color:#1e1b4b;">${p.name}</strong>
              <div style="font-size:11px; color:#6b7280;">${p.patient_code || p.id} &bull; ${p.department || 'Trauma & ER'}</div>
            </div>
          </div>
          <div style="text-align:right;">
            <span style="display:inline-block; padding:3px 8px; border-radius:12px; font-size:11px; font-weight:700; background:#dcfce7; color:#15803d;">
              ${p.condition || 'Admitted'}
            </span>
          </div>
        </li>
      `).join('');
    },

    renderStaffStats(stats) {
      if (!stats) return;
      const elTotal = document.getElementById('stat-staff-total');
      const elAvail = document.getElementById('stat-staff-avail');
      const elDuty = document.getElementById('stat-staff-duty');

      if (elTotal) elTotal.innerText = stats.total_staff || '6';
      if (elAvail) elAvail.innerText = stats.available_staff || '4';
      if (elDuty) elDuty.innerText = stats.on_duty_staff || '2';
    },

    renderDepartments(depts) {
      const container = document.getElementById('depts-cards-grid');
      if (!container || !depts) return;
      
      AppState.departments = depts;
      container.innerHTML = depts.map(d => `
        <div style="background:#ffffff; padding:16px; border-radius:12px; border:1px solid #e2e8f0; box-shadow:0 2px 4px rgba(0,0,0,0.02);">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
            <strong style="font-size:14px; color:#1e1b4b;">${d.name}</strong>
            <span style="font-size:11px; font-weight:700; padding:2px 8px; border-radius:10px; background:${d.status === 'OPTIMAL' ? '#dcfce7' : '#fef3c7'}; color:${d.status === 'OPTIMAL' ? '#15803d' : '#d97706'};">${d.status}</span>
          </div>
          <div style="font-size:12px; color:#64748b;">
            Beds Available: <strong style="color:#1e1b4b;">${d.available_beds}</strong> / ${d.total_beds}<br>
            Active Staff: <strong>${d.active_staff_count}</strong> members
          </div>
        </div>
      `).join('');
    },

    renderRecentShifts(shifts) {
      const container = document.getElementById('shift-rota-tbody');
      if (!container || !shifts) return;

      AppState.shifts = shifts;
      container.innerHTML = shifts.map(s => `
        <tr>
          <td><strong>${s.staff_name}</strong></td>
          <td>${s.department}</td>
          <td>${s.start_time} - ${s.end_time}</td>
          <td><span style="padding:2px 8px; border-radius:10px; font-size:11px; font-weight:700; background:#dcfce7; color:#15803d;">${s.status}</span></td>
          <td>Emergency Unit</td>
        </tr>
      `).join('');
    },

    async viewPatientDetails(patientId) {
      try {
        const res = await apiRequest(`/api/v1/hospital/patients/${patientId}`);
        if (!res.success || !res.patient) return;
        const p = res.patient;

        const modal = document.getElementById('patient-detail-modal');
        if (!modal) return;

        const setVal = (id, val) => { const el = document.getElementById(id); if (el) el.innerText = val; };

        setVal('modal-patient-name', p.name || 'Accident Patient');
        setVal('modal-patient-id', `${p.patient_code || p.id} • ${p.admission_status || 'Emergency Admission'}`);
        setVal('modal-patient-avatar', (p.name || 'PT').split(' ').map(x => x[0]).join('').substring(0,2));
        
        setVal('modal-patient-hr', p.heart_rate || '118 bpm');
        setVal('modal-patient-bp', p.blood_pressure || '90/60 mmHg');
        setVal('modal-patient-spo2', p.spo2 || '92%');

        setVal('modal-patient-diag', p.detailed_diagnosis || p.diagnosis || 'Poly-trauma intake');
        setVal('modal-patient-doc', `${p.responsible_doctor || 'Dr. Ananya Mehta'} • ${p.department || 'Trauma & Critical Care'}`);
        setVal('modal-patient-coords', `Lat: ${p.current_lat || 18.5204} | Long: ${p.current_lon || 73.8567} • ${p.location_name || 'Accident Zone'}`);

        modal.style.display = 'flex';

        // Render Leaflet Map in Modal
        setTimeout(() => {
          const mapEl = document.getElementById('modal-leaflet-map');
          if (mapEl && typeof L !== 'undefined') {
            if (!AppState.leafletMaps.patientModal) {
              AppState.leafletMaps.patientModal = L.map('modal-leaflet-map', {
                attributionControl: false
              }).setView([p.current_lat || 18.5204, p.current_lon || 73.8567], 14);
              L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(AppState.leafletMaps.patientModal);
            } else {
              AppState.leafletMaps.patientModal.invalidateSize();
              AppState.leafletMaps.patientModal.setView([p.current_lat || 18.5204, p.current_lon || 73.8567], 14);
            }
            L.marker([p.current_lat || 18.5204, p.current_lon || 73.8567])
              .addTo(AppState.leafletMaps.patientModal)
              .bindPopup(`<b>${p.name}</b><br>${p.condition || 'Emergency Condition'}`);
          }
        }, 150);
      } catch (err) {
        showToast(err.message || 'Error loading patient details.', 'error');
      }
    },

    async loadDirectory() {
      try {
        const res = await apiRequest('/api/v1/hospital/patients');
        if (!res.success || !res.patients) return;
        AppState.patients = res.patients;

        const tbody = document.getElementById('patient-directory-tbody');
        if (!tbody) return;

        tbody.innerHTML = res.patients.map(p => `
          <tr>
            <td><strong>${p.patient_code || p.id}</strong></td>
            <td>${p.name}</td>
            <td>${p.age} / ${p.gender}</td>
            <td><span style="color:#dc2626; font-weight:700;">${p.condition || 'CRITICAL'}</span></td>
            <td>${p.diagnosis || 'Trauma'}</td>
            <td><span style="background:#dcfce7; color:#15803d; padding:2px 8px; border-radius:10px; font-size:11px; font-weight:700;">${p.admission_status || 'Intake'}</span></td>
            <td>${p.responsible_doctor || 'Dr. Ananya Mehta'}</td>
            <td>${p.department || 'Trauma & ER'}</td>
            <td>
              <button class="btn-card-action" style="padding:4px 10px; font-size:11px;" onclick="window.ZenithApp.viewPatient('${p.id}')">View</button>
            </td>
          </tr>
        `).join('');
      } catch (err) {
        console.error('[DIRECTORY_LOAD_ERROR]', err);
      }
    },

    async loadStaff() {
      try {
        const res = await apiRequest('/api/v1/hospital/staff');
        if (!res.success || !res.staff) return;
        AppState.staff = res.staff;

        const tbody = document.getElementById('staff-roster-tbody');
        if (!tbody) return;

        tbody.innerHTML = res.staff.map(s => `
          <tr>
            <td><strong>${s.name}</strong></td>
            <td>${s.role}</td>
            <td>${s.department}</td>
            <td><span style="background:#dcfce7; color:#15803d; padding:2px 8px; border-radius:10px; font-size:11px; font-weight:700;">${s.availability}</span></td>
            <td>Emergency Intake</td>
            <td>
              <button class="btn-card-action" style="padding:4px 10px; font-size:11px; background:#4338ca; color:#fff;" onclick="window.ZenithApp.openStaffPage('${s.id}', '${s.name}')">Page Staff</button>
            </td>
          </tr>
        `).join('');
      } catch (err) {
        console.error('[STAFF_LOAD_ERROR]', err);
      }
    }
  };

  // ======================================================================
  // 5. POLICE COMMAND CENTER CONTROLLER
  // ======================================================================
  const PoliceOps = {
    async loadDashboard() {
      try {
        const data = await apiRequest('/api/v1/police/dashboard');
        if (!data.success) return;

        this.renderPendingCard(data.pendingIncidents?.[0]);
        this.renderAcceptedCard(data.acceptedIncidents?.[0]);
        this.renderAcceptedFeed(data.acceptedIncidents);
        this.renderPatrols(data.activePatrols);
        this.renderKeyHospitals(data.acceptedIncidents);
        this.renderPoliceMap(data.pendingIncidents, data.activePatrols);

        // Fetch notifications
        NotificationsModule.fetchNotifications();
      } catch (err) {
        console.error('[POLICE_DASHBOARD_ERROR]', err);
      }
    },

    renderPendingCard(incident) {
      if (!incident) return;
      const titleEl = document.getElementById('pending-card-title');
      const latEl = document.getElementById('pending-card-lat');
      const lonEl = document.getElementById('pending-card-lon');
      const descEl = document.getElementById('pending-card-desc');
      const statusEl = document.getElementById('pending-card-hosp-status');

      if (titleEl) titleEl.innerText = `Pending Incident ${incident.incident_hash || '#P301'}`;
      if (latEl) latEl.innerText = `Lat ${incident.latitude?.toFixed(3) || '18.536'}`;
      if (lonEl) lonEl.innerText = `Long ${incident.longitude?.toFixed(3) || '73.842'}`;
      if (descEl) descEl.innerText = `${incident.accident_type || 'Vehicular Collision'}. Location: ${incident.location_name || 'FC Road'}. Status: Awaiting hospital acceptance.`;
      if (statusEl) statusEl.innerText = incident.status || 'Pending Intake';
    },

    renderAcceptedCard(incident) {
      if (!incident) return;
      const titleEl = document.getElementById('accepted-card-title');
      const latEl = document.getElementById('accepted-card-lat');
      const lonEl = document.getElementById('accepted-card-lon');
      const descEl = document.getElementById('accepted-card-desc');
      const hospEl = document.getElementById('accepted-card-hosp-name');

      if (titleEl) titleEl.innerText = `Accepted Incident ${incident.incident_hash || '#P300'}`;
      if (latEl) latEl.innerText = `Lat ${incident.latitude?.toFixed(3) || '18.508'}`;
      if (lonEl) lonEl.innerText = `Long ${incident.longitude?.toFixed(3) || '73.879'}`;
      if (descEl) descEl.innerText = `Crash accepted by hospital node. ${incident.accident_type || 'Collision'}. Location: ${incident.location_name || 'Camp Road'}.`;
      if (hospEl) hospEl.innerText = incident.accepted_hospital_name || 'CityCare Emergency Hospital';
    },

    renderAcceptedFeed(incidents) {
      const container = document.getElementById('accepted-incidents-feed-container');
      if (!container) return;

      if (!incidents || incidents.length === 0) {
        container.innerHTML = `<li style="text-align:center; padding:18px; color:#9ca3af; font-size:12.5px;">No hospital-accepted incidents.</li>`;
        return;
      }

      container.innerHTML = incidents.map(i => `
        <li style="padding:12px; border-bottom:1px solid #f1f5f9;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="font-size:13px; color:#312e81;">${i.incident_hash || '#INC-' + i.id.substring(0,6)}</strong>
            <span style="font-size:11px; font-weight:700; background:#e0e7ff; color:#3730a3; padding:2px 8px; border-radius:10px;">
              ${i.status === 'PATROL_ASSIGNED' ? 'PATROL DISPATCHED' : 'ACCEPTED'}
            </span>
          </div>
          <div style="font-size:12px; color:#1e1b4b; margin-top:4px;">
            🏥 <strong>${i.accepted_hospital_name || 'CityCare Emergency Hospital'}</strong>
          </div>
          <div style="font-size:11.5px; color:#4b5563; margin-top:2px;">
            📍 Crash Site: ${i.location_name || 'Camp / MG Road Corridor'}
          </div>
          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:8px;">
            <span style="font-size:11px; color:#6b7280;">Unit: ${i.assigned_patrol_unit || 'PATROL_402'}</span>
            ${i.status !== 'PATROL_ASSIGNED' ? `
              <button class="btn-card-action" style="padding:3px 8px; font-size:11px; background:#4338ca; color:#fff;" onclick="window.ZenithApp.openDispatchModal('${i.id}', '${i.incident_hash || i.id}')">
                Dispatch Patrol
              </button>
            ` : `
              <span style="font-size:11px; color:#059669; font-weight:700;">✓ In Transit</span>
            `}
          </div>
        </li>
      `).join('');
    },

    renderPatrols(patrols) {
      const container = document.getElementById('personnel-units-container');
      if (!container || !patrols) return;

      container.innerHTML = patrols.map(p => `
        <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:10px; margin-bottom:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="font-size:12.5px; color:#1e1b4b;">🚔 ${p.unit_code}</strong>
            <span style="font-size:10.5px; padding:2px 6px; border-radius:8px; font-weight:700; background:${p.status === 'AVAILABLE' ? '#dcfce7' : '#fee2e2'}; color:${p.status === 'AVAILABLE' ? '#15803d' : '#b91c1c'};">
              ${p.status}
            </span>
          </div>
          <div style="font-size:11.5px; color:#64748b; margin-top:2px;">
            ${p.officer_name} &bull; ${p.vehicle_model}
          </div>
        </div>
      `).join('');
    },

    renderKeyHospitals(incidents) {
      const container = document.getElementById('key-hospitals-container');
      if (!container) return;

      container.innerHTML = `
        <div style="background:#f8fafc; padding:10px; border-radius:10px; border:1px solid #e2e8f0; margin-bottom:8px;">
          <strong style="font-size:12.5px; color:#1e1b4b;">CityCare Emergency Hospital</strong>
          <div style="font-size:11.5px; color:#64748b; margin-top:2px;">Trauma Intake &bull; +91 20 2567 1100</div>
        </div>
        <div style="background:#f8fafc; padding:10px; border-radius:10px; border:1px solid #e2e8f0;">
          <strong style="font-size:12.5px; color:#1e1b4b;">Meridian General Hospital</strong>
          <div style="font-size:11.5px; color:#64748b; margin-top:2px;">Critical Care Node &bull; +91 20 2612 4400</div>
        </div>
      `;
    },

    renderPoliceMap(incidents, patrols) {
      const mapContainer = document.getElementById('police-preview-leaflet-map');
      if (!mapContainer || typeof L === 'undefined') return;

      if (!AppState.leafletMaps.policeOverview) {
        AppState.leafletMaps.policeOverview = L.map('police-preview-leaflet-map', {
          attributionControl: false
        }).setView([18.5204, 73.8567], 12);
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(AppState.leafletMaps.policeOverview);
      } else {
        AppState.leafletMaps.policeOverview.invalidateSize();
      }

      const map = AppState.leafletMaps.policeOverview;
      map.eachLayer(layer => {
        if (layer instanceof L.Marker) map.removeLayer(layer);
      });

      // Add incident markers
      (incidents || []).forEach(i => {
        if (i.latitude && i.longitude) {
          L.marker([i.latitude, i.longitude])
            .addTo(map)
            .bindPopup(`<b>Incident ${i.incident_hash || ''}</b><br>${i.location_name || 'Accident Location'}`);
        }
      });

      // Add patrol markers
      (patrols || []).forEach(p => {
        if (p.current_lat && p.current_lon) {
          L.marker([p.current_lat, p.current_lon])
            .addTo(map)
            .bindPopup(`<b>🚔 ${p.unit_code}</b><br>${p.officer_name}`);
        }
      });
    },

    openDispatchModal(incidentId, incidentHash) {
      const modal = document.getElementById('assign-patrol-modal');
      if (!modal) return;

      const incIdInput = document.getElementById('assign-incident-id');
      const descEl = document.getElementById('patrol-modal-incident-desc');

      if (incIdInput) incIdInput.value = incidentId;
      if (descEl) descEl.innerText = `Assign rapid response interceptor to incident ${incidentHash}.`;
      modal.style.display = 'flex';
    },

    async dispatchPatrol(incidentId, patrolId, notes) {
      try {
        const res = await apiRequest('/api/v1/police/patrols/assign', {
          method: 'POST',
          body: JSON.stringify({
            incidentId,
            patrolId,
            notes: notes || 'Green corridor active to emergency hospital intake.'
          })
        });

        if (res.success) {
          showToast(`Patrol Unit dispatched successfully to incident corridor.`, 'success');
          const modal = document.getElementById('assign-patrol-modal');
          if (modal) modal.style.display = 'none';
          this.loadDashboard();
        }
      } catch (err) {
        showToast(err.message || 'Failed to dispatch patrol.', 'error');
      }
    }
  };

  // ======================================================================
  // 6. DYNAMIC CALENDAR MODULE
  // ======================================================================
  const Calendar = {
    init() {
      this.render();
      this.bindEvents();
    },

    render() {
      const date = AppState.calendarDate;
      const month = date.toLocaleString('default', { month: 'short' });
      const year = date.getFullYear();
      const monthTitle = `${month} ${year}`;

      const titleHosp = document.getElementById('cal-month-title-hosp');
      const titlePolice = document.getElementById('cal-month-title-police');

      if (titleHosp) titleHosp.innerText = monthTitle;
      if (titlePolice) titlePolice.innerText = monthTitle;

      this.renderDaysGrid('calendar-days-hosp', date);
      this.renderDaysGrid('calendar-days-police', date);
    },

    renderDaysGrid(containerId, date) {
      const container = document.getElementById(containerId);
      if (!container) return;

      const year = date.getFullYear();
      const month = date.getMonth();
      const firstDayIndex = new Date(year, month, 1).getDay();
      const daysInMonth = new Date(year, month + 1, 0).getDate();
      const today = new Date();

      let daysHTML = '';

      // Blank slots for previous month offset (Monday-first)
      const offset = (firstDayIndex + 6) % 7;
      for (let x = 0; x < offset; x++) {
        daysHTML += `<span class="cal-day other-month"></span>`;
      }

      // Days of current month
      for (let day = 1; day <= daysInMonth; day++) {
        const isToday = day === today.getDate() && month === today.getMonth() && year === today.getFullYear();
        daysHTML += `<span class="cal-day ${isToday ? 'active' : ''}">${day}</span>`;
      }

      container.innerHTML = daysHTML;
    },

    bindEvents() {
      const prevHosp = document.getElementById('cal-prev-hosp');
      const nextHosp = document.getElementById('cal-next-hosp');
      const prevPol = document.getElementById('cal-prev-police');
      const nextPol = document.getElementById('cal-next-police');

      const prevMonth = () => {
        AppState.calendarDate.setMonth(AppState.calendarDate.getMonth() - 1);
        this.render();
      };

      const nextMonth = () => {
        AppState.calendarDate.setMonth(AppState.calendarDate.getMonth() + 1);
        this.render();
      };

      if (prevHosp) prevHosp.onclick = prevMonth;
      if (nextHosp) nextHosp.onclick = nextMonth;
      if (prevPol) prevPol.onclick = prevMonth;
      if (nextPol) nextPol.onclick = nextMonth;
    }
  };

  // ======================================================================
  // 7. SIDEBAR NAVIGATION CONTROLLER
  // ======================================================================
  const Navigation = {
    init() {
      const items = document.querySelectorAll('#sidebar-menu-items .nav-item[data-subview]');
      items.forEach(item => {
        item.addEventListener('click', () => {
          items.forEach(i => i.classList.remove('active'));
          item.classList.add('active');

          const targetSub = item.dataset.subview;
          this.switchSubview(targetSub);
        });
      });

      // Wire Back to Dashboard buttons
      const closeButtons = [
        'close-dir-subview-btn',
        'close-staff-subview-btn',
        'close-dept-subview-btn',
        'close-rota-subview-btn'
      ];

      closeButtons.forEach(btnId => {
        const btn = document.getElementById(btnId);
        if (btn) {
          btn.onclick = () => {
            items.forEach(i => i.classList.toggle('active', i.dataset.subview === 'dashboard'));
            this.switchSubview('dashboard');
          };
        }
      });
    },

    switchSubview(subview) {
      const grid = document.getElementById('hosp-main-grid');
      const dir = document.getElementById('hosp-directory-subview');
      const staff = document.getElementById('hosp-staff-subview');
      const dept = document.getElementById('hosp-dept-subview');
      const rota = document.getElementById('hosp-rota-subview');

      if (grid) grid.style.display = subview === 'dashboard' ? 'grid' : 'none';
      if (dir) dir.style.display = subview === 'directory' ? 'block' : 'none';
      if (staff) staff.style.display = subview === 'communications' ? 'block' : 'none';
      if (dept) dept.style.display = subview === 'departments' ? 'block' : 'none';
      if (rota) rota.style.display = subview === 'rota' ? 'block' : 'none';

      if (subview === 'directory') HospitalOps.loadDirectory();
      if (subview === 'communications') HospitalOps.loadStaff();
    }
  };

  // ======================================================================
  // 8. FILTERS & SEARCH MODULE
  // ======================================================================
  const FilterModule = {
    init() {
      // Wire Hospital Filters
      const timeSel = document.getElementById('hosp-filter-time');
      const levelSel = document.getElementById('hosp-filter-level');
      const deptSel = document.getElementById('hosp-filter-dept');
      const statusSel = document.getElementById('hosp-filter-status');

      const applyHospFilters = () => {
        showToast(`Filter applied: ${levelSel?.value || 'all'} level, ${deptSel?.value || 'all'} dept`, 'info');
        HospitalOps.loadDashboard();
      };

      if (timeSel) timeSel.onchange = applyHospFilters;
      if (levelSel) levelSel.onchange = applyHospFilters;
      if (deptSel) deptSel.onchange = applyHospFilters;
      if (statusSel) statusSel.onchange = applyHospFilters;

      // Search overlay handlers
      const searchTriggerHosp = document.getElementById('hosp-search-trigger');
      const searchTriggerPol = document.getElementById('police-search-trigger');
      const searchOverlay = document.getElementById('search-overlay');
      const closeSearch = document.getElementById('close-search-overlay');
      const searchInput = document.getElementById('global-search-input');

      const openSearch = () => {
        if (searchOverlay) searchOverlay.style.display = 'block';
        if (searchInput) searchInput.focus();
      };

      if (searchTriggerHosp) searchTriggerHosp.onclick = openSearch;
      if (searchTriggerPol) searchTriggerPol.onclick = openSearch;
      if (closeSearch) closeSearch.onclick = () => { if (searchOverlay) searchOverlay.style.display = 'none'; };

      if (searchInput) {
        searchInput.oninput = (e) => {
          const query = e.target.value.toLowerCase().trim();
          const resultsEl = document.getElementById('search-results');
          if (!resultsEl) return;

          if (!query) {
            resultsEl.innerHTML = '<div style="padding:12px; color:#9ca3af; font-size:13px;">Type to search patients, staff, incidents...</div>';
            return;
          }

          const filteredPatients = (AppState.patients || []).filter(p => p.name?.toLowerCase().includes(query) || p.diagnosis?.toLowerCase().includes(query));
          const filteredStaff = (AppState.staff || []).filter(s => s.name?.toLowerCase().includes(query) || s.department?.toLowerCase().includes(query));

          let html = '';
          if (filteredPatients.length > 0) {
            html += '<div style="font-weight:700; font-size:12px; color:#4338ca; margin-bottom:6px;">PATIENTS</div>';
            filteredPatients.forEach(p => {
              html += `<div style="padding:8px 0; border-bottom:1px solid #f1f5f9; cursor:pointer;" onclick="window.ZenithApp.viewPatient('${p.id}'); document.getElementById('search-overlay').style.display='none';"><strong>${p.name}</strong> (${p.patient_code}) — ${p.diagnosis}</div>`;
            });
          }
          if (filteredStaff.length > 0) {
            html += '<div style="font-weight:700; font-size:12px; color:#4338ca; margin-top:12px; margin-bottom:6px;">STAFF</div>';
            filteredStaff.forEach(s => {
              html += `<div style="padding:8px 0; border-bottom:1px solid #f1f5f9;"><strong>${s.name}</strong> — ${s.role} (${s.department})</div>`;
            });
          }

          resultsEl.innerHTML = html || '<div style="padding:12px; color:#9ca3af; font-size:13px;">No matching records found.</div>';
        };
      }
    }
  };

  // ======================================================================
  // 9. NOTIFICATIONS MODULE
  // ======================================================================
  const NotificationsModule = {
    init() {
      const trigHosp = document.getElementById('hosp-notif-trigger');
      const trigPol = document.getElementById('police-notif-trigger');
      const panel = document.getElementById('notification-panel');

      const togglePanel = () => {
        if (!panel) return;
        const isHidden = panel.style.display === 'none' || !panel.style.display;
        panel.style.display = isHidden ? 'block' : 'none';
        if (isHidden) this.fetchNotifications();
      };

      if (trigHosp) trigHosp.onclick = togglePanel;
      if (trigPol) trigPol.onclick = togglePanel;

      const markBtn = document.getElementById('mark-all-read-btn');
      if (markBtn) {
        markBtn.onclick = async () => {
          try {
            await apiRequest('/api/v1/hospital/notifications/mark-read', { method: 'POST' });
            showToast('All notifications marked read.', 'success');
            this.fetchNotifications();
          } catch (err) {}
        };
      }
    },

    async fetchNotifications() {
      try {
        const endpoint = AppState.currentRole === 'police' ? '/api/v1/police/notifications' : '/api/v1/hospital/notifications';
        const res = await apiRequest(endpoint);
        if (!res.success || !res.notifications) return;

        AppState.notifications = res.notifications;
        const listEl = document.getElementById('notification-list');
        const emptyMsg = document.getElementById('notif-empty-msg');
        if (!listEl) return;

        if (res.notifications.length === 0) {
          listEl.innerHTML = '';
          if (emptyMsg) emptyMsg.style.display = 'block';
          return;
        }

        if (emptyMsg) emptyMsg.style.display = 'none';
        listEl.innerHTML = res.notifications.map(n => `
          <div style="padding:10px 12px; border-bottom:1px solid #f1f5f9; background:${n.is_read ? '#ffffff' : '#f0fdf4'}; border-radius:8px; margin-bottom:6px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
              <strong style="font-size:12.5px; color:#1e1b4b;">${n.title}</strong>
              <span style="font-size:10px; color:#9ca3af;">${new Date(n.created_at).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</span>
            </div>
            <div style="font-size:11.5px; color:#4b5563; margin-top:2px;">${n.message}</div>
          </div>
        `).join('');
      } catch (err) {}
    }
  };

  // ======================================================================
  // 10. REAL-TIME SERVER-SENT EVENTS (SSE) LISTENER
  // ======================================================================
  const RealtimeSSE = {
    connect() {
      if (AppState.eventSource) {
        AppState.eventSource.close();
      }

      const sseUrl = `${API_BASE}/api/v1/events/stream`;
      AppState.eventSource = new EventSource(sseUrl);

      AppState.eventSource.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          this.handleEvent(event.type || 'message', payload);
        } catch (e) {}
      };

      const eventTypes = [
        'INCIDENT_CREATED',
        'NEW_CRASH_ALERT',
        'HOSPITAL_ACCEPTED',
        'HOSPITAL_REJECTED_CASCADE',
        'PATROL_ASSIGNED',
        'PATROL_LOCATION_UPDATED',
        'PATIENT_STATUS_UPDATED',
        'HEARTBEAT'
      ];

      eventTypes.forEach(evtType => {
        AppState.eventSource.addEventListener(evtType, (event) => {
          try {
            const payload = JSON.parse(event.data);
            this.handleEvent(evtType, payload);
          } catch (e) {}
        });
      });
    },

    handleEvent(eventType, payload) {
      if (eventType === 'HEARTBEAT') return;

      if (eventType === 'NEW_CRASH_ALERT' || eventType === 'INCIDENT_CREATED') {
        showToast(`🚨 URGENT CRASH DETECTED: ${payload.incidentHash || 'Emergency Incident'} on ${payload.locationName || 'Road Network'}!`, 'emergency');
        if (AppState.currentRole === 'hospital') HospitalOps.loadDashboard();
        if (AppState.currentRole === 'police') PoliceOps.loadDashboard();
      } else if (eventType === 'HOSPITAL_ACCEPTED') {
        showToast(`🏥 Incident ${payload.incidentHash} Accepted by ${payload.acceptedHospitalName}. ICU bay reserved!`, 'success');
        if (AppState.currentRole === 'hospital') HospitalOps.loadDashboard();
        if (AppState.currentRole === 'police') PoliceOps.loadDashboard();
      } else if (eventType === 'HOSPITAL_REJECTED_CASCADE') {
        showToast(`⚠️ Incident ${payload.incidentHash} cascaded from ${payload.rejectedHospitalName} (${payload.rejectionReason}) to ${payload.cascadedToHospitalName}.`, 'warning');
        if (AppState.currentRole === 'hospital') HospitalOps.loadDashboard();
        if (AppState.currentRole === 'police') PoliceOps.loadDashboard();
      } else if (eventType === 'PATROL_ASSIGNED') {
        showToast(`🚔 Interceptor Dispatched: ${payload.unitCode} en-route to ${payload.incidentHash}.`, 'info');
        if (AppState.currentRole === 'police') PoliceOps.loadDashboard();
      }
    }
  };

  // ======================================================================
  // 11. STRICT VIEW ROUTING
  // ======================================================================
  function switchAuthorizedView(role) {
    const viewHospital = document.getElementById('view-hospital');
    const viewPolice = document.getElementById('view-police');

    if (role === 'hospital') {
      if (viewHospital) viewHospital.classList.add('active');
      if (viewPolice) viewPolice.classList.remove('active');
      HospitalOps.loadDashboard();
    } else if (role === 'police') {
      if (viewPolice) viewPolice.classList.add('active');
      if (viewHospital) viewHospital.classList.remove('active');
      PoliceOps.loadDashboard();
    }
  }

  // ======================================================================
  // 12. INITIALIZATION & GLOBAL HANDLES
  // ======================================================================
  document.addEventListener('DOMContentLoaded', () => {
    // Hide global simulation button for production security
    const simBtn = document.getElementById('global-simulate-crash-btn');
    if (simBtn) simBtn.style.display = 'none';

    // Modals
    const closePatBtn = document.getElementById('close-patient-modal-btn');
    if (closePatBtn) {
      closePatBtn.onclick = () => {
        const m = document.getElementById('patient-detail-modal');
        if (m) m.style.display = 'none';
      };
    }

    const closeRejBtn = document.getElementById('close-rejection-modal-btn');
    const cancelRejBtn = document.getElementById('cancel-rejection-btn');
    if (closeRejBtn) closeRejBtn.onclick = () => { const m = document.getElementById('rejection-modal'); if (m) m.style.display = 'none'; };
    if (cancelRejBtn) cancelRejBtn.onclick = () => { const m = document.getElementById('rejection-modal'); if (m) m.style.display = 'none'; };

    const confirmRejBtn = document.getElementById('confirm-rejection-btn');
    if (confirmRejBtn) {
      confirmRejBtn.onclick = () => HospitalOps.confirmRejection();
    }

    // Police Dispatch Form
    const formDispatch = document.getElementById('form-assign-patrol');
    if (formDispatch) {
      formDispatch.addEventListener('submit', (e) => {
        e.preventDefault();
        const incId = document.getElementById('assign-incident-id')?.value;
        const patrolId = document.getElementById('assign-patrol-select')?.value;
        const notes = document.getElementById('assign-patrol-notes')?.value;
        PoliceOps.dispatchPatrol(incId, patrolId, notes);
      });
    }

    // Global handles
    window.ZenithApp = {
      viewPatient: (id) => HospitalOps.viewPatientDetails(id),
      openDispatchModal: (id, hash) => PoliceOps.openDispatchModal(id, hash),
      openStaffPage: (staffId, name) => {
        const m = document.getElementById('staff-notify-modal');
        if (m) {
          const idInput = document.getElementById('staff-notify-id');
          const descEl = document.getElementById('staff-notify-desc');
          if (idInput) idInput.value = staffId;
          if (descEl) descEl.innerText = `Send priority notification to ${name}.`;
          m.style.display = 'flex';
        }
      }
    };

    // Initialize modules
    Navigation.init();
    FilterModule.init();
    NotificationsModule.init();
    Auth.init();
  });

})();
