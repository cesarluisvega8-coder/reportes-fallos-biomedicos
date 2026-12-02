const state = {
    supabase: null,
    auth: null,
    token: null,
    user: null,
    role: null,
    fullName: null,
    equipmentTab: "by-service",
    configTab: "headquarters",
    preventiveConfigView: null,
    equipmentView: null,
    currentEquipmentId: null,
};

// Helpers DOM
const $ = (id) => document.getElementById(id);
const show = (el) => {
    if (el.tagName === "DIALOG") {
        if (!el.open) el.showModal();
    } else {
        el.classList.remove("hidden");
    }
};
const hide = (el) => {
    if (el.tagName === "DIALOG") el.close();
    else el.classList.add("hidden");
};
const escapeHtml = (text) => {
    if (text == null) return "";
    return String(text)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
};

const BADGE_TONES = {
    ABIERTO: "error",
    EN_PROGRESO: "warning",
    CERRADO: "success",
    RECHAZADO: "ghost",
    CRITICA: "error",
    ALTA: "error",
    MEDIA: "warning",
    BAJA: "info",
    SIN_PRIORIDAD: "ghost",
    operativo: "success",
    fuera_de_servicio: "error",
    en_mantenimiento: "warning",
    baja: "ghost",
    alta: "error",
    media: "warning",
    pending: "secondary",
    in_progress: "primary",
    completed: "success",
    cancelled: "ghost",
    propio: "info",
    comodato: "warning",
};

function badgeClass(value) {
    return `badge badge-soft badge-sm badge-${BADGE_TONES[value] || "ghost"}`;
}

function statusLabel(value) {
    return {
        ABIERTO: "Abierta", EN_PROGRESO: "En progreso", CERRADO: "Cerrada", RECHAZADO: "Rechazada",
        pending: "Pendiente de inicio", in_progress: "En atención",
        completed: "Completada", cancelled: "Cancelada", canceled: "Cancelada",
        operativo: "Operativo", fuera_de_servicio: "Fuera de servicio",
        en_mantenimiento: "En mantenimiento", baja: "Dado de baja",
    }[value] || "Sin estado";
}

function priorityLabel(value) {
    return {CRITICA: "Crítica", ALTA: "Alta", MEDIA: "Media", BAJA: "Baja"}[value] || "Sin prioridad";
}

function equipmentLink(equipmentId, label) {
    return equipmentId
        ? `<a class="portal-link" href="#ficha-equipo/${encodeURIComponent(equipmentId)}" data-portal-link>${escapeHtml(label)}</a>`
        : escapeHtml(label);
}

function openPortalLink(hash) {
    const match = /^#(ficha-equipo|plan-preventivo)\/([\w-]+)$/.exec(hash);
    if (!match) return false;
    if ($("modal").open) closeModal();
    const [, section, id] = match;
    if (section === "ficha-equipo") {
        showEquipmentDetail(id);
    } else {
        state.configTab = "maintenance-templates";
        state.preventiveConfigView = {planId: id};
        document.querySelectorAll('.tab-btn[data-group="config"]').forEach((button) =>
            button.classList.toggle("active", button.dataset.tab === state.configTab));
        navigate("config");
    }
    return true;
}

