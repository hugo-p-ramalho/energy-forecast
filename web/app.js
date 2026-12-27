"use strict";
const $ = s => document.querySelector(s);
const fmt = new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 1});
const status = message => { $("#status").textContent = message; };
const select = $("#series");

async function get(path) {
  const key = $("#key").value;
  const response = await fetch(path, {headers: key ? {"X-API-Key": key} : {}});
  if (response.status === 401) throw new Error("Informe a chave de acesso.");
  if (!response.ok) throw new Error("Não foi possível consultar a previsão.");
  return response.json();
}

function plot(observed, predicted, unit) {
  const svg = $("#chart");
  svg.replaceChildren();
  const combined = [...observed, ...predicted];
  const dates = combined.map(point => Date.parse(point.data));
  const amounts = combined.map(point => point.valor);
  const bands = predicted.every(point => Number.isFinite(point.inferior) && Number.isFinite(point.superior));
  const bounds = bands ? predicted.flatMap(point => [point.inferior,point.superior]) : [];
  const lo = Math.min(...amounts,...bounds);
  const hi = Math.max(...amounts,...bounds);
  const vertical = value => 218 - 190 * (value - lo) / (hi - lo || 1);
  const coords = amounts.map((value,i) => [
    66 + 710 * (dates[i] - dates[0]) / (dates.at(-1) - dates[0]),
    vertical(value)
  ]);
  function element(tag, attrs, text) {
    const node = document.createElementNS("http://www.w3.org/2000/svg",tag);
    Object.entries(attrs).forEach(([key,value]) => node.setAttribute(key,value));
    if (text) node.textContent = text;
    svg.append(node);
  }
  for (const [y,value] of [[28,hi],[218,lo]]) {
    element("line",{x1:65,x2:776,y1:y,y2:y,stroke:"#c4d5ca"});
    element("text",{x:5,y:y+5,fill:"#234335","font-size":13},fmt.format(value));
  }
  if (bands) {
    const future = coords.slice(observed.length);
    const high = predicted.map((p,i) => [future[i][0],vertical(p.superior)]);
    const low = predicted.map((p,i) => [future[i][0],vertical(p.inferior)]).reverse();
    element("polygon",{points:[...high,...low].map(x=>x.join(",")).join(" "),fill:"#f5d4c6"});
  }
  for (const [data,color] of [[coords.slice(0,observed.length),"#215b43"],
                             [coords.slice(observed.length),"#ac4528"]]) {
    element("polyline",{points:data.map(x=>x.join(",")).join(" "),fill:"none",
                        stroke:color,"stroke-width":3});
  }
  element("text",{x:66,y:247,fill:"#234335","font-size":13},combined[0].data);
  element("text",{x:776,y:247,fill:"#234335","font-size":13,"text-anchor":"end"},combined.at(-1).data);
  svg.setAttribute("aria-label","Histórico e previsão em "+unit);
}

let requestId = 0;
async function show() {
  const current = ++requestId;
  const data = await get("/v1/previsoes/" + encodeURIComponent(select.value));
  if (current !== requestId) return;
  $("#title").textContent = data.serie + " · " + data.unidade;
  const table = $("tbody");
  table.replaceChildren();
  data.previsao.forEach(point => {
    const row = table.insertRow();
    row.insertCell().textContent = point.data;
    row.insertCell().textContent = fmt.format(point.valor);
    row.insertCell().textContent = point.inferior == null ? "—" :
      fmt.format(point.inferior) + " a " + fmt.format(point.superior);
  });
  plot(data.observado,data.previsao,data.unidade);
  $("section").hidden = false;
  status((data.desatualizada ? "Previsão desatualizada. " : "") +
    "Última observação: " + data.ultimo_observado + " · Modelo " + data.modelo);
}

async function load() {
  select.disabled = true;
  try {
    const result = await get("/v1/series");
    select.replaceChildren(...result.series.map(name => new Option(name,name)));
    await show();
    select.disabled = false;
  } catch (error) {
    $("section").hidden = true;
    status(error.message);
  }
}
$("form").onsubmit = event => {event.preventDefault(); load();};
select.onchange = () => show().catch(error => { $("section").hidden = true; status(error.message); });
load();
