const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("static/app.js", "utf8");
const start = source.indexOf("const ORDER_PHASE_NAMES =");
const end = source.indexOf("async function savePendingServiceOrder()", start);
const context = vm.createContext({
    escapeHtml: (text) => String(text).replaceAll("&", "&amp;").replaceAll('"', "&quot;").replaceAll("<", "&lt;"),
    formatDate: (iso) => iso,
    formatDurationHours: (hours) => `${hours} h`,
    elapsedDuration: () => "1 h",
    $: (id) => context.body,
});
vm.runInContext(source.slice(start, end), context);
const render = (expression) => vm.runInContext(expression, context);

test("finished and active phases have distinct status and correction uses the same catalog", () => {
    const html = render(`renderOrderPhases([
        {id:"p1",name:"En diagnóstico",notes:null,started_at:"2026-11-16T10:00:00Z",ended_at:"2026-11-16T11:00:00Z"},
        {id:"p2",name:"Otra",notes:"Esperando acceso",started_at:"2026-11-16T11:00:00Z",ended_at:null}
    ], "os1", true)`);
    assert.match(html, /Finalizada/);
    assert.match(html, /En curso/);
    assert.match(html, /<select[^>]*name="name"/);
    assert.doesNotMatch(html, /<input[^>]*name="name"/);
    assert.match(html, /value="En diagnóstico"/);
    assert.match(html, /value="Otra"/);
});