async function init() {
    try {
        const config = await apiGet("/api/config", false);
        window.supabaseUrl = config.supabase_url;
        window.supabaseAnonKey = config.supabase_anon_key;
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

    try {
        const profile = await apiGet("/api/staff-profiles/me");
        state.role = profile.role;
        state.fullName = profile.full_name;
    } catch (err) {
        console.warn("No se pudo cargar perfil de staff:", err);
        const msg = err.message || "";
        if (msg.includes("403") || msg.includes("no registrado")) {
            alert("Usuario no registrado en el portal. Contacte al administrador.");
        } else if (msg.includes("500")) {
            alert("Error del servidor al cargar el perfil. Revisa la consola del backend.");
        } else {
            alert("Error de autenticacion. Vuelva a iniciar sesion.");
        }
        await state.auth.signOut();
        showLogin();
        return;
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
    $("user-role").textContent = {
        admin: "Administración", biomedical_engineer: "Ingeniería biomédica",
        technician: "Técnico", viewer: "Solo lectura",
    }[state.role] || "Solo lectura";

    if (state.role !== "viewer") {
        show($("add-equipment-btn"));
    }

    if (!openPortalLink(window.location.hash)) navigate("dashboard");
}

const PAGE_TITLES = {
    dashboard: "Dashboard",
    tickets: "Monitor de atención",
    equipment: "Inventario de equipos",
    config: "Configuración",
};

function setActiveNav(page) {
    document.querySelectorAll(".nav-btn").forEach((btn) => {
        const active = btn.dataset.page === page;
        btn.classList.toggle("active", active);
        if (active) btn.setAttribute("aria-current", "page");
        else btn.removeAttribute("aria-current");
    });
}

function setPageTitle(section) {
    document.title = section ? `${section} · Portal Biomédico` : "Portal Biomédico";
}

function navigate(page) {
    document.querySelectorAll(".page").forEach((el) => hide(el));
    show($(`page-${page}`));
    setActiveNav(page);
    setPageTitle(PAGE_TITLES[page]);

    if (page === "dashboard") loadDashboard();
    if (page === "tickets") loadTickets();
    if (page === "equipment") loadEquipment();
    if (page === "config") loadConfig();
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

async function apiPost(path, body, auth = true) {
    const headers = { "Content-Type": "application/json" };
    if (auth && state.token) headers["Authorization"] = `Bearer ${state.token}`;
    const res = await fetch(path, { method: "POST", headers, body: JSON.stringify(body) });
    if (res.status === 401) {
        await state.auth.signOut();
        showLogin();
        throw new Error("Sesión expirada");
    }
    if (!res.ok) throw new Error(`Error ${res.status}: ${await res.text()}`);
    return confirmSavedResponse(res);
}

async function apiPatch(path, body, auth = true) {
    const headers = { "Content-Type": "application/json" };
    if (auth && state.token) headers["Authorization"] = `Bearer ${state.token}`;
    const res = await fetch(path, { method: "PATCH", headers, body: JSON.stringify(body) });
    if (res.status === 401) {
        await state.auth.signOut();
        showLogin();
        throw new Error("Sesión expirada");
    }
    if (!res.ok) throw new Error(`Error ${res.status}: ${await res.text()}`);
    return confirmSavedResponse(res);
}

async function apiPut(path, body) {
    const headers = { "Content-Type": "application/json" };
    if (state.token) headers["Authorization"] = `Bearer ${state.token}`;
    const res = await fetch(path, { method: "PUT", headers, body: JSON.stringify(body) });
    if (res.status === 401) {
        await state.auth.signOut();
        showLogin();
        throw new Error("Sesión expirada");
    }
    if (!res.ok) throw new Error(`Error ${res.status}: ${await res.text()}`);
    return confirmSavedResponse(res);
}

async function privateFileRequest(path, options = {}) {
    const response = await fetch(path, {
        ...options, headers: state.token ? {Authorization: `Bearer ${state.token}`} : {},
    });
    if (response.status === 401) {
        closeModal();
        await state.auth.signOut();
        showLogin();
        throw new Error("Sesión expirada");
    }
    if (!response.ok) {
        const error = await response.json().catch(() => null);
        throw new Error(typeof error?.detail === "string" ? error.detail : "No se pudo acceder al archivo.");
    }
    return response;
}

function renderWhatsAppPhoto(ticket) {
    if (!ticket?.id || !ticket.photo_url) return "";
    return `<figure data-ticket-photo="${escapeHtml(ticket.id)}">
        <figcaption>Foto enviada por WhatsApp</figcaption>
        <img class="whatsapp-attachment-photo hidden" alt="Foto adjunta al reporte de WhatsApp">
        <p role="status">Cargando foto…</p>
    </figure>`;
}

function loadWhatsAppPhotos(container) {
    container.querySelectorAll("[data-ticket-photo]").forEach(async (figure) => {
        const status = figure.querySelector("p");
        const image = figure.querySelector("img");
        try {
            const response = await privateFileRequest(`/api/tickets/${encodeURIComponent(figure.dataset.ticketPhoto)}/whatsapp-photo`);
            const file = await response.blob();
            if (!figure.isConnected) return;
            const url = URL.createObjectURL(file);
            image.addEventListener("load", () => {
                URL.revokeObjectURL(url);
                status.remove();
                show(image);
            }, {once: true});
            image.addEventListener("error", () => {
                URL.revokeObjectURL(url);
                status.textContent = "No se pudo mostrar la foto.";
            }, {once: true});
            image.src = url;
        } catch (err) {
            status.textContent = err.message;
        }
    });
}

function renderEquipmentDocumentDownload(doc) {
    if (!doc.has_managed_file) return "";
    return `<button class="btn btn-sm" type="button" data-download-document="${escapeHtml(doc.id)}"
        data-file-name="${escapeHtml(doc.file_name || "documento")}">Descargar</button>`;
}

function renderOrderDocuments(documents) {
    return documents.length ? `<ul>${documents.map((doc) => `<li>
        ${escapeHtml(doc.title || doc.file_name || "Documento")}
        ${renderEquipmentDocumentDownload(doc)}</li>`).join("")}</ul>` : "<p>Sin documentos de la orden.</p>";
}

function renderDocumentUploadForm(id) {
    return `<form id="${id}">
        <label>Selecciona un archivo (máximo 15 MB)
            <input class="file-input" name="file" type="file"
                accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.odt,.ods,.txt,.csv,.jpg,.jpeg,.png" required>
        </label>
        <button class="btn btn-sm" type="submit">Subir documento</button>
        <p role="status"></p>
    </form>`;
}

async function downloadEquipmentDocument(button) {
    button.disabled = true;
    try {
        const response = await privateFileRequest(`/api/equipment-file/documents/${encodeURIComponent(button.dataset.downloadDocument)}/file`);
        const url = URL.createObjectURL(await response.blob());
        const link = document.createElement("a");
        link.href = url;
        link.download = button.dataset.fileName;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
        alert(err.message);
    } finally {
        button.disabled = false;
    }
}

let saveFeedbackTimer;

async function confirmSavedResponse(response) {
    const data = response.status === 204 ? null : await response.json();
    const notices = document.querySelectorAll("[data-save-feedback]");
    clearTimeout(saveFeedbackTimer);
    notices.forEach((notice) => { notice.textContent = "Cambios guardados."; });
    saveFeedbackTimer = setTimeout(() => {
        notices.forEach((notice) => { notice.textContent = ""; });
    }, 4500);
    return data;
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
                <div class="card list-item">
                    <h4>${priorityLabel(p.priority)}</h4>
                    <p>${p.count} ticket(s)</p>
                </div>
            `).join("")
            : `<p class="empty">No hay tickets abiertos</p>`;
    } catch (err) {
        $("dashboard-summary").innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function loadTickets() {
    show($("tickets-monitor"));
    hide($("ticket-detail"));

    $("tickets-pending").innerHTML = "<p>Cargando...</p>";
    $("orders-active").innerHTML = "<p>Cargando...</p>";

    try {
        const [tickets, pendingOrders, inProgressOrders] = await Promise.all([
            apiGet("/api/tickets/?status=ABIERTO"),
            apiGet("/api/equipment-file/service-orders?status=pending"),
            apiGet("/api/equipment-file/service-orders?status=in_progress"),
        ]);

        const activeOrders = [...(pendingOrders.items || []), ...(inProgressOrders.items || [])];

        $("tickets-pending").innerHTML = tickets.items.length
            ? renderTicketsTable(tickets.items)
            : `<p class="empty">No hay solicitudes pendientes de análisis</p>`;

        $("orders-active").innerHTML = activeOrders.length
            ? renderOrdersTable(activeOrders)
            : `<p class="empty">No hay órdenes activas</p>`;

        $("tickets-pending").querySelectorAll("tbody tr").forEach((row) => {
            row.addEventListener("click", () => loadTicketDetail(row.dataset.id));
        });

        $("tickets-pending").querySelectorAll(".accept-ticket").forEach((btn) => {
            btn.addEventListener("click", (e) => {
                e.stopPropagation();
                showAcceptTicketModal(btn.dataset.id);
            });
        });

        $("tickets-pending").querySelectorAll(".reject-ticket").forEach((btn) => {
            btn.addEventListener("click", (e) => {
                e.stopPropagation();
                showRejectTicketModal(btn.dataset.id);
            });
        });

        $("orders-active").querySelectorAll("tbody tr").forEach((row) => {
            row.addEventListener("click", () => showServiceOrderModal(row.dataset.orderId));
        });
    } catch (err) {
        $("tickets-pending").innerHTML = `<p class="error">${err.message}</p>`;
        $("orders-active").innerHTML = "";
    }
}

function reportTypeLabel(type) {
    return { corrective: "Correctivo", preventive: "Preventivo", installation: "Instalación", calibration: "Calibración", inspection: "Inspección" }[type] || "—";
}

function renderTicketsTable(items) {
    return `
        <table class="table table-sm">
            <thead>
                <tr>
                    <th>Número</th>
                    <th>Servicio</th>
                    <th>Equipo</th>
                    <th>Solicitante</th>
                    <th>Tipo</th>
                    <th>Prioridad</th>
                    <th>Estado</th>
                    <th>Tiempo</th>
                    <th class="actions">Acciones</th>
                </tr>
            </thead>
            <tbody>
                ${items.map((t) => `
                    <tr data-id="${t.id}">
                        <td>${t.ticket_number}</td>
                        <td>${t.service?.name || t.equipment?.service?.name || t.service_name_at_report || "—"}</td>
                        <td>${equipmentLink(t.equipment?.id || t.equipment_id, t.equipment?.name || t.equipment_description || (t.equipment_id ? "Ver ficha" : "—"))}</td>
                        <td>${t.reporter?.full_name || t.reported_by || "—"}</td>
                        <td>${reportTypeLabel(t.report_type)}</td>
                        <td><span class="${badgeClass(t.priority || "SIN_PRIORIDAD")}">${priorityLabel(t.priority)}</span></td>
                        <td><span class="${badgeClass(t.status)}">${statusLabel(t.status)}</span></td>
                        <td>${elapsedTime(t.created_at)}</td>
                        <td class="actions">
                            <button class="btn btn-square btn-sm icon-btn btn-soft btn-success accept-ticket" data-id="${t.id}" title="Aceptar" aria-label="Aceptar">✓</button>
                            <button class="btn btn-square btn-sm icon-btn btn-soft btn-error reject-ticket" data-id="${t.id}" title="Rechazar" aria-label="Rechazar">✕</button>
                        </td>
                    </tr>
                `).join("")}
            </tbody>
        </table>
    `;
}

function renderOrdersTable(items) {
    return `
        <table class="table table-sm">
            <thead>
                <tr>
                    <th>Orden</th>
                    <th>Servicio</th>
                    <th>Equipo</th>
                    <th>Solicitante</th>
                    <th>Tipo</th>
                    <th>Prioridad</th>
                    <th>Estado</th>
                    <th>Inicio</th>
                </tr>
            </thead>
            <tbody>
                ${items.map((o) => `
                    <tr data-ticket-id="${o.ticket_id || ""}" data-order-id="${o.id}">
                        <td>${o.order_number}</td>
                        <td>${o.ticket?.service?.name || o.ticket?.service_name_at_report || "—"}</td>
                        <td>${equipmentLink(o.equipment?.id || o.equipment_id, [o.equipment?.internal_code, o.equipment?.name].filter(Boolean).join(" — ") || "Ver ficha")}</td>
                        <td>${o.ticket?.reporter?.full_name || "—"}</td>
                        <td>${reportTypeLabel(o.order_type)}</td>
                        <td><span class="${badgeClass(o.priority || "SIN_PRIORIDAD")}">${priorityLabel(o.priority)}</span></td>
                        <td><span class="${badgeClass(o.status)}">${statusLabel(o.status)}</span></td>
                        <td>${o.started_at ? formatDate(o.started_at) : "—"}</td>
                    </tr>
                `).join("")}
            </tbody>
        </table>
    `;
}

function elapsedTime(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    const now = new Date();
    const diff = Math.floor((now - d) / 60000);
    if (diff < 60) return `${diff} min`;
    const hours = Math.floor(diff / 60);
    if (hours < 24) return `${hours} h`;
    const days = Math.floor(hours / 24);
    return `${days} d`;
}

function elapsedDuration(iso) {
    if (!iso) return "—";
    const minutes = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60000));
    if (minutes < 60) return `${minutes} min`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours} h`;
    const days = Math.floor(hours / 24);
    const remainingHours = hours % 24;
    return remainingHours ? `${days} d ${remainingHours} h` : `${days} d`;
}

async function loadTicketDetail(ticketId) {
    hide($("tickets-monitor"));
    show($("ticket-detail"));

    try {
        const ticket = await apiGet(`/api/tickets/${ticketId}`);
        $("crumb-ticket").textContent = ticket.ticket_number;
        setPageTitle(`${ticket.ticket_number} · Monitor de atención`);
        const canTriage = ["admin", "biomedical_engineer", "technician"].includes(state.role);
        const isOpen = ticket.status === "ABIERTO";
        const triageActions = canTriage && isOpen
            ? `<div class="detail-actions">
                <button class="btn btn-primary" id="detail-accept-btn">Aceptar y generar orden</button>
                <button class="btn" id="detail-reject-btn">Rechazar solicitud</button>
               </div>`
            : "";

        const equipmentInfo = ticket.equipment
            ? `<div class="card info-card">
                <h4>Equipo</h4>
                <p><strong>Código:</strong> ${ticket.equipment.internal_code || "—"}</p>
                <p><strong>Nombre:</strong> ${equipmentLink(ticket.equipment.id, ticket.equipment.name || "Ver ficha")}</p>
                <p><strong>Serie:</strong> ${ticket.equipment.serial_number || "—"}</p>
                <p><strong>Inventario:</strong> ${ticket.equipment.inventory_number || "—"}</p>
                <p><strong>ID:</strong> ${ticket.equipment.id}</p>
               </div>`
            : `<div class="card info-card"><h4>Equipo</h4><p>${ticket.equipment_description || "No especificado"}</p></div>`;

        const locationInfo = `
            <div class="card info-card">
                <h4>Ubicación</h4>
                <p><strong>Sede:</strong> ${ticket.equipment?.headquarter?.name || ticket.headquarter?.name || "—"}</p>
                <p><strong>Servicio:</strong> ${ticket.service?.name || ticket.equipment?.service?.name || ticket.service_name_at_report || "No especificado"}</p>
                <p><strong>Ubicación:</strong> ${ticket.location?.name || ticket.location_name_at_report || ticket.equipment?.location_name || "No especificado"}</p>
            </div>
        `;

        $("ticket-detail-content").innerHTML = `
            <div class="detail-header-row">
                <h3>${ticket.ticket_number}</h3>
                <span class="${badgeClass(ticket.status)}">${statusLabel(ticket.status)}</span>
            </div>

            <div class="detail-sections">
                ${equipmentInfo}
                ${locationInfo}
                <div class="card info-card">
                    <h4>Solicitud</h4>
                    <p><strong>Tipo:</strong> ${reportTypeLabel(ticket.report_type)}</p>
                    <p><strong>Prioridad:</strong> ${priorityLabel(ticket.priority)}</p>
                    <p><strong>Impacto clínico:</strong> ${ticket.clinical_impact}/5</p>
                    <p><strong>Solicitante:</strong> ${ticket.reporter?.full_name || ticket.reported_by || "—"}</p>
                    <p><strong>Creado:</strong> ${formatDate(ticket.created_at)} (${elapsedTime(ticket.created_at)})</p>
                </div>
                <div class="card info-card">
                    <h4>Tiempos</h4>
                    <p><strong>Aceptado:</strong> ${ticket.accepted_at ? formatDate(ticket.accepted_at) : "-"}</p>
                    <p><strong>Rechazado:</strong> ${ticket.rejected_at ? formatDate(ticket.rejected_at) : "-"}</p>
                    <p><strong>Cerrado:</strong> ${ticket.closed_at ? formatDate(ticket.closed_at) : "-"}</p>
                    <p><strong>Tiempo respuesta:</strong> ${ticket.response_time_hours != null ? ticket.response_time_hours + " h" : "-"}</p>
                </div>
            </div>

            <div class="detail-description">
                <h4>Descripción de la falla</h4>
                <p>${escapeHtml(ticket.description)}</p>
            </div>

            <section class="detail-description">
                <h4>Adjuntos</h4>
                ${renderWhatsAppPhoto(ticket) || "<p>Sin adjuntos.</p>"}
            </section>

            ${ticket.rejection_reason ? `<div class="detail-description"><h4>Motivo rechazo</h4><p>${rejectionReasonLabel(ticket.rejection_reason)}</p></div>` : ""}
            ${ticket.rejection_notes ? `<div class="detail-description"><h4>Observación rechazo</h4><p>${ticket.rejection_notes}</p></div>` : ""}

            ${triageActions}
        `;

        loadWhatsAppPhotos($("ticket-detail-content"));
        if (canTriage && isOpen) {
            $("detail-accept-btn").addEventListener("click", () => showAcceptTicketModal(ticket.id));
            $("detail-reject-btn").addEventListener("click", () => showRejectTicketModal(ticket.id));
        }

        const orders = await apiGet(`/api/tickets/${ticketId}/service-orders`);
        $("ticket-orders").innerHTML = orders.items.length
            ? orders.items.map((o) => `
                <div class="card list-item">
                    <h4>${o.order_number} <span class="${badgeClass(o.status)}">${statusLabel(o.status)}</span></h4>
                    <p>Tipo: ${reportTypeLabel(o.order_type)} | Prioridad: ${priorityLabel(o.priority || ticket.priority)}</p>
                    <p>${o.result_notes || "Sin notas de cierre"}</p>
                    <div class="order-actions">
                        ${canTriage && o.status === "pending" ? `<button class="btn start-order" data-id="${o.id}">Ver / editar orden</button>` : ""}
                        ${canTriage && o.status === "in_progress" ? `<button class="btn close-order" data-id="${o.id}">Ver y gestionar orden</button>` : ""}
                        ${!canTriage || !["pending", "in_progress"].includes(o.status)
                            ? `<button class="btn close-order" data-id="${o.id}">Ver orden</button>` : ""}
                    </div>
                </div>
            `).join("")
            : `<p class="empty">Sin órdenes de servicio</p>`;

        $("ticket-orders").querySelectorAll(".start-order").forEach((btn) => {
            btn.addEventListener("click", (e) => {
                e.stopPropagation();
                showServiceOrderModal(btn.dataset.id);
            });
        });
        $("ticket-orders").querySelectorAll(".close-order").forEach((btn) => {
            btn.addEventListener("click", (e) => {
                e.stopPropagation();
                showServiceOrderModal(btn.dataset.id);
            });
        });
    } catch (err) {
        $("ticket-detail-content").innerHTML = `<p class="error">${err.message}</p>`;
        $("ticket-orders").innerHTML = "";
    }
}

function rejectionReasonLabel(reason) {
    return {
        equipo_erroneo: "Equipo erróneo",
        sin_falla: "Inexistencia de falla",
        no_corresponde_servicio: "No corresponde al servicio",
        duplicada: "Solicitud duplicada",
        otro: "Otro",
    }[reason] || reason;
}

async function showAcceptTicketModal(ticketId) {
    try {
        restoreDefaultModalActions();
        const [ticket, staff] = await Promise.all([
            apiGet(`/api/tickets/${ticketId}`),
            apiGet("/api/staff-profiles/"),
        ]);
        const staffOptions = staff.items.length
            ? staff.items.map((p) => `<option value="${p.id}">${p.full_name}</option>`).join("")
            : "";

        const equipmentPanel = ticket.equipment
            ? `
                <div class="modal-panel">
                    <h4>Equipo</h4>
                    <p><strong>Código:</strong> ${ticket.equipment.internal_code || "—"}</p>
                    <p><strong>Nombre:</strong> ${equipmentLink(ticket.equipment.id, ticket.equipment.name || "Ver ficha")}</p>
                    <p><strong>Serie:</strong> ${ticket.equipment.serial_number || "—"}</p>
                    <p><strong>Inventario:</strong> ${ticket.equipment.inventory_number || "—"}</p>
                    <p><strong>ID:</strong> ${ticket.equipment.id}</p>
                </div>
                <div class="modal-panel">
                    <h4>Ubicación</h4>
                    <p><strong>Servicio:</strong> ${ticket.service?.name || ticket.equipment?.service?.name || ticket.service_name_at_report || "—"}</p>
                    <p><strong>Ubicación:</strong> ${ticket.location?.name || ticket.location_name_at_report || ticket.equipment?.location_name || "—"}</p>
                </div>
            `
            : `
                <div class="modal-panel">
                    <h4>Equipo</h4>
                    <p>${ticket.equipment_description || "No especificado"}</p>
                </div>
            `;

        $("modal-title").textContent = "Aceptar solicitud y generar orden de servicio";
        $("modal-body").innerHTML = `
            <form id="accept-ticket-form">
                <input type="hidden" name="ticket_id" value="${ticketId}">

                <div class="modal-summary">
                    <div class="modal-panel">
                        <h4>Ticket</h4>
                        <p><strong>Número:</strong> ${ticket.ticket_number}</p>
                        <p><strong>Creado:</strong> ${formatDate(ticket.created_at)} (${elapsedTime(ticket.created_at)})</p>
                        <p><strong>Impacto clínico:</strong> ${ticket.clinical_impact}/5</p>
                        <p><strong>Solicitante:</strong> ${ticket.reporter?.full_name || ticket.reported_by || "—"}</p>
                    </div>
                    ${equipmentPanel}
                </div>

                <div class="modal-description">
                    <h4>Descripción de la falla</h4>
                    <p>${ticket.description}</p>
                </div>

                <div class="modal-form-grid">
                    <label>Tipo de orden
                        <select class="select" name="order_type" required>
                            <option value="corrective" ${!["preventive", "installation"].includes(ticket.report_type) ? "selected" : ""}>Correctivo</option>
                            <option value="preventive" ${ticket.report_type === "preventive" ? "selected" : ""}>Preventivo</option>
                            <option value="installation" ${ticket.report_type === "installation" ? "selected" : ""}>Instalación</option>
                        </select>
                    </label>
                    <label>Prioridad
                        <select class="select" name="priority" required>
                            <option value="CRITICA" ${ticket.priority === "CRITICA" ? "selected" : ""}>Crítica</option>
                            <option value="ALTA" ${ticket.priority === "ALTA" ? "selected" : ""}>Alta</option>
                            <option value="MEDIA" ${ticket.priority === "MEDIA" ? "selected" : ""}>Media</option>
                            <option value="BAJA" ${ticket.priority === "BAJA" ? "selected" : ""}>Baja</option>
                        </select>
                    </label>
                    <label>Responsable
                        <select class="select" name="assigned_to">
                            <option value="">Sin asignar</option>
                            ${staffOptions}
                        </select>
                    </label>
                    <label class="checkbox-label">
                        <input class="checkbox" type="checkbox" name="set_equipment_out_of_service" value="true">
                        Marcar equipo como fuera de servicio
                    </label>
                </div>
            </form>
        `;
        $("modal-actions").innerHTML = `
            <button id="modal-save-triage" class="btn">Guardar</button>
            <button id="modal-start-order" class="btn btn-primary">Empezar atención</button>
        `;
        $("modal-save-triage").addEventListener("click", savePendingOrderFromAcceptModal);
        $("modal-start-order").addEventListener("click", () => acceptTicketFromModal(true));
        show($("modal"));
    } catch (err) {
        alert(err.message);
    }
}

async function savePendingOrderFromAcceptModal() {
    await acceptTicketFromModal(false);
}

async function acceptTicketFromModal(startImmediately = false) {
    const form = $("accept-ticket-form");
    const data = Object.fromEntries(new FormData(form));
    data.set_equipment_out_of_service = Boolean(data.set_equipment_out_of_service);
    data.start_immediately = startImmediately;
    if (!data.assigned_to) delete data.assigned_to;

    try {
        await apiPost(`/api/tickets/${data.ticket_id}/accept`, data);
        closeModal();
        loadTickets();
    } catch (err) {
        alert(err.message);
    }
}

function showRejectTicketModal(ticketId) {
    restoreDefaultModalActions();
    $("modal-title").textContent = "Rechazar solicitud";
    $("modal-body").innerHTML = `
        <form id="reject-ticket-form">
            <input type="hidden" name="ticket_id" value="${ticketId}">
            <label>Motivo
                <select class="select" name="reason" required>
                    <option value="equipo_erroneo">Equipo erróneo</option>
                    <option value="sin_falla">Inexistencia de falla</option>
                    <option value="no_corresponde_servicio">No corresponde al servicio</option>
                    <option value="duplicada">Solicitud duplicada</option>
                    <option value="otro">Otro</option>
                </select>
            </label>
            <label>Observación
                <textarea class="textarea" name="notes" rows="3" placeholder="Detalle del motivo"></textarea>
            </label>
        </form>
    `;
    show($("modal"));
}

async function rejectTicketFromModal() {
    const form = $("reject-ticket-form");
    const data = Object.fromEntries(new FormData(form));

    try {
        await apiPost(`/api/tickets/${data.ticket_id}/reject`, data);
        closeModal();
        loadTickets();
    } catch (err) {
        alert(err.message);
    }
}

const ORDER_PHASE_NAMES = [
    "Pendiente de disponibilidad del equipo", "En diagnóstico",
    "Equipo retirado del servicio", "En intervención",
    "Pendiente de cotización", "Pendiente de aprobación",
    "Pendiente de repuesto", "Pendiente de respuesta del proveedor",
    "Pendiente de pruebas", "En verificación",
    "Pendiente de entrega", "Entregado al servicio", "Otra",
];

// Sugerencias, no restricciones: la opción manual conserva todo el catálogo.
const ORDER_PHASE_NEXT = {
    "Pendiente de disponibilidad del equipo": ["En diagnóstico", "Equipo retirado del servicio"],
    "En diagnóstico": ["En intervención", "Pendiente de cotización", "Pendiente de repuesto", "Pendiente de respuesta del proveedor"],
    "Equipo retirado del servicio": ["En diagnóstico", "En intervención", "Pendiente de repuesto"],
    "En intervención": ["Pendiente de pruebas", "En verificación", "Pendiente de repuesto", "Pendiente de respuesta del proveedor"],
    "Pendiente de cotización": ["Pendiente de aprobación", "Pendiente de repuesto"],
    "Pendiente de aprobación": ["Pendiente de repuesto", "En intervención", "Pendiente de respuesta del proveedor"],
    "Pendiente de repuesto": ["En intervención", "Pendiente de pruebas"],
    "Pendiente de respuesta del proveedor": ["En intervención", "Pendiente de repuesto", "Pendiente de pruebas"],
    "Pendiente de pruebas": ["En verificación", "En intervención"],
    "En verificación": ["Pendiente de entrega", "En intervención"],
    "Pendiente de entrega": ["Entregado al servicio"],
};

function phaseNextOptions(name) {
    return ORDER_PHASE_NEXT[name] || [];
}

function phaseOptions(selected = "", choices = ORDER_PHASE_NAMES) {
    const names = choices.includes(selected) || !selected
        ? choices : [...choices, selected];
    return names.map((name) =>
        `<option value="${escapeHtml(name)}" ${name === selected ? "selected" : ""}>${escapeHtml(name === "Otra" ? "Otra (detallar)" : name)}</option>`
    ).join("");
}

function captureOrderSections(orderId) {
    const body = $("modal-body");
    if (body.dataset.orderId !== orderId) return null;
    return Object.fromEntries([...body.querySelectorAll("details[data-order-section]")]
        .map((section) => [section.dataset.orderSection, section.open]));
}

function restoreOrderSections(sections) {
    if (!sections) return;
    $("modal-body").querySelectorAll("details[data-order-section]").forEach((section) => {
        if (Object.hasOwn(sections, section.dataset.orderSection)) {
            section.open = sections[section.dataset.orderSection];
        }
    });
}

function syncOtherDetail(control, selected) {
    const label = control.closest("label");
    label.hidden = !selected;
    control.disabled = !selected;
    control.required = selected;
}

function syncPhaseOther(form, changed = false) {
    const select = form.elements.name;
    const notes = form.elements.notes;
    const isOther = select.value === "Otra";
    if (changed) notes.value = "";
    syncOtherDetail(notes, isOther);
}

function syncServiceOthers(form) {
    for (const [group, detail] of [["faults", "fault_other"], ["measures", "measure_other"]]) {
        const selected = [...form.querySelectorAll(`input[name="${group}"][value="other"]`)]
            .some((checkbox) => checkbox.checked);
        syncOtherDetail(form.elements[detail], selected);
    }
}

function renderOrderIssue(ticket, orderType) {
    if (!ticket) return "";
    if (orderType === "preventive") {
        return `<div class="modal-description">
            <p><strong>Solicitud vinculada:</strong> ${escapeHtml(ticket.ticket_number)}</p>
            <p><strong>Generada:</strong> ${formatDate(ticket.created_at)}</p>
        </div>`;
    }
    return `<div class="modal-description modal-issue">
        <h4>Falla reportada</h4>
        <p class="issue-description">${escapeHtml(ticket.description)}</p>
        <p><strong>Ticket:</strong> ${escapeHtml(ticket.ticket_number)}</p>
        <p><strong>Generado:</strong> ${formatDate(ticket.created_at)} (hace ${elapsedDuration(ticket.created_at)})</p>
    </div>`;
}

async function showServiceOrderModal(orderId) {
    try {
        const openSections = captureOrderSections(orderId);
        const canManage = ["admin", "biomedical_engineer", "technician"].includes(state.role);
        const [order, staff, phasesResult, documentsResult] = await Promise.all([
            apiGet(`/api/equipment-file/service-orders/${orderId}`),
            canManage ? apiGet("/api/staff-profiles/") : Promise.resolve({ items: [] }),
            apiGet(`/api/equipment-file/service-orders/${orderId}/phases`)
                .catch(() => null),
            apiGet(`/api/equipment-file/service-orders/${orderId}/documents`)
                .catch(() => null),
        ]);
        const ticket = order.ticket;
        const isPending = order.status === "pending";
        const isInProgress = order.status === "in_progress";
        const canEditPending = isPending && canManage;
        const staffOptions = (staff.items || []).map((profile) => `
            <option value="${profile.id}" ${profile.id === order.assigned_to ? "selected" : ""}>
                ${escapeHtml(profile.full_name || profile.email || "Usuario")}
            </option>
        `).join("");

        $("modal-title").textContent = `Orden de servicio ${order.order_number}`;
        $("modal-body").innerHTML = `
            <div class="modal-summary">
                <div class="modal-panel">
                    <h4>Equipo</h4>
                    <p><strong>Código:</strong> ${order.equipment?.internal_code || "—"}</p>
                    <p><strong>Nombre:</strong> ${equipmentLink(order.equipment?.id || order.equipment_id, order.equipment?.name || "Ver ficha")}</p>
                </div>
                <div class="modal-panel">
                    <h4>Orden</h4>
                    <p><strong>Tipo:</strong> ${reportTypeLabel(order.order_type)}</p>
                    <p><strong>Prioridad:</strong> ${priorityLabel(order.priority)}</p>
                    <p><strong>Estado:</strong> ${statusLabel(order.status)}</p>
                    <p><strong>Inicio:</strong> ${order.started_at ? `${formatDate(order.started_at)} (hace ${elapsedDuration(order.started_at)})` : "Aún no iniciada"}</p>
                </div>
            </div>
            ${renderOrderIssue(ticket, order.order_type)}
            <details class="collapse collapse-arrow modal-panel order-section" data-order-section="phases" open>
                <summary class="collapse-title">Fases de la atención ${phasesResult?.items?.some((phase) => !phase.ended_at) ? '<span class="badge badge-info badge-soft">En curso</span>' : ""}</summary>
                <div class="collapse-content">
                ${phasesResult ? renderOrderPhases(phasesResult.items, order.id, isInProgress && canManage) :
                    `<p>No se pudieron cargar las fases. Compruebe que se aplicó schema_fase8.sql.</p>`}
                ${isInProgress && canManage && phasesResult ? `
                    ${phasesResult.items.some((phase) => !phase.ended_at)
                        ? '<details class="order-phase-manual"><summary class="btn btn-sm btn-ghost">Elegir otra fase del catálogo completo</summary>'
                        : ""}
                    <form id="order-phase-form" class="order-phase-create-form" data-order-id="${escapeHtml(order.id)}">
                        <label>Seleccionar fase
                            <select class="select" name="name" required>
                                <option value="">Seleccione una fase…</option>
                                ${phaseOptions()}
                            </select>
                        </label>
                        <label hidden>Detalle de la fase «Otra»
                            <textarea class="textarea" name="notes" rows="2" maxlength="2000" disabled></textarea>
                        </label>
                        <button type="submit" class="btn btn-primary">Iniciar fase seleccionada</button>
                    </form>
                    ${phasesResult.items.some((phase) => !phase.ended_at) ? "</details>" : ""}
                ` : isPending ? `<p>Inicie la atención para registrar fases.</p>` : ""}
                </div>
            </details>
            ${order.order_type === "preventive" ? `
                ${renderPreventiveSection(order, isInProgress && canManage)}
            ` : ["corrective", "installation"].includes(order.order_type)
                ? renderServiceSection(order, isInProgress && canManage) : ""}
            <details class="collapse collapse-arrow modal-panel order-section" data-order-section="attachments">
                <summary class="collapse-title">Adjuntos</summary>
                <div class="collapse-content">
                ${renderWhatsAppPhoto(ticket)}
                <h4>Documentos de la orden</h4>
                <div id="order-documents-list">${documentsResult
                    ? renderOrderDocuments(documentsResult.items) : "<p>No se pudieron cargar los documentos.</p>"}</div>
                ${canManage && (isPending || isInProgress) ? `
                    ${renderDocumentUploadForm("order-document-form")}
                    <p>Los documentos aparecerán en la ficha del equipo al cerrar la orden.</p>
                ` : ""}
                </div>
            </details>
            ${canEditPending ? `
                <form id="service-order-edit-form" data-order-id="${order.id}" data-ticket-id="${order.ticket_id || ""}">
                    <div class="modal-form-grid">
                        <label>Tipo de orden
                            <select class="select" name="order_type">
                                <option value="corrective" ${order.order_type === "corrective" ? "selected" : ""}>Correctivo</option>
                                <option value="preventive" ${order.order_type === "preventive" ? "selected" : ""}>Preventivo</option>
                                <option value="installation" ${order.order_type === "installation" ? "selected" : ""}>Instalación</option>
                                ${!["corrective", "preventive", "installation"].includes(order.order_type)
                                    ? `<option value="${escapeHtml(order.order_type)}" selected disabled>${escapeHtml(reportTypeLabel(order.order_type))} (histórica)</option>`
                                    : ""}
                            </select>
                        </label>
                        <label>Prioridad
                            <select class="select" name="priority">
                                <option value="">Sin prioridad</option>
                                <option value="CRITICA" ${order.priority === "CRITICA" ? "selected" : ""}>Crítica</option>
                                <option value="ALTA" ${order.priority === "ALTA" ? "selected" : ""}>Alta</option>
                                <option value="MEDIA" ${order.priority === "MEDIA" ? "selected" : ""}>Media</option>
                                <option value="BAJA" ${order.priority === "BAJA" ? "selected" : ""}>Baja</option>
                            </select>
                        </label>
                        <label>Responsable
                            <select class="select" name="assigned_to">
                                <option value="">Sin asignar</option>
                                ${staffOptions}
                            </select>
                        </label>
                    </div>
                </form>
            ` : `
                <div class="modal-panel">
                    <p><strong>Tipo:</strong> ${reportTypeLabel(order.order_type)}</p>
                    <p><strong>Prioridad:</strong> ${priorityLabel(order.priority)}</p>
                    <p><strong>Responsable:</strong> ${staff.items?.find((profile) => profile.id === order.assigned_to)?.full_name || "Sin asignar"}</p>
                </div>
            `}
        `;
        $("modal-body").dataset.orderId = orderId;
        restoreOrderSections(openSections);
        loadWhatsAppPhotos($("modal-body"));
        const documentsPath = `/api/equipment-file/service-orders/${encodeURIComponent(orderId)}/documents`;
        bindDocumentUpload($("order-document-form"), documentsPath, async (form) => {
            const documents = await apiGet(documentsPath);
            if (form.isConnected) $("order-documents-list").innerHTML = renderOrderDocuments(documents.items);
        });

        if (canEditPending) {
            $("modal-actions").innerHTML = `
                <button id="modal-cancel" class="btn" type="button">Cancelar</button>
                <button id="order-save-changes" class="btn" type="button">Guardar cambios</button>
                <button id="order-start" class="btn btn-primary" type="button">Empezar atención</button>
            `;
            $("modal-cancel").addEventListener("click", closeModal);
            $("order-save-changes").addEventListener("click", saveServiceOrderChanges);
            $("order-start").addEventListener("click", startServiceOrderFromModal);
        } else if (isInProgress && canManage) {
            $("modal-actions").innerHTML = `
                <button id="modal-cancel" class="btn" type="button">Cerrar</button>
                <button id="order-finish" class="btn btn-primary" type="button">Terminar orden</button>
            `;
            $("modal-cancel").addEventListener("click", closeModal);
            $("order-finish").addEventListener("click", () => prepareCloseOrder(order.id, order.ticket_id, order.order_type));
        } else {
            $("modal-actions").innerHTML = `<button id="modal-cancel" class="btn" type="button">Cerrar</button>`;
            $("modal-cancel").addEventListener("click", closeModal);
        }
        $("modal-body").querySelectorAll(".order-phase-create-form").forEach((form) => {
            form.addEventListener("submit", saveOrderPhase);
            if (form.elements.notes) {
                form.elements.name.addEventListener("change", () => syncPhaseOther(form, true));
            }
        });
        $("modal-body").querySelectorAll(".order-phase-edit-form").forEach((form) => {
            form.addEventListener("submit", savePhaseCorrection);
            form.elements.name.addEventListener("change", () => syncPhaseOther(form, true));
            syncPhaseOther(form);
        });
        $("modal-body").querySelectorAll(".finish-order-phase").forEach((button) => {
            button.addEventListener("click", finishOrderPhase);
        });
        $("service-report-form")?.addEventListener("submit", saveOrderServiceReport);
        $("modal-body").querySelectorAll(".preventive-task-form").forEach((form) => {
            form.addEventListener("submit", savePreventiveTask);
        });
        $("service-report-form")?.addEventListener("change", (event) => {
            if (event.target.matches('input[value="other"]')) syncServiceOthers(event.currentTarget);
        });
        $("add-service-material")?.addEventListener("click", () => {
            $("service-materials").insertAdjacentHTML("beforeend", renderMaterialRow());
        });
        $("service-materials")?.addEventListener("click", (event) => {
            if (event.target.closest(".remove-service-material")) {
                event.target.closest(".service-material-row").remove();
            }
        });
        show($("modal"));
    } catch (err) {
        alert(err.message);
    }
}

function bindDocumentUpload(form, path, refresh) {
    if (!form) return;
    form.addEventListener("submit", (event) => saveDocument(event, path, refresh));
    form.elements.file.addEventListener("change", () => delete form.dataset.uploadId);
}

async function saveDocument(event, path, refresh) {
    event.preventDefault();
    const form = event.currentTarget;
    const button = form.querySelector('button[type="submit"]');
    if (button.disabled || !form.reportValidity()) return;
    const status = form.querySelector('[role="status"]');
    const fileInput = form.elements.file;
    const data = new FormData(form);
    if (data.get("file").size > 15 * 1024 * 1024) {
        status.textContent = "El archivo supera el límite de 15 MB.";
        return;
    }
    data.set("upload_id", form.dataset.uploadId ||= crypto.randomUUID());
    button.disabled = fileInput.disabled = true;
    status.textContent = "Subiendo documento…";
    try {
        const response = await privateFileRequest(path, {method: "POST", body: data});
        await confirmSavedResponse(response);
        form.reset();
        delete form.dataset.uploadId;
        if (form.isConnected) status.textContent = "Documento guardado.";
    } catch (err) {
        if (form.isConnected) status.textContent = err.message;
        return;
    } finally {
        button.disabled = fileInput.disabled = false;
    }
    if (!form.isConnected) return;
    try {
        await refresh(form);
    } catch {
        if (form.isConnected) status.textContent = "Documento guardado. Vuelve a abrir la vista para actualizar la lista.";
    }
}

const SERVICE_FAULTS = {
    misuse: "Mal uso", accessories: "Accesorios", mechanical: "Falla mecánica",
    hydraulic: "Falla hidráulica", electronic: "Falla electrónica",
    connections: "Conexiones", battery: "Batería", software: "Software",
    wear: "Desgaste", none: "Sin falla", other: "Otro",
};
const SERVICE_MEASURES = {
    function_test: "Prueba de funcionamiento", safety_test: "Prueba de seguridad",
    repair: "Reparación", technical_advice: "Asesoría técnica",
    adjustment: "Ajustes", connections: "Conexiones", verification: "Verificación",
    removal: "Retiro", replacement: "Cambio", other: "Otras",
};
const SERVICE_FINAL_STATUSES = {
    working: "Equipo funcionando correctamente", waiting_parts: "Equipo en espera de repuestos",
    out_of_service: "Equipo fuera de servicio", removed: "Equipo retirado del servicio",
    recommend_disposal: "Recomendación de baja", out_of_range: "Equipo fuera de rangos",
};

function renderMaterialRow(material = {}) {
    return `<div class="service-material-row">
        <input class="input" name="material_code" aria-label="Código o serial" placeholder="Código / SN" maxlength="120" value="${escapeHtml(material.code || "")}">
        <input class="input" name="material_description" aria-label="Descripción del material" placeholder="Descripción" maxlength="500" value="${escapeHtml(material.description || "")}">
        <input class="input" name="material_quantity" type="number" min="0.001" step="0.001" aria-label="Cantidad" placeholder="Cantidad" value="${escapeHtml(material.quantity || "")}">
        <input class="input" name="material_value" type="number" min="0" step="0.01" aria-label="Valor" placeholder="Valor" value="${escapeHtml(material.value ?? "")}">
        <button type="button" class="btn btn-sm remove-service-material" aria-label="Quitar material">Quitar</button>
    </div>`;
}

function renderPreventiveSection(order, canEdit) {
    const tasks = [...(order.tasks || [])].sort((a, b) => a.order_index - b.order_index);
    const protocol = order.preventive_protocol || tasks.map((task) =>
        task.source_reference?.match(/PT-GBIO-\d{2}/)?.[0]).find(Boolean);
    return `<details class="collapse collapse-arrow modal-panel order-section" data-order-section="form" open>
        <summary class="collapse-title">Formulario preventivo${protocol ? ` - ${escapeHtml(protocol)}` : ""}
            <span class="badge badge-info badge-soft">${tasks.filter((task) => task.is_completed).length}/${tasks.length}</span>
        </summary>
        <div class="collapse-content">
            ${tasks.length ? `<p>Guarde los cambios de cada actividad antes de cerrar la orden.</p>
                ${tasks.map((task) => `<form class="preventive-task-form modal-panel" data-task-id="${escapeHtml(task.id)}" data-order-id="${escapeHtml(order.id)}">
                    <strong>${escapeHtml(task.description)}</strong>
                    ${task.task_kind === "measurement"
                        ? `<label>Valor medido (${escapeHtml(task.unit || "unidad no indicada")})
                            <input class="input" name="measured_value" maxlength="120" value="${escapeHtml(task.measured_value || "")}" ${canEdit ? "" : "disabled"}></label>
                           <label><input class="checkbox" type="checkbox" name="not_applicable" ${task.result === "not_applicable" ? "checked" : ""} ${canEdit ? "" : "disabled"}> No aplica</label>`
                        : `<label>Resultado
                            <select class="select" name="result" ${canEdit ? "" : "disabled"}>
                                <option value="">Sin registrar</option>
                                ${[["pass", "Pasa"], ["fail", "Falla"], ["not_applicable", "No aplica"]].map(([value, label]) =>
                                    `<option value="${value}" ${task.result === value ? "selected" : ""}>${label}</option>`).join("")}
                            </select></label>`}
                    <label>Observaciones
                        <textarea class="textarea" name="notes" maxlength="2000" rows="2" ${canEdit ? "" : "disabled"}>${escapeHtml(task.notes || "")}</textarea>
                    </label>
                    ${canEdit ? `<button type="submit" class="btn btn-sm">Guardar actividad</button>` : ""}
                </form>`).join("")}`
                : "<p>Esta orden no tiene tareas preventivas copiadas. Configure un plan para el tipo de equipo antes de crear una nueva OS.</p>"}
        </div>
    </details>`;
}

async function savePreventiveTask(event) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    const fields = new FormData(form);
    const payload = {
        notes: fields.get("notes") || null,
        ...(fields.has("measured_value") ? {
            measured_value: fields.get("measured_value").trim() || null,
            result: fields.has("not_applicable") ? "not_applicable" : null,
        } :
            {result: fields.get("result") || null}),
    };
    try {
        await apiPatch(`/api/equipment-file/service-order-tasks/${form.dataset.taskId}`, payload);
        await showServiceOrderModal(form.dataset.orderId);
    } catch (err) {
        alert(err.message);
    }
}

function renderServiceSection(order, canEdit) {
    const report = order.service_report || {};
    const checkboxes = (choices, selected, name) => Object.entries(choices).map(([value, label]) => `
        <label class="service-choice">
            <input class="checkbox" type="checkbox" name="${name}" value="${value}" ${(selected || []).includes(value) ? "checked" : ""}>
            ${label}
        </label>
    `).join("");
    if (!canEdit) {
        const labels = (values, choices) => (values || []).map((value) => choices[value] || value).join(", ") || "—";
        return `<details class="collapse collapse-arrow modal-panel order-section" data-order-section="service" open>
            <summary class="collapse-title">Servicio</summary>
            <div class="collapse-content">
            <p><strong>Fallas detectadas:</strong> ${escapeHtml(labels(report.faults, SERVICE_FAULTS))} ${escapeHtml(report.fault_other || "")}</p>
            <p><strong>Procedimiento:</strong> ${escapeHtml(report.procedure || "—")}</p>
            <p><strong>Medidas:</strong> ${escapeHtml(labels(report.measures, SERVICE_MEASURES))} ${escapeHtml(report.measure_other || "")}</p>
            <p><strong>Materiales:</strong> ${(report.materials || []).map((m) =>
                escapeHtml(`${m.code || "—"} · ${m.description} · ${m.quantity} × ${m.value}`)).join("; ") || "—"}</p>
            <p><strong>Observaciones:</strong> ${escapeHtml(report.observations || "—")}</p>
            <p><strong>Estado final:</strong> ${escapeHtml(SERVICE_FINAL_STATUSES[report.final_status] || "Sin definir")}</p>
            </div>
        </details>`;
    }
    return `<details class="collapse collapse-arrow modal-panel order-section" data-order-section="service" open>
        <summary class="collapse-title">Servicio <span class="badge badge-ghost">Guardado progresivo</span></summary>
        <div class="collapse-content">
        <form id="service-report-form" data-order-id="${escapeHtml(order.id)}">
            <fieldset><legend>Fallas detectadas</legend><div class="service-choice-grid">${checkboxes(SERVICE_FAULTS, report.faults, "faults")}</div></fieldset>
            <label ${!(report.faults || []).includes("other") ? "hidden" : ""}>Detalle de otra falla <input class="input" name="fault_other" maxlength="1000" value="${escapeHtml(report.fault_other || "")}" ${(report.faults || []).includes("other") ? "required" : "disabled"}></label>
            <label>Procedimiento realizado <textarea class="textarea" name="procedure" rows="4" maxlength="10000">${escapeHtml(report.procedure || "")}</textarea></label>
            <fieldset><legend>Medidas aplicadas</legend><div class="service-choice-grid">${checkboxes(SERVICE_MEASURES, report.measures, "measures")}</div></fieldset>
            <label ${!(report.measures || []).includes("other") ? "hidden" : ""}>Detalle de otras medidas <input class="input" name="measure_other" maxlength="1000" value="${escapeHtml(report.measure_other || "")}" ${(report.measures || []).includes("other") ? "required" : "disabled"}></label>
            <fieldset><legend>Repuestos, insumos, materiales o consumibles</legend>
                <div id="service-materials">${(report.materials || []).map(renderMaterialRow).join("")}</div>
                <button id="add-service-material" type="button" class="btn btn-sm">Agregar material</button>
            </fieldset>
            <label>Observaciones <textarea class="textarea" name="observations" rows="3" maxlength="5000">${escapeHtml(report.observations || "")}</textarea></label>
            <label>Estado final del equipo
                <select class="select" name="final_status">
                    <option value="">Sin definir</option>
                    ${Object.entries(SERVICE_FINAL_STATUSES).map(([value, label]) =>
                        `<option value="${value}" ${report.final_status === value ? "selected" : ""}>${label}</option>`).join("")}
                </select>
            </label>
            <button type="submit" class="btn btn-primary">Guardar avance de servicio</button>
        </form>
        </div>
    </details>`;
}

async function saveOrderServiceReport(event) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    try {
        await persistServiceReport(form);
        await showServiceOrderModal(form.dataset.orderId);
    } catch (err) {
        alert(err.message);
    }
}

function readServiceReport(form) {
    const data = new FormData(form);
    const materials = [...form.querySelectorAll(".service-material-row")].map((row) => ({
        code: row.querySelector('[name="material_code"]').value.trim() || null,
        description: row.querySelector('[name="material_description"]').value.trim(),
        quantity: row.querySelector('[name="material_quantity"]').value,
        value: row.querySelector('[name="material_value"]').value,
    })).filter((row) => row.code || row.description || row.quantity || row.value);
    return {
        faults: data.getAll("faults"),
        fault_other: data.get("fault_other") || null,
        procedure: data.get("procedure") || null,
        measures: data.getAll("measures"),
        measure_other: data.get("measure_other") || null,
        materials,
        observations: data.get("observations") || null,
        final_status: data.get("final_status") || null,
    };
}

async function persistServiceReport(form) {
    if (!form.reportValidity()) throw new Error("Revise los campos del registro de servicio");
    return apiPut(`/api/equipment-file/service-orders/${form.dataset.orderId}/service-report`, readServiceReport(form));
}

async function prepareCloseOrder(orderId, ticketId, orderType) {
    try {
        const form = $("service-report-form");
        const saved = form?.dataset.orderId === orderId ? await persistServiceReport(form) : null;
        if (["corrective", "installation"].includes(orderType) &&
            (!saved?.service_report?.procedure?.trim() || !saved?.service_report?.final_status)) {
            alert("Complete el procedimiento y el estado final en Servicio antes de terminar la orden.");
            return;
        }
        showCloseOrderModal(orderId, ticketId, orderType, saved?.service_report?.final_status);
    } catch (err) {
        alert(err.message);
    }
}

function renderOrderPhases(phases, orderId, canEdit) {
    if (!phases?.length) return "<p>Aún no hay fases registradas.</p>";
    return `<ul class="timeline timeline-vertical timeline-compact order-phase-list">${phases.map((phase, index) => `
        <li class="${phase.ended_at ? "phase-finished" : "phase-active"}">
            ${index ? '<hr class="order-phase-rail">' : ""}
            <div class="timeline-middle"><span class="order-phase-dot" aria-hidden="true">${phase.ended_at ? "✓" : "●"}</span></div>
            <div class="timeline-end order-phase-card">
                <div class="order-phase-heading">
                    <strong>${escapeHtml(phase.name)}</strong>
                    <span class="badge ${phase.ended_at ? "badge-success badge-soft" : "badge-info"}">${phase.ended_at ? "Finalizada" : "En curso"}</span>
                </div>
                <div class="order-phase-times">
                    <span>Inicio: ${formatDate(phase.started_at)}</span>
                    <span>${phase.ended_at ? `Fin: ${formatDate(phase.ended_at)}` : "Fase actual"}</span>
                    <span>Duración: ${phase.ended_at
                        ? formatDurationHours((new Date(phase.ended_at) - new Date(phase.started_at)) / 3600000)
                        : elapsedDuration(phase.started_at)}</span>
                </div>
                ${phase.notes ? `<p class="order-phase-note"><strong>Detalle:</strong> ${escapeHtml(phase.notes)}</p>` : ""}
            ${canEdit ? `
                <div class="order-phase-actions">
                ${!phase.ended_at && phaseNextOptions(phase.name).length ? `
                    <details class="order-phase-continuation">
                        <summary class="btn btn-sm btn-primary">Continuar con fase relacionada</summary>
                        <form class="order-phase-create-form order-phase-continue-form" data-order-id="${escapeHtml(orderId)}">
                            <input type="hidden" name="expected_current_phase_id" value="${escapeHtml(phase.id)}">
                            <label>Siguiente fase
                                <select class="select" name="name" required>
                                    <option value="">Seleccione la siguiente fase…</option>
                                    ${phaseOptions("", phaseNextOptions(phase.name))}
                                </select>
                            </label>
                            <button type="submit" class="btn btn-primary btn-sm">Terminar fase actual e iniciar la siguiente</button>
                        </form>
                    </details>
                ` : ""}
                ${!phase.ended_at ? `<button type="button" class="btn btn-sm btn-outline finish-order-phase" data-order-id="${escapeHtml(orderId)}" data-phase-id="${escapeHtml(phase.id)}">Finalizar esta fase</button>` : ""}
                <details class="order-phase-correction">
                    <summary class="btn btn-sm btn-ghost">Corregir datos de fase</summary>
                    <form class="order-phase-edit-form" data-order-id="${escapeHtml(orderId)}" data-phase-id="${escapeHtml(phase.id)}" data-original-name="${escapeHtml(phase.name)}" data-original-notes="${escapeHtml(phase.notes || "")}">
                        <label>Fase <select class="select" name="name" required>${phaseOptions(phase.name)}</select></label>
                        <label ${phase.name !== "Otra" ? "hidden" : ""}>Detalle de la fase «Otra» <textarea class="textarea" name="notes" maxlength="2000" rows="2" ${phase.name === "Otra" ? "required" : "disabled"}>${escapeHtml(phase.notes || "")}</textarea></label>
                        <button type="submit" class="btn btn-primary btn-sm">Guardar corrección de fase</button>
                    </form>
                </details>
                </div>
            ` : ""}
            </div>
            ${index < phases.length - 1 ? '<hr class="order-phase-rail">' : ""}
        </li>
    `).join("")}</ul>`;
}

async function persistServiceReportIfOpen(orderId) {
    const form = $("service-report-form");
    if (form?.dataset.orderId === orderId) await persistServiceReport(form);
}

async function finishOrderPhase(event) {
    const button = event.currentTarget;
    try {
        await persistServiceReportIfOpen(button.dataset.orderId);
        await apiPost(`/api/equipment-file/service-orders/${button.dataset.orderId}/phases/${button.dataset.phaseId}/finish`, {});
        await showServiceOrderModal(button.dataset.orderId);
    } catch (err) {
        alert(err.message);
    }
}

function phaseCorrectionPayload(form, data) {
    if (data.name === form.dataset.originalName && data.name !== "Otra") {
        data.notes = form.dataset.originalNotes || null;
    } else {
        data.notes = data.notes || null;
    }
    return data;
}

async function savePhaseCorrection(event) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    try {
        await persistServiceReportIfOpen(form.dataset.orderId);
        const data = phaseCorrectionPayload(form, Object.fromEntries(new FormData(form)));
        await apiPatch(`/api/equipment-file/service-orders/${form.dataset.orderId}/phases/${form.dataset.phaseId}`, data);
        await showServiceOrderModal(form.dataset.orderId);
    } catch (err) {
        alert(err.message);
    }
}

