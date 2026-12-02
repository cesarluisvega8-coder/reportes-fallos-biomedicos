const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("static/app.js", "utf8");
const start = source.indexOf("// Configuration");
const end = source.indexOf("// Event listeners", start);
const context = vm.createContext({
    state: {configTab: "maintenance-templates", role: "technician"},
    escapeHtml: (s) => String(s).replaceAll("&", "&amp;").replaceAll('"', "&quot;").replaceAll("<", "&lt;"),
    $: () => ({}),
});
vm.runInContext(source.slice(start, end), context);

test("template editor fixes service and selected type without asking for either again", () => {
    const html = vm.runInContext(`renderTemplateEditor({
        name:"Monitor",equipment_type_id:"t1",service_id:"s1",tasks:[
            {description:"Medir SpO₂",task_kind:"measurement",unit:"%",source_reference:"PT-GBIO-09 p.3"},
            {description:"Revisar cable",task_kind:"verification",unit:null}
        ]
    }, {id:"s1",name:"UCI"}, {id:"t1",name:"Monitor"}, "PT-GBIO-09")`, context);
    assert.match(html, /name="equipment_type_id" value="t1"/);
    assert.match(html, /name="service_id" value="s1"/);
    assert.doesNotMatch(html, /Todos los servicios|<select[^>]*name="service_id"|<select[^>]*name="equipment_type_id"/);
    assert.doesNotMatch(html, /name="source_reference"|Fuente:/);
    assert.match(html, /Protocolo: <strong>PT-GBIO-09<\/strong>/);
    assert.match(html, /value="measurement"/);
    assert.match(html, /value="6"/);
});

test("service overview shows navigable service cards without exposing create actions or equipment rows", () => {
    const html = vm.runInContext(`renderPreventiveServicePanels(
        [{id:"s1",name:"UCI"},{id:"s2",name:"Nueva área"}],
        [{id:"p1",name:"Plan monitor",service_id:"s1",equipment_type_id:"t1",tasks:[{}],is_active:true}],
        {"s1":{protocol:"PT-GBIO-09",equipment_type_ids:["t1"]},"s2":{protocol:null,equipment_type_ids:[]}}
    )`, context);
    assert.match(html, /UCI/);
    assert.match(html, /Nueva área/);
    assert.match(html, /Ver equipos/);
    assert.match(html, /data-service-id="s1"/);
    assert.doesNotMatch(html, /Plan monitor|Crear plan|Ventilador|Todos los servicios/);
});

test("service lists linked catalogue types only and offers to link a type before creating a plan", () => {
    const html = vm.runInContext(`renderPreventiveTypeCards(
        {id:"s1",name:"UCI"}, [{id:"t1",name:"Monitor"},{id:"t2",name:"Ventilador"}],
        [{id:"p1",name:"Plan monitor",service_id:"s1",equipment_type_id:"t1",tasks:[{}],is_active:true}],
        {protocol:"PT-GBIO-09",equipment_type_ids:["t1"],documented_equipment:[
            {name:"Monitor",equipment_type_id:"t1"},{name:"Bomba de infusión",equipment_type_id:null}
        ]}, true
    )`, context);
    assert.match(html, /data-type-id="t1"/);
    assert.match(html, /Plan monitor/);
    assert.match(html, /Vincular tipo de equipo/);
    assert.doesNotMatch(html, /Bomba de infusión|Ventilador|data-type-id="t2"|Crear plan/);
});

test("link form offers only registered active types that are not already linked", () => {
    const html = vm.runInContext(`renderPreventiveTypeLinkForm({id:"s1",name:"Servicio nuevo"}, [
        {id:"t1",name:"Ya vinculado",is_active:true},
        {id:"t2",name:"Ventilador",is_active:true},
        {id:"t3",name:"Tipo retirado",is_active:false}
    ], ["t1"])`, context);
    assert.match(html, /<select[^>]*name="equipment_type_id"/);
    assert.match(html, /value="t2">Ventilador/);
    assert.doesNotMatch(html, /Ya vinculado|Tipo retirado/);
});

test("copy options show only active plans of the selected type from other services", () => {
    const html = vm.runInContext(`renderPreventivePlanCopyOptions("s1", "t1", [
        {id:"eligible",service_id:"s2",equipment_type_id:"t1",name:"Plan de UCI",is_active:true,tasks:[{}]},
        {id:"inactive",service_id:"s2",equipment_type_id:"t1",name:"Plan antiguo",is_active:false,tasks:[{}]},
        {id:"different",service_id:"s2",equipment_type_id:"t2",name:"Otro tipo",is_active:true,tasks:[{}]},
        {id:"current",service_id:"s1",equipment_type_id:"t1",name:"Plan propio",is_active:true,tasks:[{}]}
    ], [{id:"s2",name:"UCI"}], {s2:{protocol_by_type:{t1:"PT-GBIO-09"}}})`, context);
    assert.match(html, /Solo vincular/);
    assert.match(html, /value="eligible">UCI · Plan de UCI · PT-GBIO-09/);
    assert.doesNotMatch(html, /inactive|different|current/);
});

test("linked type detail allows creating a plan without an institutional protocol", () => {
    const html = vm.runInContext(`renderPreventivePlanDetail(
        {id:"s1",name:"Servicio nuevo"}, {id:"t1",name:"Monitor"}, null, null, true
    )`, context);
    assert.match(html, /Crear plan/);
    assert.match(html, /Sin protocolo/);
});

test("equipment detail shows maintenance tasks, observations and edit action", () => {
    const html = vm.runInContext(`renderPreventivePlanDetail(
        {id:"s1",name:"UCI"}, {id:"t1",name:"Monitor"},
        {id:"p1",name:"Monitor UCI",service_id:"s1",equipment_type_id:"t1",is_active:true,tasks:[
            {id:"a",description:"Revisar cable",order_index:0,task_kind:"verification",source_reference:"PT-GBIO-09 p.3"},
            {id:"b",description:"Medir SpO₂",order_index:1,task_kind:"measurement",unit:"%",source_reference:"PT-GBIO-09 p.3"}
        ]}, "PT-GBIO-09", true
    )`, context);
    assert.match(html, /Revisar cable/);
    assert.match(html, /Medir SpO₂/);
    assert.match(html, /Editar plan/);
    assert.doesNotMatch(html, /Todos los servicios|Fuente:/);
});

test("editing retains existing task provenance while new activities inherit the service protocol", () => {
    const existing = vm.runInContext(`renderTemplateTaskRow({
        description:"Revisar cable",source_reference:"PT-GBIO-13 p.2"
    })`, context);
    const added = vm.runInContext(`renderTemplateTaskRow()`, context);
    assert.match(existing, /data-source-reference="PT-GBIO-13 p.2"/);
    assert.doesNotMatch(existing, /Fuente:|name="source_reference"/);
    assert.doesNotMatch(added, /data-source-reference=/);
    const makeRow = (sourceReference) => ({
        dataset: sourceReference ? {sourceReference} : {},
        querySelector: (selector) => ({
            value: selector.includes("description") ? "Revisar cable" :
                selector.includes("task_kind") ? "verification" : "",
            disabled: selector.includes("unit"),
        }),
    });
    const stored = context.serializePreventiveTaskRow(makeRow("PT-GBIO-13 p.2"), 0, "PT-GBIO-09");
    const fresh = context.serializePreventiveTaskRow(makeRow(null), 1, "PT-GBIO-09");
    assert.equal(stored.source_reference, "PT-GBIO-13 p.2");
    assert.equal(fresh.source_reference, "PT-GBIO-09");
});