test("phase history stays on one side of the timeline in the narrow modal", () => {
    const html = render(`renderOrderPhases([
        {id:"p1",name:"En diagnóstico",notes:null,started_at:"2026-11-16T10:00:00Z",ended_at:"2026-11-16T11:00:00Z"},
        {id:"p2",name:"En intervención",notes:null,started_at:"2026-11-16T11:00:00Z",ended_at:null}
    ], "os1", false)`);
    assert.match(html, /class="timeline timeline-vertical timeline-compact/);
    assert.equal((html.match(/timeline-end order-phase-card/g) || []).length, 2);
});

test("service details are conditional on their respective Otro selections", () => {
    const html = render(`renderServiceSection({
        id:"os1",service_report:{faults:["other"],fault_other:"Cable",
        measures:["repair"],measure_other:null,materials:[]}
    }, true)`);
    assert.match(html, /name="fault_other"[^>]*required/);
    assert.match(html, /name="measure_other"/);
    assert.match(html, /<label hidden>Detalle de otras medidas <input[^>]*disabled/);
});

test("collapsible sections preserve their open state when re-rendered", () => {
    const sections = [
        {dataset: {orderSection: "phases"}, open: false},
        {dataset: {orderSection: "service"}, open: true},
    ];
    context.body = {
        dataset: {orderId: "os1"},
        querySelectorAll: () => sections,
    };
    const state = render(`captureOrderSections("os1")`);
    sections[0].open = true;
    sections[1].open = false;
    context.restoreState = state;
    render("restoreOrderSections(restoreState)");
    assert.equal(sections[0].open, false);
    assert.equal(sections[1].open, true);
    assert.equal(render(`captureOrderSections("different")`), null);
});

test("the Otra phase detail is shown only when selected", () => {
    const notes = {value: "", disabled: true, required: false, closest: () => label};
    const label = {hidden: true};
    const form = {elements: {name: {value: "Otra"}, notes}};
    context.form = form;
    render("syncPhaseOther(form)");
    assert.equal(label.hidden, false);
    assert.equal(notes.required, true);
    form.elements.name.value = "En intervención";
    notes.value = "Temporal";
    render("syncPhaseOther(form, true)");
    assert.equal(label.hidden, true);
    assert.equal(notes.value, "");
});

test("correcting an unchanged catalog phase does not erase its old detail", () => {
    context.correction = {
        dataset: {originalName: "En diagnóstico", originalNotes: "Registro histórico"},
    };
    const result = render(`phaseCorrectionPayload(correction, {name:"En diagnóstico"})`);
    assert.equal(result.notes, "Registro histórico");
});

test("service Otro details toggle independently for faults and measures", () => {
    const faultLabel = {hidden: true};
    const measureLabel = {hidden: true};
    const fault = {closest: () => faultLabel};
    const measure = {closest: () => measureLabel};
    const form = {
        elements: {fault_other: fault, measure_other: measure},
        querySelectorAll: (selector) => [{checked: selector.includes('name="faults"')}],
    };
    context.form = form;
    render("syncServiceOthers(form)");
    assert.equal(faultLabel.hidden, false);
    assert.equal(fault.required, true);
    assert.equal(measureLabel.hidden, true);
    assert.equal(measure.disabled, true);
});

test("continuing a quotation offers approval or parts but not diagnosis", () => {
    const html = render(`renderOrderPhases([
        {id:"p1",name:"Pendiente de cotización",notes:null,started_at:"2026-11-16T10:00:00Z",ended_at:null}
    ], "os1", true)`);
    const continueForm = html.match(/<form class="[^"]*order-phase-continue-form"[\s\S]*?<\/form>/)?.[0];
    assert.ok(continueForm);
    assert.match(continueForm, /value="Pendiente de aprobación"/);
    assert.match(continueForm, /value="Pendiente de repuesto"/);
    assert.doesNotMatch(continueForm, /value="En diagnóstico"/);
    assert.match(continueForm, /name="expected_current_phase_id" value="p1"/);
    assert.match(html, /Finalizar esta fase/);
});

test("unknown historical phase has no guided continuation but retains manual choices", () => {
    const html = render(`renderOrderPhases([
        {id:"p1",name:"Fase histórica",notes:null,started_at:"2026-11-16T10:00:00Z",ended_at:null}
    ], "os1", true)`);
    assert.doesNotMatch(html, /order-phase-continue-form/);
    assert.match(html, /Finalizar esta fase/);
    assert.equal(render(`phaseNextOptions("Fase histórica").length`), 0);
});

test("preventive form shows measurement value and observations without approval control", () => {
    const html = render(`renderPreventiveSection({
        id:"os1",status:"in_progress",tasks:[
            {id:"task1",description:"Medir SpO₂",task_kind:"measurement",unit:"%",measured_value:"97.4",notes:"Simulador",result:null,source_reference:"PT-GBIO-09 p.3"},
            {id:"task2",description:"Revisar cable",task_kind:"verification",unit:null,result:"pass",notes:""}
        ]
    }, true)`);
    assert.match(html, /Medir SpO₂/);
    assert.match(html, /name="measured_value"[^>]*value="97.4"/);
    assert.match(html, /name="notes"/);
    const measurement = html.match(/data-task-id="task1"[\s\S]*?<\/form>/)?.[0];
    assert.ok(measurement);
    assert.doesNotMatch(measurement, /<select[^>]*name="result"/);
    assert.match(html, /name="result"/);
    assert.doesNotMatch(html, /Checklist copiado al crear la OS/);
    assert.doesNotMatch(html, /Registrar el dato no implica aprobar/);
    assert.match(html, /Guarde los cambios de cada actividad antes de cerrar/);
    assert.match(html, /Formulario preventivo - PT-GBIO-09/);
    assert.doesNotMatch(html, /Fuente:|badge-ghost">Medición|badge-ghost">Verificación/);
});

test("preventive order omits reported fault while retaining ticket reference", () => {
    const ticket = {description: "Pantalla rota", ticket_number: "T-123",
                    created_at: "2026-11-17T10:00:00Z"};
    context.ticket = ticket;
    const preventive = render(`renderOrderIssue(ticket, "preventive")`);
    assert.doesNotMatch(preventive, /Falla reportada|Pantalla rota/);
    assert.match(preventive, /T-123/);
    const corrective = render(`renderOrderIssue(ticket, "corrective")`);
    assert.match(corrective, /Falla reportada/);
    assert.match(corrective, /Pantalla rota/);
});
