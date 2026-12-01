// Prototipo de Cobranzas (ejecutivo): agenda por cuota + ficha, contratos (Entregable 1) y resumen.
// Datos: window.DATOS, generado por scripts/10_datos_prototipo.py.
(() => {
  const D = window.DATOS;
  const CAP = D.capacidad_diaria;
  const N_TOP = Math.ceil(D.top_pct * D.cuotas.length);
  const N_TOP_C = Math.ceil(D.top_pct * D.contratos.length);
  const GESTIONES = ["Llamé", "Acuerdo", "WhatsApp", "No contesta"];
  const CLAVE = "gestiones-cobranza";
  const gestiones = JSON.parse(localStorage.getItem(CLAVE) || "{}");
  const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const SEMANA = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
  const COLOR = { Critico: "var(--critico)", Alto: "var(--alto)", Medio: "var(--medio)", Bajo: "var(--bajo)" };
  const NIVEL = { Critico: "Crítico", Alto: "Alto", Medio: "Medio", Bajo: "Bajo" };
  // Canal: ícono + nombre corto (reconocer en vez de leer)
  const CANAL = {
    "Visita + Llamada": "🏠 Visita",
    "Llamada urgente + Acuerdo": "📞 Llamada + acuerdo",
    "Llamada preventiva": "📞 Llamada",
    "WhatsApp personalizado": "💬 WhatsApp",
    "WhatsApp automatico D-1": "💬 WhatsApp D-1",
  };

  const $ = (id) => document.getElementById(id);
  const pct = (p) => (p === null || p === undefined ? "—" : `${Math.round(p * 100)} %`);
  const fechaCorta = (s) => { const d = new Date(s + "T00:00:00"); return `${SEMANA[d.getDay()]} ${d.getDate()} ${MESES[d.getMonth()]}`; };
  const idCuota = (c) => `${c.codigo_cliente}-${c.n_cuota}`;
  const canalDe = (c) => (c.ranking > N_TOP ? CANAL["WhatsApp automatico D-1"] : CANAL[c.canal_sugerido] || c.canal_sugerido);
  const barra = (p, n) => `<div class="riesgo"><div class="barra-prob"><i style="width:${p * 100}%;background:${COLOR[n]}"></i></div><b>${pct(p)}</b></div>`;
  const razones = (m) => (m || "").replace(/\.$/, "").split(";").map((t) => t.trim()).filter(Boolean)
    .map((t) => `<li>${t.charAt(0).toUpperCase() + t.slice(1)}</li>`).join("");

  $("subtitulo").textContent = `Corte ${fechaCorta(D.corte)} · cuotas del 2 al 15 nov`;

  // ---------- Navegación ----------
  let vista = "agenda";
  $("vistas").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-vista]"); if (!b) return;
    vista = b.dataset.vista;
    document.querySelectorAll("#vistas button").forEach((x) => x.setAttribute("aria-selected", x === b));
    document.querySelectorAll(".vista").forEach((v) => { v.hidden = v.id !== `vista-${vista}`; });
  });

  // ---------- Bloques de la ficha ----------
  function graficoKm(km) {
    if (!km || km.every((v) => v === null)) return `<div class="sin-gps">Sin GPS: el riesgo sale solo de los pagos.</div>`;
    const W = 520, H = 130, P = { l: 30, r: 6, t: 8, b: 20 };
    const n = km.length, max = Math.max(...km.filter((v) => v !== null), 50);
    const x = (i) => P.l + (i * (W - P.l - P.r)) / (n - 1);
    const y = (v) => H - P.b - (v / max) * (H - P.t - P.b);
    const inicio = new Date(D.gps_desde + "T00:00:00");
    const idx = (s) => Math.round((new Date(s + "T00:00:00") - inicio) / 864e5);
    const iCorte = idx(D.corte), iNov = idx("2026-11-02");
    let tramo = [];
    const tramos = [];
    km.forEach((v, i) => { if (v === null) { if (tramo.length) tramos.push(tramo); tramo = []; } else tramo.push([x(i), y(v)]); });
    if (tramo.length) tramos.push(tramo);
    const lineas = tramos.map((t) => (t.length === 1
      ? `<circle cx="${t[0][0]}" cy="${t[0][1]}" r="2.5" fill="var(--marino)"/>`
      : `<polyline points="${t.map((p) => p.join(",")).join(" ")}" fill="none" stroke="var(--marino)" stroke-width="2"/>`)).join("");
    const sinSenal = km.map((v, i) => (v === null ? `<rect x="${x(i) - 2}" y="${H - P.b + 2}" width="4" height="4" fill="#b9c0ca"/>` : "")).join("");
    const ejes = [0, Math.round(max)].map((v) =>
      `<text x="${P.l - 5}" y="${y(v) + 4}" text-anchor="end" font-size="10" fill="var(--suave)">${v}</text>
       <line x1="${P.l}" x2="${W - P.r}" y1="${y(v)}" y2="${y(v)}" stroke="var(--borde)"/>`).join("");
    const fechas = [0, iCorte, n - 1].map((i) => {
      const d = new Date(inicio.getTime() + i * 864e5);
      return `<text x="${x(i)}" y="${H - 3}" text-anchor="middle" font-size="10" fill="var(--suave)">${d.getDate()} ${MESES[d.getMonth()]}</text>`;
    }).join("");
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Kilómetros por día del 1 oct al 8 nov">${ejes}
      <rect x="${x(iNov) - 3}" y="${P.t}" width="${x(n - 1) - x(iNov) + 6}" height="${H - P.t - P.b}" fill="var(--turquesa-suave)"/>
      <line x1="${x(iCorte)}" x2="${x(iCorte)}" y1="${P.t}" y2="${H - P.b}" stroke="var(--suave)" stroke-dasharray="3 3"/>
      ${lineas}${sinSenal}${fechas}</svg>
      <div class="leyenda"><span><i style="background:var(--marino)"></i>km/día</span>
        <span><i style="background:var(--turquesa-suave);border:1px solid var(--turquesa)"></i>2–8 nov</span>
        <span><i style="background:#b9c0ca"></i>sin señal</span></div>`;
  }

  function senales(s) {
    const v = (x) => (x === null || x === undefined ? "—" : Math.round(x));
    return `<div class="senales">
      <div class="senal"><span>Días de atraso</span><b>${v(s.atraso_actual)}</b></div>
      <div class="senal"><span>Pagos tarde (14 d)</span><b>${v(s.n_cuotas_tarde_14d)}</b></div>
      <div class="senal"><span>Días sin pagar</span><b>${v(s.dias_desde_ultimo_pago)}</b></div></div>`;
  }

  // ---------- Agenda por cuota ----------
  const dias = [];
  for (let i = 0; i < N_TOP; i += CAP) dias.push({ nombre: `Día ${dias.length + 1}`, desde: i + 1, hasta: Math.min(i + CAP, N_TOP) });
  dias.push({ nombre: "Preventivo", desde: N_TOP + 1, hasta: D.cuotas.length });
  let diaActual = 0;
  let selCuota = idCuota(D.cuotas[0]);
  const filtros = { semana1: false, semana2: false, aldia: false, pendientes: false };

  function visibles() {
    const d = dias[diaActual];
    return D.cuotas.filter((c) => c.ranking >= d.desde && c.ranking <= d.hasta &&
      (!filtros.semana1 || c.dias_para_vencer <= 7) && (!filtros.semana2 || c.dias_para_vencer > 7) &&
      (!filtros.aldia || c.al_dia) && (!filtros.pendientes || !gestiones[idCuota(c)]));
  }

  function pintarDias() {
    $("dias").innerHTML = dias.map((d, i) =>
      `<button role="tab" aria-selected="${i === diaActual}" data-i="${i}" title="Puestos ${d.desde} a ${d.hasta}">${d.nombre}</button>`).join("");
  }

  function pintarProgreso() {
    const d = dias[diaActual];
    const del = D.cuotas.filter((c) => c.ranking >= d.desde && c.ranking <= d.hasta);
    const hechas = del.filter((c) => gestiones[idCuota(c)]).length;
    $("progreso").innerHTML = `<b>${hechas}/${del.length}</b><div class="pista" role="progressbar" aria-valuenow="${hechas}"
      aria-valuemin="0" aria-valuemax="${del.length}" aria-label="Gestionadas"><i style="width:${(hechas / del.length) * 100}%"></i></div>`;
  }

  function pintarAgenda() {
    const filas = visibles();
    $("filas").innerHTML = filas.map((c) => {
      const g = gestiones[idCuota(c)];
      return `<tr data-id="${idCuota(c)}" class="${selCuota === idCuota(c) ? "activa" : ""} ${g ? "gestionada" : ""}" aria-selected="${selCuota === idCuota(c)}">
        <td class="rank">${c.ranking}</td>
        <td class="cli"><b>${c.codigo_cliente}</b>${c.al_dia ? '<span class="etiqueta al-dia">Al día</span>' : ""}<small>Cuota ${c.n_cuota}</small></td>
        <td class="vence ${c.dias_para_vencer <= 3 ? "pronto" : ""}">${fechaCorta(c.fecha_esperada)}<small>en ${c.dias_para_vencer} d</small></td>
        <td>${barra(c.probabilidad, c.nivel_riesgo)}</td>
        <td class="canal">${canalDe(c)}</td>
        <td>${g ? `<span class="ok">✓ ${g}</span>` : ""}</td></tr>`;
    }).join("") || `<tr><td colspan="6" class="vacio">Sin cuotas con estos filtros.</td></tr>`;
    pintarProgreso();
  }

  function pintarFichaCuota() {
    const c = D.cuotas.find((q) => idCuota(q) === selCuota);
    if (!c) { $("ficha").innerHTML = `<p class="vacio">Elige una cuota.</p>`; return; }
    const cli = D.clientes[c.codigo_cliente] || { senales: {}, km_dia: null };
    const ambas = D.cuotas.filter((q) => q.codigo_cliente === c.codigo_cliente).sort((a, b) => a.fecha_esperada.localeCompare(b.fecha_esperada));
    const g = gestiones[idCuota(c)];
    $("ficha").innerHTML = `
      <div class="ficha-cabeza">
        <div><h2>${c.codigo_cliente}${c.al_dia ? ' <span class="etiqueta al-dia">Al día</span>' : ""}</h2>
          <p class="meta">Cuota ${c.n_cuota} · vence ${fechaCorta(c.fecha_esperada)} · <span class="nivel ${c.nivel_riesgo}">${NIVEL[c.nivel_riesgo]}</span></p></div>
        <div class="grande">${pct(c.probabilidad)}<small>riesgo de atraso</small></div>
      </div>

      <div class="hacer">
        <strong>${canalDe(c)} antes del ${fechaCorta(c.fecha_esperada)}</strong>
        <span>${c.accion_sugerida || ""}</span>
        <div class="botones" role="group" aria-label="Registrar gestión">${GESTIONES.map((t, i) =>
          `<button data-g="${t}" class="${g === t ? "elegido" : ""}" aria-pressed="${g === t}"><kbd>${i + 1}</kbd>${t}</button>`).join("")}</div>
      </div>

      <h3>Por qué</h3><ul class="razones">${razones(c.motivo)}</ul>
      <h3>Sus 2 cuotas</h3>
      <div class="cuotas">${ambas.map((q) => `<div class="cuota-mini ${idCuota(q) === idCuota(c) ? "actual" : ""}">
        ${fechaCorta(q.fecha_esperada)}<b>${pct(q.probabilidad)}</b></div>`).join("")}</div>
      <h3>Pagos al 1 nov</h3>${senales(cli.senales)}
      <h3>Uso del vehículo</h3><div class="grafico">${graficoKm(cli.km_dia)}</div>
      <p class="nota">Toda acción pasa por revisión humana.</p>`;
  }

  // Estado + deshacer
  let ultimo = null, timer = null;
  function registrar(valor) {
    const antes = gestiones[selCuota];
    if (valor) gestiones[selCuota] = valor; else delete gestiones[selCuota];
    localStorage.setItem(CLAVE, JSON.stringify(gestiones));
    ultimo = { id: selCuota, antes };
    pintarAgenda(); pintarFichaCuota();
    const t = $("toast");
    t.innerHTML = `<span>${valor ? `✓ ${valor} · ${selCuota.split("-")[0]}` : "Gestión borrada"}</span><button id="deshacer">Deshacer</button>`;
    t.hidden = false;
    clearTimeout(timer); timer = setTimeout(() => { t.hidden = true; }, 5000);
  }
  $("toast").addEventListener("click", (e) => {
    if (e.target.id !== "deshacer" || !ultimo) return;
    if (ultimo.antes) gestiones[ultimo.id] = ultimo.antes; else delete gestiones[ultimo.id];
    localStorage.setItem(CLAVE, JSON.stringify(gestiones));
    $("toast").hidden = true; pintarAgenda(); pintarFichaCuota();
  });

  $("dias").addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    diaActual = +b.dataset.i;
    const primera = visibles()[0]; if (primera) selCuota = idCuota(primera);
    pintarDias(); pintarAgenda(); pintarFichaCuota();
  });
  document.querySelector("#vista-agenda .filtros").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-filtro]"); if (!b) return;
    const f = b.dataset.filtro;
    filtros[f] = !filtros[f];
    if (f === "semana1" && filtros[f]) filtros.semana2 = false;
    if (f === "semana2" && filtros[f]) filtros.semana1 = false;
    document.querySelectorAll("[data-filtro]").forEach((x) => x.setAttribute("aria-pressed", filtros[x.dataset.filtro]));
    pintarAgenda();
  });
  $("filas").addEventListener("click", (e) => {
    const tr = e.target.closest("tr[data-id]"); if (!tr) return;
    selCuota = tr.dataset.id; pintarAgenda(); pintarFichaCuota();
  });
  $("ficha").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-g]"); if (!b) return;
    registrar(gestiones[selCuota] === b.dataset.g ? "" : b.dataset.g);
  });

  // Atajos de teclado (flexibilidad y eficiencia)
  document.addEventListener("keydown", (e) => {
    if (vista !== "agenda" || e.altKey || e.ctrlKey || e.metaKey) return;
    const filas = visibles();
    const i = filas.findIndex((c) => idCuota(c) === selCuota);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const j = Math.max(0, Math.min(filas.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)));
      if (filas[j]) { selCuota = idCuota(filas[j]); pintarAgenda(); pintarFichaCuota(); }
      document.querySelector("#filas tr.activa")?.scrollIntoView({ block: "nearest" });
    } else if (/^[1-4]$/.test(e.key)) {
      registrar(GESTIONES[+e.key - 1]);
    }
  });

  // ---------- Contratos (Entregable 1) ----------
  let selContrato = D.contratos[0].codigo_cliente;
  let filtroContrato = "top";

  function pintarContratos() {
    const filas = D.contratos.filter((c) => filtroContrato === "todos" ||
      (filtroContrato === "top" && c.ranking_riesgo <= N_TOP_C) ||
      (filtroContrato === "mora" && !c.en_entregable2) || (filtroContrato === "aldia" && c.al_dia));
    $("contador-contratos").textContent = `${filas.length} contratos`;
    $("filas-contratos").innerHTML = filas.map((c) => `<tr data-id="${c.codigo_cliente}" class="${selContrato === c.codigo_cliente ? "activa" : ""}">
      <td class="rank">${c.ranking_riesgo}</td><td class="cli"><b>${c.codigo_cliente}</b></td>
      <td>${barra(c.probabilidad, c.nivel_riesgo)}</td>
      <td>${!c.en_entregable2 ? '<span class="etiqueta mora">En mora</span>' : c.al_dia ? '<span class="etiqueta al-dia">Al día</span>' : ""}</td>
      <td class="canal">${CANAL[c.canal_sugerido] || c.canal_sugerido}</td></tr>`).join("");
  }

  function pintarFichaContrato() {
    const c = D.contratos.find((x) => x.codigo_cliente === selContrato); if (!c) return;
    const cli = D.clientes[c.codigo_cliente] || { senales: {}, km_dia: null };
    const cuotas = D.cuotas.filter((q) => q.codigo_cliente === c.codigo_cliente).sort((a, b) => a.fecha_esperada.localeCompare(b.fecha_esperada));
    $("ficha-contrato").innerHTML = `
      <div class="ficha-cabeza">
        <div><h2>${c.codigo_cliente}</h2><p class="meta">Contrato · <span class="nivel ${c.nivel_riesgo}">${NIVEL[c.nivel_riesgo]}</span> · puesto ${c.ranking_riesgo}</p></div>
        <div class="grande">${pct(c.probabilidad)}<small>riesgo del contrato</small></div>
      </div>
      ${c.en_entregable2 ? "" : `<p class="aviso" style="margin-top:14px">En mora al 1 nov: ya está en gestión.</p>`}
      <div class="hacer"><strong>${CANAL[c.canal_sugerido] || c.canal_sugerido}</strong><span>${c.accion_sugerida || ""}</span></div>
      <h3>Por qué</h3><ul class="razones">${razones(c.motivo)}</ul>
      ${cuotas.length ? `<h3>Sus 2 cuotas</h3><div class="cuotas">${cuotas.map((q) =>
        `<div class="cuota-mini">${fechaCorta(q.fecha_esperada)}<b>${pct(q.probabilidad)}</b></div>`).join("")}</div>` : ""}
      <h3>Pagos al 1 nov</h3>${senales(cli.senales)}
      <h3>Uso del vehículo</h3><div class="grafico">${graficoKm(cli.km_dia)}</div>`;
  }

  document.querySelector("#vista-contratos .filtros").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-contrato]"); if (!b) return;
    filtroContrato = b.dataset.contrato;
    document.querySelectorAll("[data-contrato]").forEach((x) => x.setAttribute("aria-pressed", x === b));
    pintarContratos();
  });
  $("filas-contratos").addEventListener("click", (e) => {
    const tr = e.target.closest("tr[data-id]"); if (!tr) return;
    selContrato = tr.dataset.id; pintarContratos(); pintarFichaContrato();
  });

  // ---------- Resumen ----------
  function pintarResumen() {
    const top = D.cuotas.slice(0, N_TOP);
    const conGps = Object.values(D.clientes).filter((c) => c.km_dia && c.km_dia.some((v) => v !== null)).length;
    const elegir = (lista, regla) => {
      const mejorGps = lista.find((m) => m.modelo.includes("gps"));
      const mejorPagos = lista.find((m) => !m.modelo.includes("gps") && !m.modelo.startsWith("0_"));
      const base = lista.find((m) => m.modelo.startsWith("0_"));
      return [mejorGps && ["Pagos + GPS", mejorGps.recall_top20], mejorPagos && ["Solo pagos", mejorPagos.recall_top20],
        base && [regla, base.recall_top20]].filter(Boolean);
    };
    const barras = (filas) => {
      const max = Math.max(...filas.map((f) => f[1]));
      return filas.map(([t, v], i) => `<div class="fila-barra ${v === max ? "destacada" : ""}"><span>${t}</span>
        <div class="barra-prob"><i style="width:${v * 100}%;background:${i === filas.length - 1 ? "#a7b0bc" : "var(--marino)"}"></i></div><b>${pct(v)}</b></div>`).join("");
    };
    $("vista-resumen").innerHTML = `
      <div class="kpis">
        <div class="kpi"><b>${N_TOP}</b><span>cuotas en alerta</span></div>
        <div class="kpi"><b>${top.filter((c) => c.al_dia).length}</b><span>clientes al día en alerta</span></div>
        <div class="kpi"><b>${dias.length - 1}</b><span>días de trabajo</span></div>
        <div class="kpi"><b>${conGps}</b><span>clientes con GPS</span></div>
      </div>
      <div class="tarjetas">
        <section class="tarjeta"><h2>Atrasos detectados en el top 20 % · por cuota</h2>${barras(elegir(D.metricas.cuota, "Ordenar por atraso"))}</section>
        <section class="tarjeta"><h2>Atrasos detectados en el top 20 % · por contrato</h2>${barras(elegir(D.metricas.contrato, "Ordenar por atraso"))}</section>
        <section class="tarjeta"><h2>Hallazgo</h2>
          <p class="hallazgo">Antes de atrasarse, el conductor maneja <b>~19 % menos km</b> por día.
          Llamar <b>antes del vencimiento</b> cuando un cliente al día baja su uso.</p>
          <p class="nota">Análisis exploratorio del 30 nov, 41 unidades con GPS.</p></section>
      </div>`;
  }

  pintarDias(); pintarAgenda(); pintarFichaCuota();
  pintarContratos(); pintarFichaContrato();
  pintarResumen();
})();
