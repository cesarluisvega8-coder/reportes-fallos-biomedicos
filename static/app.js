const state = {
    supabase: null,
    auth: null,
    token: null,
    user: null,
    role: null,
    fullName: null,
};

// Helpers DOM
const $ = (id) => document.getElementById(id);
const show = (el) => el.classList.remove("hidden");
const hide = (el) => el.classList.add("hidden");

async function init() {
    try {
        const config = await apiGet("/api/config", false);
        state.supabase = supabase.createClient(config.supabase_url, config.supabase_anon_key);
        state.auth = state.supabase.auth;

        const { data: { session } } = await state.auth.getSession();
        if (session) {
            await loadSession(session);
        } else {
            showLogin();
        }
    } catch (err) {
        console.error("Error inicializando app:", err);
        $("loading").innerHTML = `<p class="error">Error cargando configuración: ${err.message}</p>`;
    }
}

async function loadSession(session) {
    state.token = session.access_token;
    state.user = session.user;

    // Obtener perfil de portal para rol y nombre
    try {
        const profile = await apiGet("/api/staff-profiles/me");
        state.role = profile.role;
        state.fullName = profile.full_name;
    } catch (err) {
        console.warn("No se pudo cargar perfil de staff:", err);
        state.role = "viewer";
        state.fullName = session.user.email;
    }

    showApp();
}

function showLogin() {
    hide($("loading"));
    hide($("main-view"));
    show($("login-view"));
}

function showApp() {
    hide($("loading"));
    hide($("login-view"));
    show($("main-view"));

    $("user-name").textContent = state.fullName || state.user.email;
    $("user-role").textContent = state.role || "viewer";

    navigate("dashboard");
}

function navigate(page) {
    document.querySelectorAll(".page").forEach((el) => hide(el));
    document.querySelectorAll(".nav-btn").forEach((btn) => btn.classList.remove("active"));

    show($(`page-${page}`));
    const navBtn = document.querySelector(`.nav-btn[data-page="${page}"]`);
    if (navBtn) navBtn.classList.add("active");

    if (page === "dashboard") loadDashboard();
    if (page === "tickets") loadTickets();
}

async function apiGet(path, auth = true) {
    const headers = { "Content-Type": "application/json" };
    if (auth && state.token) headers["Authorization"] = `Bearer ${state.token}`;
    const res = await fetch(path, { headers });
    if (res.status === 401) {
        await state.auth.signOut();
        showLogin();
        throw new Error("Sesión expirada");
    }
    if (!res.ok) throw new Error(`Error ${res.status}: ${await res.text()}`);
    return res.json();
}