async function saveOrderPhase(event) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    const data = Object.fromEntries(new FormData(form));
    try {
        await persistServiceReportIfOpen(form.dataset.orderId);
        await apiPost(`/api/equipment-file/service-orders/${form.dataset.orderId}/phases`, data);
        await showServiceOrderModal(form.dataset.orderId);
    } catch (err) {
        alert(err.message);
    }
}

async function savePendingServiceOrder() {
    const form = $("service-order-edit-form");
    const data = Object.fromEntries(new FormData(form));
    data.assigned_to = data.assigned_to || null;
    data.priority = data.priority || null;
    await apiPatch(`/api/equipment-file/service-orders/${form.dataset.orderId}`, data);
}

async function saveServiceOrderChanges() {
    try {
        await savePendingServiceOrder();
        closeModal();
        loadTickets();
        refreshEquipmentDetailIfOpen();
    } catch (err) {
        alert(err.message);
    }
}

async function startServiceOrderFromModal() {
    const form = $("service-order-edit-form");
    try {
        await savePendingServiceOrder();
        await apiPost(`/api/equipment-file/service-orders/${form.dataset.orderId}/start`, {});
        closeModal();
        loadTickets();
        refreshEquipmentDetailIfOpen();
    } catch (err) {
        alert(err.message);
    }
}

