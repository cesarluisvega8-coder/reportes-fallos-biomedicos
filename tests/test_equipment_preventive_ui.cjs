const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("static/app.js", "utf8");
const start = source.indexOf("// Equipment inventory");
const end = source.indexOf("// Configuration", start);
const context = vm.createContext({
    escapeHtml: (value) => String(value).replaceAll("&", "&amp;").replaceAll('"', "&quot;").replaceAll("<", "&lt;"),
});
vm.runInContext(source.slice(start, end), context);

test("current downtime uses the start time and displays hours or days as appropriate", () => {
    const now = Date.parse("2026-11-30T12:00:00Z");
    const durationContext = vm.createContext({
        Date: class extends Date { static now() { return now; } },
    });
    vm.runInContext(source.slice(source.indexOf("function formatDurationHours("), end), durationContext);
    assert.equal(durationContext.formatCurrentDowntime("2026-11-30T09:30:00Z"), "2.5 h");
    assert.equal(durationContext.formatCurrentDowntime("2026-11-28T07:00:00Z"), "2 d 5 h");
});

test("only active plans matching selected service and type are offered, with no plan as an option", () => {
    const plans = [
        {id: "p1", name: "Monitor UCI", service_id: "uci", equipment_type_id: "monitor", is_active: true},
        {id: "p2", name: "Monitor Urgencias", service_id: "urg", equipment_type_id: "monitor", is_active: true},
        {id: "p3", name: "Bomba UCI", service_id: "uci", equipment_type_id: "bomba", is_active: true},
        {id: "p4", name: "Monitor antiguo", service_id: "uci", equipment_type_id: "monitor", is_active: false},
    ];
    const html = context.renderEquipmentPlanOptions(plans, "uci", "monitor", "PT-GBIO-09");
    assert.match(html, /Sin plan preventivo/);
    assert.match(html, /value="p1"/);
    assert.match(html, /PT-GBIO-09/);
    assert.doesNotMatch(html, /p2|p3|p4/);
    assert.doesNotMatch(context.renderEquipmentPlanOptions(plans, "uci", "", "PT-GBIO-09"), /value="p1"/);
});

test("equipment file shows last completed preventive, next due date and linked protocol", () => {
    const html = context.renderEquipmentPreventiveSummary({
        protocol: "PT-GBIO-09", last_maintenance_date: "2026-11-01",
        next_due_date: "2027-05-01", plan_template_id: "plan-uci",
    });
    assert.match(html, /Último mtto\./);
    assert.match(html, /2026-11-01/);
    assert.match(html, /Próximo mtto\./);
    assert.match(html, /2027-05-01/);
    assert.match(html, /PT-GBIO-09/);
    assert.match(html, /<a[^>]+href="#plan-preventivo\/plan-uci"[^>]*>PT-GBIO-09<\/a>/);
    const empty = context.renderEquipmentPreventiveSummary({
        protocol: null, last_maintenance_date: null, next_due_date: null,
    });
    assert.match(empty, /Sin plan vinculado/);
    assert.match(empty, /Sin registrar/);
    assert.match(empty, /Sin programar/);
});
