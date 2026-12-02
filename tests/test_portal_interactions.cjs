const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("static/app.js", "utf8");

test("monitor links linked equipment and translates order types and statuses", () => {
    const context = vm.createContext({ document: {} });
    vm.runInContext(source.slice(0, source.indexOf("async function init()")), context);
    vm.runInContext(source.slice(source.indexOf("function reportTypeLabel("), source.indexOf("function elapsedTime(")), context);
    context.elapsedTime = () => "1 min";
    const equipment = {id: "eq1", name: "Monitor", internal_code: "MSV-001"};
    const orders = context.renderOrdersTable([{id: "os1", equipment, order_type: "preventive", status: "in_progress"}]);
    assert.match(orders, /href="#ficha-equipo\/eq1"[^>]*>MSV-001 — Monitor<\/a>/);
    assert.match(orders, />Preventivo</);
    assert.match(orders, />En atención</);
    assert.doesNotMatch(orders, /in_progress/);
    const tickets = context.renderTicketsTable([
        {id: "t1", equipment, status: "ABIERTO"},
        {id: "t2", equipment_description: "Equipo sin vincular", status: "ABIERTO"},
    ]);
    assert.match(tickets, /href="#ficha-equipo\/eq1"[^>]*>Monitor<\/a>/);
    assert.match(tickets, /<td>Equipo sin vincular<\/td>/);
    assert.match(tickets, />Abierta</);
});

test("successful writes announce saving and failed writes do not", async () => {
    const feedback = [{textContent: ""}, {textContent: ""}];
    let ok = false;
    const context = vm.createContext({
        document: {querySelectorAll: () => feedback},
        clearTimeout: () => {},
        setTimeout: () => 1,
        fetch: async () => ({
            ok, status: ok ? 200 : 400, text: async () => "Error", json: async () => ({}),
        }),
    });
    vm.runInContext(source.slice(0, source.indexOf("async function loadDashboard()")), context);
    await assert.rejects(context.apiPatch("/api/equipment/eq1", {}));
    assert.equal(feedback[0].textContent, "");
    ok = true;
    await context.apiPatch("/api/equipment/eq1", {});
    assert.equal(feedback[0].textContent, "Cambios guardados.");
    assert.equal(feedback[1].textContent, "Cambios guardados.");
});