function showCloseOrderModal(orderId, ticketId, orderType, finalStatus) {
    restoreDefaultModalActions();
    $("modal-title").textContent = "Cerrar orden de servicio";
    $("modal-body").innerHTML = `
        <form id="close-order-form">
            <input type="hidden" name="order_id" value="${orderId}">
            <input type="hidden" name="ticket_id" value="${ticketId}">
            <label>Notas de cierre
                <textarea class="textarea" name="result_notes" rows="3" placeholder="Descripción del trabajo realizado"></textarea>
            </label>
            <label>
                <input class="checkbox" type="checkbox" name="set_equipment_operational" value="true"
                    ${["corrective", "installation"].includes(orderType) && finalStatus !== "working" ? "disabled" : ""}>
                Volver el equipo a operativo
            </label>
            ${["corrective", "installation"].includes(orderType) && finalStatus !== "working"
                ? "<p>Solo disponible si el estado final del servicio es «Equipo funcionando correctamente».</p>" : ""}
        </form>
    `;
    show($("modal"));
}

async function closeOrderFromModal() {
    const form = $("close-order-form");
    const data = Object.fromEntries(new FormData(form));
    data.set_equipment_operational = Boolean(data.set_equipment_operational);

    try {
        await apiPost(`/api/equipment-file/service-orders/${data.order_id}/close`, {
            result_notes: data.result_notes || "",
            close_ticket: true,
            set_equipment_operational: data.set_equipment_operational,
        });
        closeModal();
        loadTickets();
        refreshEquipmentDetailIfOpen();
    } catch (err) {
        alert(err.message);
    }
}

function refreshEquipmentDetailIfOpen() {
    if (state.currentEquipmentId && !$("page-equipment-detail").classList.contains("hidden")) {
        showEquipmentDetail(state.currentEquipmentId);
    }
}

function formatDate(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    return d.toLocaleString("es-CO", { dateStyle: "short", timeStyle: "short" });
}

function formatDurationHours(hours) {
    if (hours == null) return "—";
    if (hours < 1) return `${Math.round(hours * 60)} min`;
    if (hours < 24) return `${Math.round(hours * 10) / 10} h`;
    const days = Math.floor(hours / 24);
    const remainingHours = Math.round((hours % 24) * 10) / 10;
    return remainingHours > 0 ? `${days} d ${remainingHours} h` : `${days} d`;
}

function formatCurrentDowntime(startedAt) {
    const elapsedHours = (Date.now() - Date.parse(startedAt)) / 3600000;
    return Number.isFinite(elapsedHours) ? formatDurationHours(Math.max(0, elapsedHours)) : "—";
}

// ============================================================
// Equipment inventory
// ============================================================