async function loadDashboard() {
    try {
        const summary = await apiGet("/api/dashboard/summary");
        const priorities = await apiGet("/api/dashboard/tickets-by-priority");

        const counts = summary.counts;
        $("dashboard-summary").innerHTML = `
            <div class="card"><div class="number">${counts.tickets.open}</div><div class="label">Tickets abiertos</div></div>
            <div class="card"><div class="number">${counts.tickets.in_progress}</div><div class="label">En progreso</div></div>
            <div class="card"><div class="number">${counts.tickets.closed}</div><div class="label">Cerrados</div></div>
            <div class="card"><div class="number">${counts.equipment.active}</div><div class="label">Equipos activos</div></div>
            <div class="card"><div class="number">${summary.work.open_total}</div><div class="label">Órdenes abiertas</div></div>
            <div class="card"><div class="number">${summary.work.overdue}</div><div class="label">Órdenes vencidas</div></div>
            <div class="card"><div class="number">${summary.maintenance.overdue}</div><div class="label">Mtto. vencido</div></div>
            <div class="card"><div class="number">${summary.maintenance.due_this_month}</div><div class="label">Mtto. este mes</div></div>
        `;

        $("dashboard-priorities").innerHTML = priorities.items.length
            ? priorities.items.map((p) => `
                <div class="list-item">
                    <h4>${p.priority}</h4>
                    <p>${p.count} ticket(s)</p>
                </div>
            `).join("")
            : `<p class="empty">No hay tickets abiertos</p>`;
    } catch (err) {
        $("dashboard-summary").innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function loadTickets() {
    hide($("ticket-detail"));
    show($("tickets-list"));

    try {
        const data = await apiGet("/api/tickets/");
        $("tickets-list").innerHTML = data.items.length
            ? data.items.map((t) => `
                <div class="list-item" data-id="${t.id}">
                    <h4>${t.ticket_number} <span class="badge badge-${t.status}">${t.status}</span></h4>
                    <p>${t.description.substring(0, 120)}${t.description.length > 120 ? "..." : ""}</p>
                    <p>Prioridad: <span class="badge badge-${t.priority || "SIN_PRIORIDAD"}">${t.priority || "Sin prioridad"}</span></p>
                </div>
            `).join("")
            : `<p class="empty">No hay tickets</p>`;

        document.querySelectorAll("#tickets-list .list-item").forEach((el) => {
            el.addEventListener("click", () => loadTicketDetail(el.dataset.id));
        });
    } catch (err) {
        $("tickets-list").innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function loadTicketDetail(ticketId) {
    hide($("tickets-list"));
    show($("ticket-detail"));

    try {
        const ticket = await apiGet(`/api/tickets/${ticketId}`);
        $("ticket-detail-content").innerHTML = `
            <h3>${ticket.ticket_number}</h3>
            <div class="detail-row"><span>Estado</span><span class="badge badge-${ticket.status}">${ticket.status}</span></div>
            <div class="detail-row"><span>Prioridad</span><span>${ticket.priority || "Sin prioridad"}</span></div>
            <div class="detail-row"><span>Impacto clínico</span><span>${ticket.clinical_impact}/5</span></div>
            <div class="detail-row"><span>Equipo</span><span>${ticket.equipment?.name || ticket.equipment_description || "No especificado"}</span></div>
            <div class="detail-row"><span>Servicio</span><span>${ticket.service?.name || ticket.service_name_at_report || "No especificado"}</span></div>
            <div class="detail-row"><span>Ubicación</span><span>${ticket.location?.name || ticket.location_name_at_report || "No especificado"}</span></div>
            <div class="detail-row"><span>Creado</span><span>${formatDate(ticket.created_at)}</span></div>
            <div class="detail-row"><span>Cerrado</span><span>${ticket.closed_at ? formatDate(ticket.closed_at) : "-"}</span></div>
            <div class="detail-row"><span>Tiempo respuesta</span><span>${ticket.response_time_hours != null ? ticket.response_time_hours + " h" : "-"}</span></div>
            <div class="detail-row" style="flex-direction: column; align-items: flex-start;">
                <span>Descripción</span>
                <p>${ticket.description}</p>
            </div>
        `;

        const orders = await apiGet(`/api/tickets/${ticketId}/service-orders`);
        $("ticket-orders").innerHTML = orders.items.length
            ? orders.items.map((o) => `
                <div class="list-item">
                    <h4>${o.order_number} <span class="badge badge-${o.status}">${o.status}</span></h4>
                    <p>Tipo: ${o.order_type} | Fuente: ${o.source}</p>
                    <p>${o.result_notes || "Sin notas de cierre"}</p>
                </div>
            `).join("")
            : `<p class="empty">Sin órdenes de servicio</p>`;
    } catch (err) {
        $("ticket-detail-content").innerHTML = `<p class="error">${err.message}</p>`;
        $("ticket-orders").innerHTML = "";
    }
}

function formatDate(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    return d.toLocaleString("es-CO", { dateStyle: "short", timeStyle: "short" });
}

// Event listeners
$("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const email = $("login-email").value;
    const password = $("login-password").value;
    const errorEl = $("login-error");

    try {
        const { data, error } = await state.auth.signInWithPassword({ email, password });
        if (error) throw error;
        await loadSession(data.session);
    } catch (err) {
        errorEl.textContent = err.message || "Error al iniciar sesión";
        show(errorEl);
    }
});

$("logout-btn").addEventListener("click", async () => {
    await state.auth.signOut();
    state.token = null;
    state.user = null;
    state.role = null;
    state.fullName = null;
    showLogin();
});

document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => navigate(btn.dataset.page));
});

$("back-to-tickets").addEventListener("click", () => loadTickets());

init();