function loadEquipment() {
    const search = $("equipment-search-input").value.trim();
    if (search) {
        loadEquipmentSearchResults();
        return;
    }

    updateEquipmentNav();
    const view = state.equipmentView || { level: 0 };
    if (state.equipmentTab === "by-service") {
        if (view.level === 0) loadHeadquarterCategories();
        else if (view.level === 1) loadServiceCategories(view.headquarter_id);
        else loadEquipmentItems();
    } else {
        if (view.level === 0) loadTypeCategories();
        else loadEquipmentItems();
    }
}

function setEquipmentView(view) {
    state.equipmentView = { ...view, title: buildEquipmentTitle(view) };
    updateEquipmentNav();
    loadEquipment();
}

function buildEquipmentTitle(view) {
    if (!view || view.level === 0) return "";
    if (view.tab === "by-type") {
        return view.equipment_type_name || "";
    }
    if (view.level === 1) return view.headquarter_name || "";
    return `${view.headquarter_name} · ${view.service_name}`;
}

function renderBreadcrumbs(list, items) {
    list.innerHTML = items.map((item, i) => (i === items.length - 1
        ? `<li aria-current="page">${escapeHtml(item.label)}</li>`
        : `<li><a href="#" data-crumb="${i}">${escapeHtml(item.label)}</a></li>`)).join("");
    list.querySelectorAll("a[data-crumb]").forEach((a) => {
        a.addEventListener("click", (e) => {
            e.preventDefault();
            items[Number(a.dataset.crumb)].onClick();
        });
    });
}

function openEquipmentLevel(tab, view) {
    state.equipmentTab = tab;
    state.equipmentView = view ? { ...view, title: buildEquipmentTitle(view) } : null;
    document.querySelectorAll('.tab-btn[data-group="equipment"]').forEach((b) => {
        b.classList.toggle("active", b.dataset.tab === tab);
    });
    $("equipment-search-input").value = "";
    navigate("equipment");
}

function equipmentRootCrumb(tab) {
    return { label: tab === "by-type" ? "Familias" : "Sedes", onClick: () => openEquipmentLevel(tab, null) };
}

function updateEquipmentNav() {
    const tab = state.equipmentTab;
    const view = state.equipmentView || { level: 0 };
    const items = [equipmentRootCrumb(tab)];

    if (view.level >= 1 && tab === "by-type") {
        items.push({ label: view.equipment_type_name, onClick: () => openEquipmentLevel(tab, view) });
    } else if (view.level >= 1) {
        const hqView = { level: 1, tab: "by-service", headquarter_id: view.headquarter_id, headquarter_name: view.headquarter_name };
        items.push({ label: view.headquarter_name, onClick: () => openEquipmentLevel(tab, hqView) });
    }
    if (view.level === 2) {
        items.push({ label: view.service_name, onClick: () => openEquipmentLevel(tab, view) });
    }

    renderBreadcrumbs($("equipment-crumbs"), items);
}

function renderEquipmentDetailCrumbs(e) {
    const byType = state.equipmentTab === "by-type";
    const items = byType
        ? [
            equipmentRootCrumb("by-type"),
            {
                label: e.equipment_type_name || "—",
                onClick: () => openEquipmentLevel("by-type", {
                    level: 1,
                    tab: "by-type",
                    headquarter_id: e.headquarter_id,
                    headquarter_name: e.headquarter?.name,
                    equipment_type_id: e.equipment_type_id,
                    equipment_type_name: e.equipment_type_name,
                }),
            },
        ]
        : [
            equipmentRootCrumb("by-service"),
            {
                label: e.headquarter?.name || "—",
                onClick: () => openEquipmentLevel("by-service", {
                    level: 1,
                    tab: "by-service",
                    headquarter_id: e.headquarter_id,
                    headquarter_name: e.headquarter?.name,
                }),
            },
            {
                label: e.service?.name || "—",
                onClick: () => openEquipmentLevel("by-service", {
                    level: 2,
                    tab: "by-service",
                    headquarter_id: e.headquarter_id,
                    headquarter_name: e.headquarter?.name,
                    service_id: e.service_id,
                    service_name: e.service?.name,
                }),
            },
        ];
    items.push({ label: e.internal_code, onClick: () => {} });
    renderBreadcrumbs($("equipment-detail-crumbs"), items);
}

async function loadHeadquarterCategories() {
    const container = $("equipment-content");
    container.innerHTML = "<p>Cargando sedes...</p>";

    try {
        const data = await apiGet("/api/equipment/inventory/headquarter-categories");
        container.innerHTML = data.groups.length
            ? `<div class="equipment-category-grid">${data.groups.map(equipmentHeadquarterCard).join("")}</div>`
            : `<p class="empty">No hay sedes registradas</p>`;
        container.querySelectorAll(".equipment-category-card").forEach((card) => {
            card.addEventListener("click", () => {
                const group = data.groups.find((g) => g.headquarter_id === card.dataset.headquarterId);
                if (group) {
                    setEquipmentView({
                        level: 1,
                        tab: "by-service",
                        headquarter_id: group.headquarter_id,
                        headquarter_name: group.headquarter_name,
                        title: group.headquarter_name,
                    });
                }
            });
        });
    } catch (err) {
        container.innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function loadServiceCategories(headquarterId) {
    const container = $("equipment-content");
    container.innerHTML = "<p>Cargando servicios...</p>";

    try {
        const data = await apiGet(`/api/equipment/inventory/service-categories?headquarter_id=${headquarterId}`);
        container.innerHTML = data.groups.length
            ? `<div class="equipment-category-grid">${data.groups.map(equipmentServiceCard).join("")}</div>`
            : `<p class="empty">No hay servicios en esta sede</p>`;
        container.querySelectorAll(".equipment-category-card").forEach((card) => {
            card.addEventListener("click", () => {
                const group = data.groups.find((g) => g.service_id === card.dataset.serviceId);
                if (group) {
                    setEquipmentView({
                        level: 2,
                        tab: "by-service",
                        headquarter_id: group.headquarter_id,
                        headquarter_name: group.headquarter_name,
                        service_id: group.service_id,
                        service_name: group.service_name,
                    });
                }
            });
        });
    } catch (err) {
        container.innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function loadTypeCategories() {
    const container = $("equipment-content");
    container.innerHTML = "<p>Cargando familias...</p>";

    try {
        const data = await apiGet("/api/equipment/inventory/type-categories");
        container.innerHTML = data.groups.length
            ? `<div class="equipment-category-grid">${data.groups.map(equipmentTypeCard).join("")}</div>`
            : `<p class="empty">No hay equipos registrados</p>`;
        container.querySelectorAll(".equipment-category-card").forEach((card) => {
            card.addEventListener("click", () => {
                const group = data.groups.find((g) =>
                    g.equipment_type_id === card.dataset.typeId && g.headquarter_id === card.dataset.headquarterId
                );
                if (group) {
                    setEquipmentView({
                        level: 1,
                        tab: "by-type",
                        headquarter_id: group.headquarter_id,
                        headquarter_name: group.headquarter_name,
                        equipment_type_id: group.equipment_type_id,
                        equipment_type_name: group.equipment_type_name,
                    });
                }
            });
        });
    } catch (err) {
        container.innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function loadEquipmentItems() {
    const container = $("equipment-content");
    const view = state.equipmentView;
    container.innerHTML = "<p>Cargando equipos...</p>";

    try {
        const params = new URLSearchParams({ limit: "500" });
        params.set("headquarter_id", view.headquarter_id);
        if (view.tab === "by-service") {
            params.set("service_id", view.service_id);
        } else {
            params.set("equipment_type_id", view.equipment_type_id);
        }
        const search = $("equipment-search-input").value.trim();
        if (search) params.set("search", search);
        const data = await apiGet(`/api/equipment/?${params.toString()}`);
        container.innerHTML = data.items.length
            ? `<div class="equipment-list">${data.items.map(equipmentRow).join("")}</div>`
            : `<p class="empty">No hay equipos en esta categoría</p>`;
        bindEquipmentCards();
    } catch (err) {
        container.innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function loadEquipmentSearchResults() {
    const container = $("equipment-content");
    hide($("equipment-nav"));
    container.innerHTML = "<p>Buscando...</p>";
    try {
        const params = new URLSearchParams({
            search: $("equipment-search-input").value.trim(),
            limit: "500",
        });
        const data = await apiGet(`/api/equipment/?${params.toString()}`);
        container.innerHTML = data.items.length
            ? `<div class="equipment-list">${data.items.map(equipmentRow).join("")}</div>`
            : `<p class="empty">No se encontraron equipos</p>`;
        bindEquipmentCards();
    } catch (err) {
        container.innerHTML = `<p class="error">${err.message}</p>`;
    }
}

function equipmentHeadquarterCard(group) {
    return `
        <button class="equipment-category-card" type="button" data-headquarter-id="${group.headquarter_id}">
            <strong>${group.headquarter_name}</strong>
            <span class="category-count">${group.service_count} servicios · ${group.equipment_count} equipos</span>
            <span class="category-summary">
                ${group.high_criticality_count} críticos · ${group.out_of_service_count} fuera de servicio
            </span>
            <span class="category-open">Ver servicios →</span>
        </button>
    `;
}

function equipmentServiceCard(group) {
    return `
        <button class="equipment-category-card" type="button" data-service-id="${group.service_id}">
            <strong>${group.service_name}</strong>
            <span class="category-count">${group.equipment_count} equipos</span>
            <span class="category-summary">
                ${group.high_criticality_count} críticos · ${group.out_of_service_count} fuera de servicio
            </span>
            <span class="category-open">Ver equipos →</span>
        </button>
    `;
}

function equipmentTypeCard(group) {
    return `
        <button class="equipment-category-card" type="button"
            data-headquarter-id="${group.headquarter_id}"
            data-type-id="${group.equipment_type_id}">
            <strong>${group.equipment_type_name}</strong>
            <span class="category-count">${group.equipment_count} equipos</span>
            <span class="category-summary">
                ${group.high_criticality_count} críticos · ${group.out_of_service_count} fuera de servicio
            </span>
            <span class="category-open">Ver equipos →</span>
        </button>
    `;
}

function equipmentRow(e) {
    return `
        <div class="card list-item equipment-card" data-id="${e.id}">
            <div class="equipment-row-main">
                <div class="equipment-row-info">
                    <h4>${e.internal_code} — ${e.name}</h4>
                    <p class="equipment-card-model">${[e.manufacturer, e.model].filter(Boolean).join(" · ") || "Marca/modelo no registrados"}</p>
                </div>
                <div class="equipment-row-meta">
                    <span>Serie: ${e.serial_number || "—"}</span>
                    <span>${e.equipment_type_name}</span>
                    <span>${e.location_name || e.location?.name || "—"}</span>
                </div>
            </div>
            <p>
                <span class="${badgeClass(e.operational_status)}">${equipmentStatusLabel(e.operational_status)}</span>
                <span class="${badgeClass(e.criticality)}">${priorityLabel(e.criticality?.toUpperCase())}</span>
            </p>
        </div>
    `;
}

function equipmentStatusLabel(status) {
    return statusLabel(status);
}

function bindEquipmentCards() {
    document.querySelectorAll(".equipment-card").forEach((el) => {
        el.addEventListener("click", () => showEquipmentDetail(el.dataset.id));
    });
}

async function showEquipmentDetail(equipmentId) {
    state.currentEquipmentId = equipmentId;
    document.querySelectorAll(".page").forEach((el) => hide(el));
    setActiveNav("equipment");
    setPageTitle("Ficha de equipo");
    show($("page-equipment-detail"));

    $("equipment-detail-header").innerHTML = "<p>Cargando...</p>";
    $("equipment-availability").innerHTML = "";
    $("equipment-detail-content").innerHTML = "";
    $("equipment-open-orders").innerHTML = "<p>Cargando...</p>";
    $("equipment-downtime-history").innerHTML = "<p>Cargando...</p>";
    $("equipment-documents").innerHTML = "<p>Cargando...</p>";

    try {
        const e = await apiGet(`/api/equipment/${equipmentId}`);
        const preventive = await apiGet(`/api/equipment/${equipmentId}/preventive-summary`);
        renderEquipmentDetailCrumbs(e);
        setPageTitle(`${e.internal_code} · Ficha de equipo`);

        const canCreateTicket = ["admin", "biomedical_engineer", "technician"].includes(state.role);
        const canEditEquipment = canCreateTicket;

        $("equipment-detail-header").innerHTML = `
            <div class="detail-header-row">
                <div>
                    <h2>${e.internal_code}</h2>
                    <p class="detail-header-sub">${e.name}</p>
                </div>
                <div class="detail-header-badges">
                    <span class="${badgeClass(e.operational_status)}">${equipmentStatusLabel(e.operational_status)}</span>
                    <span class="${badgeClass(e.criticality)}">${priorityLabel(e.criticality?.toUpperCase())}</span>
                </div>
            </div>
            <div class="detail-header-meta">
                <span><strong>Tipo:</strong> ${e.equipment_type_name}</span>
                <span><strong>Serie:</strong> ${e.serial_number || "—"}</span>
                <span><strong>Inventario:</strong> ${e.inventory_number || "—"}</span>
            </div>
            ${(e.is_active || canCreateTicket || canEditEquipment) ? `
                <div class="detail-header-actions">
                    ${e.is_active ? `<button type="button" class="btn" id="equipment-report-qr-btn">Ver e imprimir QR</button>` : ""}
                    ${canEditEquipment ? `<button class="btn" id="edit-equipment-btn">Editar equipo</button>` : ""}
                    ${canCreateTicket ? `<button class="btn btn-primary" id="create-ticket-from-equipment-btn">Crear solicitud de servicio</button>` : ""}
                </div>
            ` : ""}
        `;

        $("equipment-report-qr-btn")?.addEventListener("click", () => showEquipmentReportQr(e));
        if (canEditEquipment) {
            $("edit-equipment-btn").addEventListener("click", () => showEditEquipmentModal(e));
        }
        if (canCreateTicket) {
            $("create-ticket-from-equipment-btn").addEventListener("click", () => showCreateTicketFromEquipmentModal(e));
        }

        const availability = await apiGet(`/api/equipment-file/equipment/${equipmentId}/current-downtime`);
        if (availability.items.length) {
            const event = availability.items[0];
            $("equipment-availability").innerHTML = `
                <div class="detail-row availability-off">
                    <span>Disponibilidad</span>
                    <span>Fuera de servicio desde ${formatDate(event.changed_at)} · ${formatCurrentDowntime(event.changed_at)}</span>
                </div>
            `;
        } else {
            $("equipment-availability").innerHTML = `
                <div class="detail-row ${e.operational_status === "operativo" ? "availability-on" : ""}">
                    <span>Disponibilidad</span>
                    <span>${equipmentStatusLabel(e.operational_status)}</span>
                </div>
            `;
        }

        $("equipment-detail-content").innerHTML = `
            <h3>Identificación y localización</h3>
            <div class="detail-row"><span>Familia</span><span>${e.equipment_type_name}</span></div>
            <div class="detail-row"><span>Marca</span><span>${e.manufacturer || "—"}</span></div>
            <div class="detail-row"><span>Modelo</span><span>${e.model || "—"}</span></div>
            <div class="detail-row"><span>Sede</span><span>${e.headquarter?.name || "—"}</span></div>
            <div class="detail-row"><span>Servicio</span><span>${e.service?.name || "—"}</span></div>
            <div class="detail-row"><span>Ubicación</span><span>${e.location_name || e.location?.name || "—"}</span></div>
            <div class="detail-row"><span>Propiedad</span><span>${e.ownership}${e.contract_reference ? " — " + e.contract_reference : ""}</span></div>
            <div class="detail-row"><span>Adquisición / garantía</span><span>${e.acquisition_date || "—"} / ${e.warranty_end_date || "—"}</span></div>
            <h3>Condición y mantenimiento</h3>
            <div class="detail-row"><span>Calibración</span><span>${e.requires_calibration ? "Sí" : "No"}</span></div>
            <div class="detail-row"><span>Preventivos</span><span>${e.preventive_performer === "provider" ? "Proveedor" : e.preventive_performer === "biomedical" ? "Biomédica" : "No definido"}</span></div>
            <div class="detail-row"><span>Frecuencia mtto.</span><span>${e.maintenance_frequency_months ? e.maintenance_frequency_months + " meses" : "No definida"}</span></div>
            ${renderEquipmentPreventiveSummary(preventive)}
            <div class="detail-row"><span>INVIMA</span><span>${e.invima_registration || "-"}</span></div>
            <div class="detail-row"><span>Clase de riesgo</span><span>${e.invima_risk_class || "-"}</span></div>
        `;

        const [pendingOrders, inProgressOrders] = await Promise.all([
            apiGet(`/api/equipment-file/service-orders?equipment_id=${equipmentId}&status=pending`),
            apiGet(`/api/equipment-file/service-orders?equipment_id=${equipmentId}&status=in_progress`),
        ]);
        const openOrders = [...(pendingOrders.items || []), ...(inProgressOrders.items || [])];
        $("equipment-open-orders").innerHTML = openOrders.length
            ? openOrders.map((o) => `
                <div class="card list-item">
                    <h4>${escapeHtml(o.order_number)} <span class="${badgeClass(o.status)}">${statusLabel(o.status)}</span></h4>
                    <p>Tipo: ${reportTypeLabel(o.order_type)} | Prioridad: ${priorityLabel(o.priority)}</p>
                    <button type="button" class="btn btn-sm equipment-order-open" data-order-id="${escapeHtml(o.id)}" aria-label="Abrir orden ${escapeHtml(o.order_number)}">Ver y gestionar orden</button>
                </div>
            `).join("")
            : `<p class="empty">Sin órdenes abiertas</p>`;
        $("equipment-open-orders").querySelectorAll(".equipment-order-open").forEach((button) => {
            button.addEventListener("click", () => showServiceOrderModal(button.dataset.orderId));
        });

        const downtime = await apiGet(`/api/equipment-file/equipment/${equipmentId}/downtime-history`);
        $("equipment-downtime-history").innerHTML = downtime.items.length
            ? downtime.items.map((event) => {
                const duration = event.resolved_at
                    ? formatDurationHours(event.downtime_duration_hours)
                    : `En curso · ${formatCurrentDowntime(event.changed_at)}`;
                const resolved = event.resolved_at
                    ? `Resuelto ${formatDate(event.resolved_at)}`
                    : "Sin resolver";
                return `
                    <div class="card list-item">
                        <div class="downtime-row">
                            <h4>${formatDate(event.changed_at)}</h4>
                            <span class="${badgeClass('fuera_de_servicio')}">${duration}</span>
                        </div>
                        <p>${resolved}</p>
                        ${event.service_order_id ? `<p>Orden: ${event.service_order_id}</p>` : ""}
                        ${event.notes ? `<p>${event.notes}</p>` : ""}
                    </div>
                `;
            }).join("")
            : `<p class="empty">Sin paradas registradas</p>`;

        await showEquipmentDocuments(equipmentId, canEditEquipment);
    } catch (err) {
        $("equipment-detail-header").innerHTML = `<p class="error">${err.message}</p>`;
        $("equipment-availability").innerHTML = "";
        $("equipment-detail-content").innerHTML = "";
        $("equipment-open-orders").innerHTML = "";
        $("equipment-downtime-history").innerHTML = "";
        $("equipment-documents").innerHTML = "";
    }
}

async function showEquipmentReportQr(equipment) {
    restoreDefaultModalActions();
    $("modal-title").textContent = "Etiqueta de reporte por WhatsApp";
    $("modal-body").textContent = "Generando QR…";
    $("modal-actions").innerHTML = "";
    show($("modal"));
    try {
        const qr = await apiGet(`/api/equipment/${encodeURIComponent(equipment.id)}/report-qr`);
        if (!$("modal").open || $("modal-title").textContent !== "Etiqueta de reporte por WhatsApp") return;
        $("modal-body").innerHTML = `
            <section id="equipment-report-label">
                <strong>${escapeHtml(equipment.internal_code)}</strong>
                <p>${escapeHtml(equipment.name)}</p>
                <img src="data:image/svg+xml;base64,${escapeHtml(qr.image)}" width="200" height="200"
                    alt="Código QR para reportar ${escapeHtml(equipment.internal_code)} por WhatsApp">
                <p>Escanee para reportar por WhatsApp</p>
            </section>
            <a class="portal-link" href="${escapeHtml(qr.url)}" target="_blank" rel="noopener noreferrer">Abrir WhatsApp</a>`;
        $("modal-actions").innerHTML = `<button type="button" class="btn btn-primary" id="print-equipment-report-qr">Imprimir etiqueta</button>`;
        $("print-equipment-report-qr").addEventListener("click", () => window.print());
    } catch (err) {
        if ($("modal").open && $("modal-title").textContent === "Etiqueta de reporte por WhatsApp") {
            $("modal-body").textContent = err.message.replace(/^Error 503:.*$/, "El número de reportes por WhatsApp aún no está configurado.");
        }
    }
}

async function showEquipmentDocuments(equipmentId, canManage) {
    const container = $("equipment-documents");
    const encodedId = encodeURIComponent(equipmentId);
    const path = `/api/equipment-file/equipment/${encodedId}/documents`;
    container.innerHTML = `<div id="equipment-document-list"></div>${
        canManage ? renderDocumentUploadForm("equipment-document-form") : ""}`;
    const list = $("equipment-document-list");
    const refresh = async () => {
        const {items} = await apiGet(`/api/equipment-file/documents?equipment_id=${encodedId}`);
        if (!list.isConnected) return;
        list.innerHTML = items.length ? items.map((doc) => `
            <div class="card list-item">
                <h4>${escapeHtml(doc.title || doc.document_type?.name || "Documento")}</h4>
                ${doc.file_name && doc.file_name !== doc.title ? `<p>${escapeHtml(doc.file_name)}</p>` : ""}
                ${doc.service_order_id ? "<p>Adjunto de una orden cerrada</p>" : ""}
                ${renderEquipmentDocumentDownload(doc)}
                ${canManage && !doc.service_order_id ? `<button class="btn btn-sm btn-ghost" type="button"
                    data-remove-document="${escapeHtml(doc.id)}">Quitar</button>` : ""}
            </div>`).join("") : `<p class="empty">Sin documentos registrados</p>`;
    };
    list.addEventListener("click", (event) => {
        const button = event.target.closest("[data-remove-document]");
        if (!button) return;
        confirmEquipmentDocumentRemoval(
            `${path}/${encodeURIComponent(button.dataset.removeDocument)}`,
            button.closest(".list-item").querySelector("h4").textContent,
            refresh,
        );
    });
    bindDocumentUpload($("equipment-document-form"), path, refresh);
    try {
        await refresh();
    } catch (err) {
        if (list.isConnected) list.textContent = err.message;
    }
}

function confirmEquipmentDocumentRemoval(path, filename, refresh) {
    restoreDefaultModalActions();
    $("modal-title").textContent = "Quitar documento";
    $("modal-body").innerHTML = `<p>¿Quieres quitar <strong>${escapeHtml(filename)}</strong> de la ficha del equipo?</p>
        <p role="status"></p>`;
    const button = $("modal-save");
    const status = $("modal-body").querySelector('[role="status"]');
    button.textContent = "Quitar documento";
    button.className = "btn btn-error";
    button.addEventListener("click", async () => {
        button.disabled = true;
        try {
            const response = await privateFileRequest(path, {method: "DELETE"});
            await confirmSavedResponse(response);
            closeModal();
        } catch (err) {
            status.textContent = err.message;
            return;
        } finally {
            button.disabled = false;
        }
        try {
            await refresh();
        } catch (err) {
            alert(`Documento quitado. No se pudo actualizar la lista: ${err.message}`);
        }
    });
    show($("modal"));
}

function showCreateTicketFromEquipmentModal(equipment) {
    restoreDefaultModalActions();
    $("modal-title").textContent = "Crear solicitud de servicio";
    $("modal-body").innerHTML = `
        <form id="create-ticket-from-equipment-form">
            <input type="hidden" name="equipment_id" value="${equipment.id}">
            <p><strong>Equipo:</strong> ${equipment.internal_code} — ${equipment.name}</p>
            <label>Tipo de solicitud
                <select class="select" name="report_type" required>
                    <option value="corrective" selected>Correctivo</option>
                    <option value="preventive">Preventivo</option>
                    <option value="installation">Instalación / cambio de accesorios</option>
                </select>
            </label>
            <label>Descripción
                <textarea class="textarea" name="description" rows="4" placeholder="Describa la falla o el trabajo requerido" required></textarea>
            </label>
            <label>Impacto clínico
                <select class="select" name="clinical_impact" required>
                    <option value="5">5 - Muy alto</option>
                    <option value="4">4 - Alto</option>
                    <option value="3" selected>3 - Moderado</option>
                    <option value="2">2 - Bajo</option>
                    <option value="1">1 - Muy bajo</option>
                </select>
            </label>
            <label>Prioridad
                <select class="select" name="priority" required>
                    <option value="CRITICA">Crítica</option>
                    <option value="ALTA">Alta</option>
                    <option value="MEDIA" selected>Media</option>
                    <option value="BAJA">Baja</option>
                </select>
            </label>
        </form>
    `;
    show($("modal"));
}

async function createTicketFromEquipmentModal() {
    const form = $("create-ticket-from-equipment-form");
    const data = Object.fromEntries(new FormData(form));
    data.clinical_impact = parseInt(data.clinical_impact, 10);

    try {
        const ticket = await apiPost("/api/tickets/", data);
        hide($("modal"));
        navigate("tickets");
        loadTickets();
    } catch (err) {
        alert(err.message);
    }
}

async function showAddEquipmentModal() {
    restoreDefaultModalActions();
    const [options, headquarters, equipmentTypes, templates, protocolCatalog] = await Promise.all([
        apiGet("/api/equipment/options"),
        apiGet("/api/headquarters/"),
        apiGet("/api/equipment-types/"),
        apiGet("/api/equipment-file/maintenance-templates"),
        apiGet("/api/equipment-file/preventive-service-catalog"),
    ]);

    $("modal-title").textContent = "Agregar equipo";
    $("modal-body").innerHTML = `
        <form id="equipment-form" class="modal-fields">
            <label>Nombre <input class="input" type="text" name="name" required></label>
            <label>Tipo de equipo
                <select class="select" name="equipment_type_id" required>
                    <option value="">Seleccione...</option>
                    ${equipmentTypes.items.map((t) => `<option value="${t.id}">${t.name} (${t.prefix})</option>`).join("")}
                </select>
            </label>
            <label>Sede
                <select class="select" name="headquarter_id" id="equipment-headquarter" required>
                    <option value="">Seleccione...</option>
                    ${headquarters.items.map((h) => `<option value="${h.id}">${h.name}</option>`).join("")}
                </select>
            </label>
            <label>Servicio
                <select class="select" name="service_id" id="equipment-service" required disabled>
                    <option value="">Seleccione sede primero</option>
                </select>
            </label>
            <label>Plan de mtto. preventivo (opcional)
                <select class="select" name="maintenance_plan_template_id" id="equipment-plan" disabled>
                    <option value="">Seleccione servicio y tipo de equipo primero</option>
                </select>
            </label>
            <label>Ubicación <input class="input" type="text" name="location_name" placeholder="Ej. UCI, cama 4" required></label>
            <label>Criticidad
                <select class="select" name="criticality" required>
                    ${options.criticality.map((c) => `<option value="${c}">${priorityLabel(c.toUpperCase())}</option>`).join("")}
                </select>
            </label>
            <label>Estado operativo
                <select class="select" name="operational_status" required>
                    ${options.operational_status.map((s) => `<option value="${s}">${equipmentStatusLabel(s)}</option>`).join("")}
                </select>
            </label>
            <label>Propiedad
                <select class="select" name="ownership" id="equipment-ownership" required>
                    ${options.ownership.map((o) => `<option value="${o}">${o}</option>`).join("")}
                </select>
            </label>
            <label class="hidden" id="equipment-contract-label">Referencia contrato / comodato
                <input class="input" type="text" name="contract_reference">
            </label>
            <label>Marca <input class="input" type="text" name="manufacturer"></label>
            <label>Modelo <input class="input" type="text" name="model"></label>
            <label>Serie <input class="input" type="text" name="serial_number"></label>
            <label>Registro INVIMA <input class="input" type="text" name="invima_registration"></label>
            <label>Clase de riesgo INVIMA <input class="input" type="text" name="invima_risk_class"></label>
            <label>Requiere calibración
                <select class="select" name="requires_calibration">
                    <option value="false">No</option>
                    <option value="true">Sí</option>
                </select>
            </label>
            <label>Responsable de preventivos
                <select class="select" name="preventive_performer">
                    <option value="">No definido</option>
                    ${options.preventive_performer.map((p) => `<option value="${p}">${p === "biomedical" ? "Biomédica" : "Proveedor"}</option>`).join("")}
                </select>
            </label>
            <label class="hidden" id="equipment-performer-name-label">Nombre del proveedor
                <input class="input" type="text" name="preventive_performer_name">
            </label>
             <label>Frecuencia mantenimiento <input class="input" type="text" value="Cada 6 meses" disabled><input type="hidden" name="maintenance_frequency_months" value="6"></label>
        </form>
    `;

    const hqSelect = $("equipment-headquarter");
    const updatePlanChoices = () => {
        const serviceId = $("equipment-service").value;
        const typeId = $("equipment-form").querySelector('[name="equipment_type_id"]').value;
        const planSelect = $("equipment-plan");
        const matching = templates.items.filter((plan) => plan.is_active &&
            plan.service_id === serviceId && plan.equipment_type_id === typeId);
        planSelect.innerHTML = renderEquipmentPlanOptions(
            templates.items, serviceId, typeId, protocolCatalog[serviceId]?.protocol_by_type?.[typeId]);
        planSelect.disabled = !serviceId || !typeId || !matching.length;
        if (serviceId && typeId && !matching.length) {
            planSelect.innerHTML = `<option value="">No hay plan para este servicio y tipo</option>`;
        }
    };
    hqSelect.addEventListener("change", async () => {
        const hqId = hqSelect.value;
        $("equipment-service").value = "";
        $("equipment-service").disabled = true;
        updatePlanChoices();
        if (!hqId) {
            $("equipment-service").innerHTML = `<option value="">Seleccione sede primero</option>`;
            return;
        }
        const services = await apiGet(`/api/services/?headquarter_id=${hqId}`);
        if (hqSelect.value !== hqId) return;
        $("equipment-service").innerHTML = `<option value="">Seleccione...</option>` +
            services.items.map((s) => `<option value="${s.id}">${s.name}</option>`).join("");
        $("equipment-service").disabled = false;
        updatePlanChoices();
    });
    $("equipment-service").addEventListener("change", updatePlanChoices);
    $("equipment-form").querySelector('[name="equipment_type_id"]').addEventListener("change", updatePlanChoices);

    $("equipment-ownership").addEventListener("change", (e) => {
        const label = $("equipment-contract-label");
        if (e.target.value === "comodato") show(label);
        else hide(label);
    });

    $("modal-body").querySelector("[name='preventive_performer']").addEventListener("change", (e) => {
        const label = $("equipment-performer-name-label");
        if (e.target.value === "provider") show(label);
        else hide(label);
    });

    show($("modal"));
}

async function saveEquipment() {
    const form = $("equipment-form");
    if (!form.reportValidity()) return;
    const data = Object.fromEntries(new FormData(form));
    data.maintenance_plan_template_id ||= null;
    data.requires_calibration = data.requires_calibration === "true";
    data.maintenance_frequency_months = data.maintenance_frequency_months ? parseInt(data.maintenance_frequency_months, 10) : null;
    try {
        await apiPost("/api/equipment/", data);
        hide($("modal"));
        loadEquipment();
    } catch (err) {
        alert(err.message);
    }
}

async function showEditEquipmentModal(equipment) {
    restoreDefaultModalActions();
    const [options, headquarters, equipmentTypes, services] = await Promise.all([
        apiGet("/api/equipment/options"),
        apiGet("/api/headquarters/"),
        apiGet("/api/equipment-types/"),
        apiGet(`/api/services/?headquarter_id=${equipment.headquarter_id}`),
    ]);

    const selectedHq = (h) => h.id === equipment.headquarter_id ? "selected" : "";
    const selectedType = (t) => t.id === equipment.equipment_type_id ? "selected" : "";
    const selectedService = (s) => s.id === equipment.service_id ? "selected" : "";
    const selectedOption = (field, value) => equipment[field] === value ? "selected" : "";

    $("modal-title").textContent = "Editar equipo";
    $("modal-body").innerHTML = `
        <form id="equipment-edit-form" class="modal-fields" data-equipment-id="${equipment.id}">
            <label>Nombre <input class="input" type="text" name="name" value="${escapeHtml(equipment.name)}" required></label>
            <label>Tipo de equipo
                <select class="select" name="equipment_type_id" required>
                    <option value="">Seleccione...</option>
                    ${equipmentTypes.items.map((t) => `<option value="${t.id}" ${selectedType(t)}>${t.name} (${t.prefix})</option>`).join("")}
                </select>
            </label>
            <label>Sede
                <select class="select" name="headquarter_id" id="edit-equipment-headquarter" required>
                    <option value="">Seleccione...</option>
                    ${headquarters.items.map((h) => `<option value="${h.id}" ${selectedHq(h)}>${h.name}</option>`).join("")}
                </select>
            </label>
            <label>Servicio
                <select class="select" name="service_id" id="edit-equipment-service" required>
                    <option value="">Seleccione...</option>
                    ${services.items.map((s) => `<option value="${s.id}" ${selectedService(s)}>${s.name}</option>`).join("")}
                </select>
            </label>
            <label>Ubicación <input class="input" type="text" name="location_name" value="${escapeHtml(equipment.location_name || "")}" placeholder="Ej. UCI, cama 4" required></label>
            <label>Criticidad
                <select class="select" name="criticality" required>
                    ${options.criticality.map((c) => `<option value="${c}" ${selectedOption("criticality", c)}>${priorityLabel(c.toUpperCase())}</option>`).join("")}
                </select>
            </label>
            <label>Estado operativo
                <select class="select" name="operational_status" required>
                    ${options.operational_status.map((s) => `<option value="${s}" ${selectedOption("operational_status", s)}>${equipmentStatusLabel(s)}</option>`).join("")}
                </select>
            </label>
            <label>Propiedad
                <select class="select" name="ownership" id="edit-equipment-ownership" required>
                    ${options.ownership.map((o) => `<option value="${o}" ${selectedOption("ownership", o)}>${o}</option>`).join("")}
                </select>
            </label>
            <label class="${equipment.ownership === "comodato" ? "" : "hidden"}" id="edit-equipment-contract-label">Referencia contrato / comodato
                <input class="input" type="text" name="contract_reference" value="${escapeHtml(equipment.contract_reference || "")}">
            </label>
            <label>Marca <input class="input" type="text" name="manufacturer" value="${escapeHtml(equipment.manufacturer || "")}"></label>
            <label>Modelo <input class="input" type="text" name="model" value="${escapeHtml(equipment.model || "")}"></label>
            <label>Serie <input class="input" type="text" name="serial_number" value="${escapeHtml(equipment.serial_number || "")}"></label>
            <label>Número de inventario <input class="input" type="text" name="inventory_number" value="${escapeHtml(equipment.inventory_number || "")}"></label>
            <label>Registro INVIMA <input class="input" type="text" name="invima_registration" value="${escapeHtml(equipment.invima_registration || "")}"></label>
            <label>Clase de riesgo INVIMA <input class="input" type="text" name="invima_risk_class" value="${escapeHtml(equipment.invima_risk_class || "")}"></label>
            <label>Requiere calibración
                <select class="select" name="requires_calibration">
                    <option value="false" ${equipment.requires_calibration ? "" : "selected"}>No</option>
                    <option value="true" ${equipment.requires_calibration ? "selected" : ""}>Sí</option>
                </select>
            </label>
            <label>Responsable de preventivos
                <select class="select" name="preventive_performer" id="edit-equipment-preventive-performer">
                    <option value="" ${!equipment.preventive_performer ? "selected" : ""}>No definido</option>
                    ${options.preventive_performer.map((p) => `<option value="${p}" ${selectedOption("preventive_performer", p)}>${p === "biomedical" ? "Biomédica" : "Proveedor"}</option>`).join("")}
                </select>
            </label>
            <label class="${equipment.preventive_performer === "provider" ? "" : "hidden"}" id="edit-equipment-performer-name-label">Nombre del proveedor
                <input class="input" type="text" name="preventive_performer_name" value="${escapeHtml(equipment.preventive_performer_name || "")}">
            </label>
             <label>Frecuencia mantenimiento <input class="input" type="text" value="Cada 6 meses" disabled><input type="hidden" name="maintenance_frequency_months" value="6"></label>
        </form>
    `;

    $("edit-equipment-headquarter").addEventListener("change", async () => {
        const hqId = $("edit-equipment-headquarter").value;
        const newServices = await apiGet(`/api/services/?headquarter_id=${hqId}`);
        $("edit-equipment-service").innerHTML = `<option value="">Seleccione...</option>` +
            newServices.items.map((s) => `<option value="${s.id}">${s.name}</option>`).join("");
    });

    $("edit-equipment-ownership").addEventListener("change", (ev) => {
        const label = $("edit-equipment-contract-label");
        if (ev.target.value === "comodato") show(label);
        else hide(label);
    });

    $("edit-equipment-preventive-performer").addEventListener("change", (ev) => {
        const label = $("edit-equipment-performer-name-label");
        if (ev.target.value === "provider") show(label);
        else hide(label);
    });

    show($("modal"));
}

async function saveEquipmentEdit() {
    const form = $("equipment-edit-form");
    const equipmentId = form.dataset.equipmentId;
    const data = Object.fromEntries(new FormData(form));
    data.requires_calibration = data.requires_calibration === "true";
    data.maintenance_frequency_months = data.maintenance_frequency_months ? parseInt(data.maintenance_frequency_months, 10) : null;

    try {
        await apiPatch(`/api/equipment/${equipmentId}`, data);
        hide($("modal"));
        showEquipmentDetail(equipmentId);
    } catch (err) {
        alert(err.message);
    }
}

function renderEquipmentPreventiveSummary(summary) {
    const planLabel = summary.protocol || summary.plan_name;
    const protocol = planLabel && summary.plan_template_id
        ? `<a class="portal-link" href="#plan-preventivo/${encodeURIComponent(summary.plan_template_id)}" data-portal-link>${escapeHtml(planLabel)}</a>`
        : escapeHtml(planLabel || "Sin plan vinculado");
    return `<div class="detail-row"><span>Último mtto. preventivo</span><span>${escapeHtml(summary.last_maintenance_date || "Sin registrar")}</span></div>
        <div class="detail-row"><span>Próximo mtto. preventivo</span><span>${escapeHtml(summary.next_due_date || "Sin programar")}</span></div>
        <div class="detail-row"><span>Plan de mtto. vinculado</span><span>${protocol}</span></div>`;
}

function renderEquipmentPlanOptions(plans, serviceId, typeId, protocol) {
    if (!serviceId || !typeId) return `<option value="">Seleccione servicio y tipo de equipo primero</option>`;
    const matching = plans.filter((plan) => plan.is_active &&
        plan.service_id === serviceId && plan.equipment_type_id === typeId);
    return `<option value="">Sin plan preventivo</option>` +
        matching.map((plan) => `<option value="${escapeHtml(plan.id)}">${escapeHtml(plan.name)}${protocol
            ? ` · ${escapeHtml(protocol)}` : ""}</option>`).join("");
}

// ============================================================
// Configuration
// ============================================================

async function loadConfig() {
    const tab = state.configTab;
    $("config-add-btn").hidden = tab === "maintenance-templates";
    $("config-add-btn").classList.toggle("hidden", tab === "maintenance-templates");
    $("config-add-btn").textContent = "Agregar";
    if (tab === "headquarters") await loadHeadquartersConfig();
    else if (tab === "services") await loadServicesConfig();
    else if (tab === "equipment-types") await loadEquipmentTypesConfig();
    else if (tab === "maintenance-templates") await loadPreventiveTemplatesConfig();
}

async function loadPreventiveTemplatesConfig() {
    const container = $("config-content");
    container.innerHTML = "<p>Cargando planes...</p>";
    try {
        const [plans, types, services, catalog] = await Promise.all([
            apiGet("/api/equipment-file/maintenance-templates"),
            apiGet("/api/equipment-types/?limit=500"),
            apiGet("/api/services/?limit=500"),
            apiGet("/api/equipment-file/preventive-service-catalog"),
        ]);
        if (state.configTab !== "maintenance-templates") return;
        const canManage = ["admin", "biomedical_engineer", "technician"].includes(state.role);
        let view = state.preventiveConfigView;
        if (view?.planId) {
            const linkedPlan = plans.items.find((plan) => plan.id === view.planId);
            view = linkedPlan ? {serviceId: linkedPlan.service_id, typeId: linkedPlan.equipment_type_id} : null;
        }
        const service = services.items.find((item) => item.id === view?.serviceId);
        const type = types.items.find((item) => item.id === view?.typeId);
        const scope = catalog[service?.id];
        if (!service) view = null;
        else if (view.typeId && (!type || !scope?.equipment_type_ids.includes(type.id))) {
            view = {serviceId: service.id};
        }
        state.preventiveConfigView = view;
        const current = state.preventiveConfigView;
        const selectedService = services.items.find((item) => item.id === current?.serviceId);
        const selectedType = types.items.find((item) => item.id === current?.typeId);
        const plan = plans.items.find((item) =>
            item.service_id === selectedService?.id && item.equipment_type_id === selectedType?.id);
        const protocol = scope?.protocol_by_type?.[selectedType?.id] ?? null;
        const crumbs = [{label: "Servicios", onClick: () => openPreventiveConfigLevel(null)}];
        if (selectedService) crumbs.push({
            label: selectedService.name,
            onClick: () => openPreventiveConfigLevel({serviceId: selectedService.id}),
        });
        if (selectedType) crumbs.push({label: selectedType.name, onClick: () => {}});
        container.innerHTML = `<nav class="breadcrumbs" aria-label="Ruta de planes preventivos"><ul id="preventive-config-crumbs"></ul></nav>
            ${!selectedService
                ? renderPreventiveServicePanels(services.items, plans.items, catalog)
                : !selectedType
                    ? renderPreventiveTypeCards(selectedService, types.items, plans.items, catalog[selectedService.id], canManage)
                    : renderPreventivePlanDetail(selectedService, selectedType, plan, protocol, canManage)}`;
        renderBreadcrumbs($("preventive-config-crumbs"), crumbs);
        container.querySelectorAll(".preventive-service-card").forEach((card) =>
            card.addEventListener("click", () =>
                openPreventiveConfigLevel({serviceId: card.dataset.serviceId})));
        container.querySelectorAll(".preventive-type-card").forEach((card) =>
            card.addEventListener("click", () => openPreventiveConfigLevel({
                serviceId: selectedService.id,
                typeId: card.dataset.typeId,
            })));
        $("link-preventive-type")?.addEventListener("click", () =>
            showPreventiveTypeLinkModal(
                selectedService, types.items, scope?.equipment_type_ids || [], plans.items, services.items, catalog
            ));
        container.querySelectorAll(".edit-preventive-template, .create-preventive-template").forEach((button) =>
            button.addEventListener("click", () => showPreventiveTemplateModal(
                plan, selectedService, selectedType, protocol
            )));
    } catch (err) {
        container.textContent = `Error cargando planes: ${err.message}`;
    }
}

function openPreventiveConfigLevel(view) {
    state.preventiveConfigView = view;
    loadPreventiveTemplatesConfig();
}

function renderPreventiveServicePanels(services, plans, catalog) {
    return services.length ? `<div class="equipment-category-grid">${services.map((service) => {
        const scope = catalog[service.id] || {protocol: null, equipment_type_ids: []};
        const count = scope.equipment_type_ids.length;
        const configured = plans.filter((plan) => plan.service_id === service.id &&
            scope.equipment_type_ids.includes(plan.equipment_type_id)).length;
        return `<button type="button" class="equipment-category-card preventive-service-card"
            data-service-id="${escapeHtml(service.id)}">
            <strong>${escapeHtml(service.name)}</strong>
            <span class="category-count">${count} tipos vinculados · ${configured} planes</span>
            <span class="category-summary">${scope.protocol ? `Protocolo ${escapeHtml(scope.protocol)}` :
                "Sin protocolo documentado"}</span>
            <span class="category-open">Ver equipos →</span>
        </button>`;
    }).join("")}</div>` : "<p class=\"empty\">No hay servicios configurados.</p>";
}

function renderPreventiveTypeCards(service, types, plans, scope, canManage) {
    const linkedTypes = types.filter((type) => scope?.equipment_type_ids.includes(type.id));
    return `<div class="preventive-view-heading"><h3>${escapeHtml(service.name)}</h3>
        <p>${scope?.protocol ? `${escapeHtml(scope.protocol)} · Mantenimiento preventivo semestral` :
            "Mantenimiento preventivo semestral"}</p></div>
        ${canManage && service.is_active !== false ? `<div class="toolbar">
            <button type="button" class="btn btn-primary" id="link-preventive-type">Vincular tipo de equipo</button>
        </div>` : ""}
        ${linkedTypes.length ? `<div class="equipment-category-grid">${linkedTypes.map((type) => {
            const plan = plans.find((item) => item.service_id === service.id && item.equipment_type_id === type.id);
            return `<button type="button" class="equipment-category-card preventive-type-card" data-type-id="${escapeHtml(type.id)}">
                <strong>${escapeHtml(type.name)}</strong>
                <span class="category-count">${plan ? `${plan.tasks.length} actividades` : "Sin plan configurado"}</span>
                ${plan ? `<span class="category-summary">${escapeHtml(plan.name)} · ${plan.is_active ? "Activo" : "Inactivo"}</span>` : ""}
                <span class="category-open">Ver ${plan ? "tareas" : "tipo de equipo"} →</span>
            </button>`;
        }).join("")}</div>` : `<p class="empty">Este servicio aún no tiene tipos de equipo vinculados.</p>`}`;
}

function renderPreventiveTypeLinkForm(service, types, linkedIds) {
    const available = types.filter((type) => type.is_active && !linkedIds.includes(type.id));
    if (!available.length) return "<p>No hay tipos activos disponibles para vincular. Revisa el catálogo de tipos de equipo.</p>";
    return `<form id="preventive-type-link-form">
        <p>Servicio: <strong>${escapeHtml(service.name)}</strong></p>
        <label>Tipo de equipo
            <select name="equipment_type_id" class="select" required>
                <option value="">Seleccione un tipo de equipo…</option>
                ${available.map((type) => `<option value="${escapeHtml(type.id)}">${escapeHtml(type.name)}</option>`).join("")}
            </select>
        </label>
        <label hidden>Copiar plan desde otro servicio (opcional)
            <select name="source_plan_id" class="select" disabled></select>
            <small>Selecciona un plan solo si sus actividades aplican a este servicio. La copia se podrá editar por separado.</small>
        </label>
    </form>`;
}

function renderPreventivePlanCopyOptions(serviceId, typeId, plans, services, catalog) {
    const candidates = plans.filter((plan) => plan.is_active && plan.tasks.length &&
        plan.equipment_type_id === typeId && plan.service_id && plan.service_id !== serviceId);
    if (!candidates.length) return "";
    return `<option value="">Solo vincular, sin copiar plan</option>` + candidates.map((plan) => {
        const sourceService = services.find((item) => item.id === plan.service_id);
        const sourceProtocol = catalog[plan.service_id]?.protocol_by_type?.[typeId];
        const label = [sourceService?.name, plan.name, sourceProtocol].filter(Boolean).join(" · ");
        return `<option value="${escapeHtml(plan.id)}">${escapeHtml(label)}</option>`;
    }).join("");
}

function showPreventiveTypeLinkModal(service, types, linkedIds, plans, services, catalog) {
    restoreDefaultModalActions();
    $("modal-title").textContent = "Vincular tipo de equipo";
    $("modal-body").innerHTML = renderPreventiveTypeLinkForm(service, types, linkedIds);
    const form = $("preventive-type-link-form");
    const save = $("modal-save");
    save.hidden = !form;
    save.classList.toggle("hidden", !form);
    if (form) {
        const typeSelect = form.elements.equipment_type_id;
        const sourceSelect = form.elements.source_plan_id;
        typeSelect.addEventListener("change", () => {
            const options = renderPreventivePlanCopyOptions(service.id, typeSelect.value, plans, services, catalog);
            sourceSelect.innerHTML = options;
            sourceSelect.disabled = !options;
            sourceSelect.closest("label").hidden = !options;
        });
        save.textContent = "Vincular";
        save.addEventListener("click", () => form.requestSubmit());
        form.addEventListener("submit", async (event) => {
            event.preventDefault();
            const fields = new FormData(form);
            const typeId = fields.get("equipment_type_id");
            const sourcePlanId = fields.get("source_plan_id") || null;
            save.disabled = true;
            try {
                await apiPut(`/api/equipment-file/preventive-service-catalog/${encodeURIComponent(service.id)}/equipment-types/${encodeURIComponent(typeId)}`, {
                    source_plan_id: sourcePlanId,
                });
                if (sourcePlanId) state.preventiveConfigView = {serviceId: service.id, typeId};
                closeModal();
                await loadConfig();
            } catch (err) {
                alert(err.message);
            } finally {
                save.disabled = false;
            }
        });
    }
    show($("modal"));
}

function renderPreventivePlanDetail(service, type, plan, protocol, canManage) {
    return `<div class="preventive-view-heading"><h3>${escapeHtml(type.name)}</h3>
        <p>${escapeHtml(service.name)} · ${protocol ? escapeHtml(protocol) : "Sin protocolo"} · Cada 6 meses</p></div>
        ${plan ? `<section class="card card-border preventive-plan-detail"><div class="card-body">
            <div class="preventive-detail-heading"><div><h4 class="card-title">${escapeHtml(plan.name)}</h4>
                <p>${plan.is_active ? "Plan activo" : "Plan inactivo"} · ${plan.tasks.length} actividades</p></div>
                ${canManage ? `<button type="button" class="btn btn-primary edit-preventive-template"
                    data-id="${escapeHtml(plan.id)}" data-type-id="${escapeHtml(type.id)}">Editar plan</button>` : ""}</div>
            ${plan.description ? `<p>${escapeHtml(plan.description)}</p>` : ""}
            <ol class="preventive-detail-tasks">${[...plan.tasks].sort((a, b) =>
                a.order_index - b.order_index).map((task) => `<li>
                <strong>${escapeHtml(task.description)}</strong>
                ${task.task_kind === "measurement" ? `<span>Valor a registrar: ${escapeHtml(task.unit || "—")}</span>` : ""}
            </li>`).join("")}</ol>
            <p>Las observaciones se registran al ejecutar cada actividad en la orden de servicio.</p>
        </div></section>` : `<div class="card card-border preventive-plan-detail"><div class="card-body">
            <p>Aún no hay un plan para este tipo de equipo en ${escapeHtml(service.name)}.</p>
            ${canManage && service.is_active !== false && type.is_active !== false ? `<button type="button" class="btn btn-primary create-preventive-template"
                data-type-id="${escapeHtml(type.id)}">Crear plan</button>` : ""}
        </div></div>`}`;
}

function renderTemplateTaskRow(task = {}) {
    return `<div class="modal-panel template-task-row"${task.source_reference
        ? ` data-source-reference="${escapeHtml(task.source_reference)}"` : ""}>
        <label>Actividad <textarea class="textarea" name="description" required maxlength="2000" rows="2">${escapeHtml(task.description || "")}</textarea></label>
        <label>Tipo <select class="select" name="task_kind">
            <option value="verification" ${task.task_kind !== "measurement" ? "selected" : ""}>Verificación (pasa/falla/no aplica)</option>
            <option value="measurement" ${task.task_kind === "measurement" ? "selected" : ""}>Medición (registrar valor)</option>
        </select></label>
        <label>Unidad de medida <input class="input" name="unit" maxlength="60" value="${escapeHtml(task.unit || "")}" ${task.task_kind === "measurement" ? "required" : "disabled"}></label>
        <button type="button" class="btn btn-sm remove-template-task">Quitar actividad</button>
    </div>`;
}

function renderTemplateEditor(plan, service, type, protocol) {
    return `<form id="preventive-template-form" data-template-id="${escapeHtml(plan?.id || "")}">
        <label>Nombre del plan <input class="input" name="name" required maxlength="200" value="${escapeHtml(plan?.name || "")}"></label>
        <p>Tipo de equipo: <strong>${escapeHtml(type.name)}</strong></p>
        <input type="hidden" name="equipment_type_id" value="${escapeHtml(type.id)}">
        <p>Servicio: <strong>${escapeHtml(service.name)}</strong></p>
        <input type="hidden" name="service_id" value="${escapeHtml(service.id)}">
        <p>Protocolo: <strong>${escapeHtml(protocol || "Sin protocolo documentado")}</strong></p>
        <input type="hidden" name="protocol" value="${escapeHtml(protocol || "")}">
        <p>Frecuencia: <strong>cada 6 meses</strong></p>
        <input type="hidden" name="default_frequency_months" value="6">
        <label>Descripción / alcance <textarea class="textarea" name="description" rows="2">${escapeHtml(plan?.description || "")}</textarea></label>
        <label><input class="checkbox" type="checkbox" name="is_active" ${plan?.is_active !== false ? "checked" : ""}> Plan activo</label>
        <h4>Actividades del checklist</h4>
        <div id="template-task-rows">${(plan?.tasks?.length ? plan.tasks : [{}]).map(renderTemplateTaskRow).join("")}</div>
        <button type="button" class="btn btn-sm" id="add-template-task">Agregar actividad</button>
    </form>`;
}

async function showPreventiveTemplateModal(plan, service, type, protocol) {
    restoreDefaultModalActions();
    $("modal-title").textContent = plan ? "Editar plan preventivo" : "Agregar plan preventivo";
    $("modal-body").innerHTML = renderTemplateEditor(plan, service, type, protocol);
    $("add-template-task").addEventListener("click", () =>
        $("template-task-rows").insertAdjacentHTML("beforeend", renderTemplateTaskRow()));
    $("template-task-rows").addEventListener("click", (event) => {
        if (event.target.closest(".remove-template-task")) {
            event.target.closest(".template-task-row").remove();
        }
    });
    $("template-task-rows").addEventListener("change", (event) => {
        if (event.target.name === "task_kind") {
            const unit = event.target.closest(".template-task-row").querySelector('[name="unit"]');
            unit.disabled = event.target.value !== "measurement";
            unit.required = !unit.disabled;
            if (unit.disabled) unit.value = "";
        }
    });
    show($("modal"));
}

function serializePreventiveTaskRow(row, index, protocol) {
    return {
        description: row.querySelector('[name="description"]').value.trim(),
        task_kind: row.querySelector('[name="task_kind"]').value,
        unit: row.querySelector('[name="unit"]').disabled ? null : row.querySelector('[name="unit"]').value.trim(),
        source_reference: row.dataset.sourceReference || protocol || null,
        order_index: index,
    };
}

async function savePreventiveTemplate() {
    const form = $("preventive-template-form");
    if (!form.reportValidity()) return;
    const fields = new FormData(form);
    const tasks = [...form.querySelectorAll(".template-task-row")].map((row, index) =>
        serializePreventiveTaskRow(row, index, fields.get("protocol")));
    if (!tasks.length) return alert("Agregue al menos una actividad");
    const payload = {
        name: fields.get("name").trim(), equipment_type_id: fields.get("equipment_type_id") || form.querySelector('[name="equipment_type_id"]').value,
        service_id: fields.get("service_id") || null,
        default_frequency_months: 6, is_active: fields.has("is_active"),
        description: fields.get("description") || null, tasks,
    };
    try {
        if (form.dataset.templateId) {
            await apiPut(`/api/equipment-file/maintenance-templates/${form.dataset.templateId}`, payload);
        } else {
            await apiPost("/api/equipment-file/maintenance-templates", payload);
        }
        closeModal();
        await loadConfig();
    } catch (err) {
        alert(err.message);
    }
}

async function loadHeadquartersConfig() {
    const container = $("config-content");
    container.innerHTML = "<p>Cargando...</p>";
    try {
        const data = await apiGet("/api/headquarters/");
        container.innerHTML = data.items.length
            ? data.items.map((h) => `
                <div class="card list-item config-item" data-id="${h.id}" data-type="headquarters">
                    <h4>${h.name}</h4>
                    <p>${h.is_active ? "Activo" : "Inactivo"}</p>
                </div>
            `).join("")
            : `<p class="empty">No hay sedes configuradas</p>`;
    } catch (err) {
        container.innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function loadServicesConfig() {
    const container = $("config-content");
    container.innerHTML = "<p>Cargando...</p>";
    try {
        const data = await apiGet("/api/services/");
        container.innerHTML = data.items.length
            ? data.items.map((s) => `
                <div class="card list-item config-item" data-id="${s.id}" data-type="services">
                    <h4>${s.name}</h4>
                    <p>${s.headquarter?.name || ""}</p>
                </div>
            `).join("")
            : `<p class="empty">No hay servicios configurados</p>`;
    } catch (err) {
        container.innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function loadEquipmentTypesConfig() {
    const container = $("config-content");
    container.innerHTML = "<p>Cargando...</p>";
    try {
        const data = await apiGet("/api/equipment-types/");
        container.innerHTML = data.items.length
            ? data.items.map((t) => `
                <div class="card list-item config-item" data-id="${t.id}" data-type="equipment-types">
                    <h4>${t.name}</h4>
                    <p>Prefijo: ${t.prefix} | Siguiente: ${t.next_sequence}</p>
                </div>
            `).join("")
            : `<p class="empty">No hay tipos de equipo configurados</p>`;
    } catch (err) {
        container.innerHTML = `<p class="error">${err.message}</p>`;
    }
}

async function showConfigAddModal() {
    restoreDefaultModalActions();
    const tab = state.configTab;
    if (tab === "maintenance-templates") return;
    $("modal-title").textContent = tab === "headquarters" ? "Agregar sede" :
        tab === "services" ? "Agregar servicio" :
        "Agregar tipo de equipo";

    let body = "";
    if (tab === "headquarters") {
        body = `<form id="config-form"><label>Nombre <input class="input" type="text" name="name" required></label></form>`;
    } else if (tab === "equipment-types") {
        body = `
            <form id="config-form">
                <label>Nombre <input class="input" type="text" name="name" required></label>
                <label>Prefijo (2-10 caracteres) <input class="input" type="text" name="prefix" required minlength="2" maxlength="10"></label>
            </form>
        `;
    } else if (tab === "services") {
        const headquarters = await apiGet("/api/headquarters/");
        const select = `<select class="select" name="headquarter_id" required>
            <option value="">Seleccione...</option>
            ${headquarters.items.map((h) => `<option value="${h.id}">${h.name}</option>`).join("")}
        </select>`;
        body = `<form id="config-form">
            <label>Nombre <input class="input" type="text" name="name" required></label>
            <label>Sede ${select}</label>
        </form>`;
    }

    $("modal-body").innerHTML = body;
    show($("modal"));
}

async function saveConfigItem() {
    const form = $("config-form");
    const data = Object.fromEntries(new FormData(form));
    if (data.prefix) data.prefix = data.prefix.toUpperCase();
    const tab = state.configTab;
    const path = tab === "headquarters" ? "/api/headquarters/" :
        tab === "services" ? "/api/services/" :
        "/api/equipment-types/";
    try {
        await apiPost(path, data);
        hide($("modal"));
        loadConfig();
    } catch (err) {
        alert(err.message);
    }
}

// ============================================================
// Event listeners
// ============================================================

document.addEventListener("click", (event) => {
    const link = event.target.closest("a[data-portal-link]");
    if (!link) return;
    // A link inside a monitor row must not open the row's ticket or order.
    event.stopPropagation();
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (openPortalLink(link.hash)) event.preventDefault();
}, true);

document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-download-document]");
    if (button) downloadEquipmentDocument(button);
});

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

$("crumb-monitor").addEventListener("click", (e) => {
    e.preventDefault();
    navigate("tickets");
});

$("add-equipment-btn").addEventListener("click", () => showAddEquipmentModal());

$("equipment-search-btn").addEventListener("click", () => loadEquipment());
$("equipment-search-input").addEventListener("keyup", (e) => {
    if (e.key === "Enter") loadEquipment();
});

document.querySelectorAll('.tab-btn[data-group="equipment"]').forEach((btn) => {
    btn.addEventListener("click", () => {
        document.querySelectorAll('.tab-btn[data-group="equipment"]').forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.equipmentTab = btn.dataset.tab;
        state.equipmentView = null;
        $("equipment-search-input").value = "";
        loadEquipment();
    });
});

document.querySelectorAll('.tab-btn[data-group="config"]').forEach((btn) => {
    btn.addEventListener("click", () => {
        document.querySelectorAll('.tab-btn[data-group="config"]').forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        if (state.configTab !== btn.dataset.tab) state.preventiveConfigView = null;
        state.configTab = btn.dataset.tab;
        loadConfig();
    });
});



const DEFAULT_MODAL_ACTIONS = `
        <button id="modal-cancel" class="btn">Cancelar</button>
        <button id="modal-save" class="btn btn-primary">Guardar</button>
`;

function restoreDefaultModalActions() {
    const actions = $("modal-actions");
    if (!actions) return;
    actions.innerHTML = DEFAULT_MODAL_ACTIONS;
    // Re-bind porque al reemplazar innerHTML se pierden los listeners
    $("modal-cancel")?.addEventListener("click", closeModal);
    $("modal-save")?.addEventListener("click", () => {
        if ($("equipment-form")) saveEquipment();
        else if ($("equipment-edit-form")) saveEquipmentEdit();
        else if ($("config-form")) saveConfigItem();
        else if ($("preventive-template-form")) savePreventiveTemplate();
        else if ($("reject-ticket-form")) rejectTicketFromModal();
        else if ($("create-ticket-from-equipment-form")) createTicketFromEquipmentModal();
        else if ($("close-order-form")) closeOrderFromModal();
    });
}

function closeModal() {
    restoreDefaultModalActions();
    hide($("modal"));
}

$("modal-close").addEventListener("click", closeModal);
$("modal-cancel").addEventListener("click", closeModal);
$("modal").addEventListener("close", () => {
    if (!$("modal").open) restoreDefaultModalActions();
});
$("modal-save").addEventListener("click", () => {
    if ($("equipment-form")) saveEquipment();
    else if ($("equipment-edit-form")) saveEquipmentEdit();
    else if ($("config-form")) saveConfigItem();
    else if ($("preventive-template-form")) savePreventiveTemplate();
    else if ($("reject-ticket-form")) rejectTicketFromModal();
    else if ($("create-ticket-from-equipment-form")) createTicketFromEquipmentModal();
    else if ($("close-order-form")) closeOrderFromModal();
});

$("config-add-btn").addEventListener("click", () => {
    if (!(state.configTab === "maintenance-templates"
        ? ["admin", "biomedical_engineer", "technician"].includes(state.role)
        : ["admin", "biomedical_engineer"].includes(state.role))) {
        alert("No tiene permiso para gestionar esta configuración.");
        return;
    }
    showConfigAddModal();
});

const THEME_STORAGE_KEY = "portal-theme";
const DEFAULT_THEME = "clinico-light";

function applyTheme(theme) {
    const dark = theme === "clinico-dark";
    document.documentElement.dataset.theme = theme;
    localStorage.setItem(THEME_STORAGE_KEY, theme);
    $("icon-sun").classList.toggle("hidden", dark);
    $("icon-moon").classList.toggle("hidden", !dark);
}

applyTheme(localStorage.getItem(THEME_STORAGE_KEY) || DEFAULT_THEME);

$("theme-toggle").addEventListener("click", () => {
    applyTheme(document.documentElement.dataset.theme === "clinico-dark" ? "clinico-light" : "clinico-dark");
});

init();
