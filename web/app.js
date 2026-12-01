const STORAGE_KEY = "tiktok_bot_ajustes_v1";

const state = {
  conectado: false,
  tema: "dark",
  escalaUI: 1.0,
  tamanoChat: 14,
  filtroVoz: "Todos",
  filtroMusica: "Todos",
  vistaFeed: "Todos",
  pitchesPorVoz: {},
  stats: { mensajes: 0, regalos: 0, seguidores: 0, niveles: 0 },
  historial: [],
};

function leerAjustesGuardados() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
  } catch {
    return {};
  }
}

function guardarTodosLosAjustes() {
  try {
    const selVoz = document.getElementById("selectVoz");
    const datos = {
      tema: state.tema,
      escalaUI: state.escalaUI,
      tamanoChat: state.tamanoChat,
      usuario: document.getElementById("inputUsuario")?.value.trim() || "",
      ttsActivo: document.getElementById("chkTtsActivo")?.checked ?? true,
      voz: selVoz && selVoz.value ? selVoz.value : "",
      velocidad: parseInt(document.getElementById("sliderVelocidad")?.value ?? "15", 10),
      pitch: parseInt(document.getElementById("sliderPitch")?.value ?? "0", 10),
      volumen: parseInt(document.getElementById("sliderVolumen")?.value ?? "100", 10),
      ignorarEmojis: document.getElementById("chkIgnorarEmojis")?.checked ?? true,
      filtroVoz: state.filtroVoz,
      filtroMusica: state.filtroMusica,
    };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(datos));
  } catch {
    // Ignorar si el almacenamiento está bloqueado
  }
}

// Restaurar apariencia visual inmediata antes de cargar Python
(function restaurarVisualInmediato() {
  const saved = leerAjustesGuardados();
  aplicarTema(saved.tema || localStorage.getItem("tiktok_bot_tema") || "dark", false);

  const escala = parseFloat(saved.escalaUI ?? localStorage.getItem("tiktok_bot_escala_ui"));
  if (!Number.isNaN(escala)) aplicarEscalaUI(escala, false);

  const chatPx = parseInt(saved.tamanoChat ?? localStorage.getItem("tiktok_bot_chat_font"), 10);
  if (!Number.isNaN(chatPx)) cambiarTamanoChat(chatPx, false);
})();

function aplicarTema(tema, persistir = true) {
  state.tema = tema === "light" ? "light" : "dark";
  document.body.classList.toggle("light-theme", state.tema === "light");
  const btn = document.getElementById("btnTema");
  if (btn) {
    btn.textContent = state.tema === "light" ? "🌙 Modo oscuro" : "☀️ Modo claro";
  }
  if (persistir) guardarTodosLosAjustes();
}

function toggleTema() {
  aplicarTema(state.tema === "dark" ? "light" : "dark", true);
}

function aplicarEscalaUI(escala, persistir = true) {
  const clamped = Math.max(0.85, Math.min(1.35, Math.round(escala * 100) / 100));
  state.escalaUI = clamped;
  document.documentElement.style.setProperty("--ui-scale", String(clamped));
  const lbl = document.getElementById("lblEscalaUI");
  if (lbl) lbl.textContent = `${Math.round(clamped * 100)}%`;
  if (persistir) guardarTodosLosAjustes();
}

function cambiarEscalaUI(direccion) {
  aplicarEscalaUI(state.escalaUI + direccion * 0.05, true);
}

function cambiarTamanoChat(px, persistir = true) {
  const val = Math.max(12, Math.min(48, parseInt(px, 10) || 14));
  state.tamanoChat = val;
  document.documentElement.style.setProperty("--chat-font-size", `${val}px`);

  const slider = document.getElementById("sliderChatFont");
  if (slider) slider.value = val;

  const lbl = document.getElementById("lblChatFont");
  if (lbl) lbl.textContent = `${val}px`;

  if (persistir) guardarTodosLosAjustes();
}

function marcarSegmentoActivo(contenedorId, valor) {
  document.querySelectorAll(`#${contenedorId} .seg-btn`).forEach((b) => {
    b.classList.toggle("active", b.dataset.val === valor);
  });
}

window.initBotUI = function (configInicial) {
  const saved = leerAjustesGuardados();

  aplicarTema(saved.tema || "dark", false);
  if (typeof saved.escalaUI === "number") aplicarEscalaUI(saved.escalaUI, false);
  if (typeof saved.tamanoChat === "number") cambiarTamanoChat(saved.tamanoChat, false);

  // Poblar selector de voces
  const selectVoz = document.getElementById("selectVoz");
  selectVoz.innerHTML = "";
  state.pitchesPorVoz = configInicial.pitchesPorVoz || {};
  const voces = configInicial.voces || [];

  voces.forEach((voz) => {
    const opt = document.createElement("option");
    opt.value = voz;
    opt.textContent = voz;
    selectVoz.appendChild(opt);
  });

  // 1. Usuario guardado o default
  const usuarioFinal = saved.usuario || configInicial.usuarioDefault || "";
  if (usuarioFinal) {
    document.getElementById("inputUsuario").value = usuarioFinal;
  }

  // 2. Voz guardada
  if (saved.voz && voces.includes(saved.voz)) {
    selectVoz.value = saved.voz;
  }

  // 3. Voz Activa e Ignorar Emojis
  const ttsActivo = typeof saved.ttsActivo === "boolean" ? saved.ttsActivo : true;
  document.getElementById("chkTtsActivo").checked = ttsActivo;

  const ignorarEmojis = typeof saved.ignorarEmojis === "boolean" ? saved.ignorarEmojis : true;
  document.getElementById("chkIgnorarEmojis").checked = ignorarEmojis;

  // 4. Velocidad, Tono (Pitch) y Volumen
  const vel = typeof saved.velocidad === "number" ? saved.velocidad : 15;
  document.getElementById("sliderVelocidad").value = vel;
  document.getElementById("lblVelocidad").textContent = `${vel >= 0 ? "+" : ""}${vel}%`;

  const pitchDefault = state.pitchesPorVoz[selectVoz.value] ?? 0;
  const pitch = typeof saved.pitch === "number" ? saved.pitch : pitchDefault;
  document.getElementById("sliderPitch").value = pitch;
  document.getElementById("lblPitch").textContent = `${pitch >= 0 ? "+" : ""}${pitch}Hz`;

  const vol = typeof saved.volumen === "number" ? saved.volumen : 100;
  document.getElementById("sliderVolumen").value = vol;
  document.getElementById("lblVolumen").textContent = `${vol}%`;

  // 5. Filtros de lectura y música
  state.filtroVoz = saved.filtroVoz || "Todos";
  marcarSegmentoActivo("segFiltroVoz", state.filtroVoz);

  state.filtroMusica = saved.filtroMusica || "Todos";
  marcarSegmentoActivo("segFiltroMusica", state.filtroMusica);

  // Sincronizar todo hacia el backend Python al arrancar
  actualizarTTS(false);
  window.pywebview.api.set_ignorar_emojis(ignorarEmojis);
  window.pywebview.api.set_filtro_voz(state.filtroVoz);
  window.pywebview.api.set_filtro_musica(state.filtroMusica);

  actualizarEstadoSpotify(configInicial.spotify);
  guardarTodosLosAjustes();
};

window.pushBotEvent = function (evento) {
  switch (evento.tipo) {
    case "SISTEMA_ESTADO":
      setEstadoConexion(
        evento.conectado,
        evento.texto,
        evento.avatar || "",
        evento.nickname || "",
        evento.unique_id || ""
      );
      break;
    case "SISTEMA_LOG": {
      const msg = evento.mensaje || "";
      let cls = "tag-sistema";
      if (msg.includes("Spotify")) cls = "tag-spotify";
      else if (msg.startsWith("[+]") || msg.startsWith("[✅")) cls = "tag-exito";
      else if (msg.startsWith("[!]")) cls = "tag-alerta";
      agregarLinea("sistema", [{ text: msg, cls }], "");
      break;
    }
    case "CHAT_COMENTARIO": {
      state.stats.mensajes += 1;
      actualizarStats();
      const nv = evento.nivel_miembro > 0 ? `[Nv.${evento.nivel_miembro}] ` : "";
      let prefijo = `${evento.nickname}: `;
      let clsUser = "tag-normal";
      if (evento.es_super_fan) {
        prefijo = `💎 ${nv}${evento.nickname}: `;
        clsUser = "tag-superfan";
      } else if (evento.es_miembro) {
        prefijo = `★ ${nv}${evento.nickname}: `;
        clsUser = "tag-miembro";
      }
      agregarLinea(
        "chat",
        [
          { text: prefijo, cls: clsUser },
          { text: evento.texto, cls: "tag-mensaje" },
        ],
        evento.avatar || ""
      );
      break;
    }
    case "LIVE_REGALO": {
      state.stats.regalos += evento.cantidad || 1;
      actualizarStats();
      agregarLinea(
        "regalos",
        [
          {
            text: `🎁 ${evento.nickname} envió ${evento.cantidad}x ${evento.regalo} (${evento.diamantes} diam.)`,
            cls: "tag-regalo",
          },
        ],
        evento.avatar || ""
      );
      break;
    }
    case "LIVE_SEGUIDOR": {
      state.stats.seguidores += 1;
      actualizarStats();
      agregarLinea(
        "seguidores",
        [{ text: `➕ Nuevo seguidor: ${evento.nickname}`, cls: "tag-seguidor" }],
        evento.avatar || ""
      );
      break;
    }
    case "LIVE_NIVEL": {
      state.stats.niveles += 1;
      actualizarStats();
      agregarLinea(
        "niveles",
        [
          {
            text: `🆙 ¡${evento.nickname} subió de nivel de ${evento.tipo_nivel}! (Nv.${evento.nivel_anterior} → Nv.${evento.nivel_nuevo})`,
            cls: "tag-nivel",
          },
        ],
        evento.avatar || ""
      );
      break;
    }
    case "CHAT_STICKER": {
      const id = evento.emote_id;
      document.getElementById("lblStickerActual").textContent =
        `Último sticker detectado: ID ${id} (de ${evento.nickname})`;
      document.getElementById("btnAsignarSticker").textContent =
        `🎵 Asignar (${id.slice(-6)})`;
      break;
    }
    case "SPOTIFY_ESTADO":
      actualizarEstadoSpotify(evento);
      break;
  }
};

function horaActual() {
  const now = new Date();
  return now.toTimeString().slice(0, 5);
}

function agregarLinea(categoria, partes, avatarUrl = "") {
  const item = { categoria, hora: horaActual(), partes, avatar: avatarUrl };
  state.historial.push(item);
  if (state.historial.length > 500) state.historial.shift();

  if (coincideVista(categoria)) {
    renderLinea(item);
    const cont = document.getElementById("feedContainer");
    cont.scrollTop = cont.scrollHeight;
  }
}

function renderLinea(item) {
  const cont = document.getElementById("feedContainer");
  const row = document.createElement("div");
  row.className = "feed-line";

  const spanHora = document.createElement("span");
  spanHora.className = "feed-time";
  spanHora.textContent = item.hora;
  row.appendChild(spanHora);

  if (item.avatar) {
    const img = document.createElement("img");
    img.className = "chat-avatar";
    img.src = item.avatar;
    img.referrerPolicy = "no-referrer";
    img.onerror = () => img.remove();
    row.appendChild(img);
  }

  item.partes.forEach((p) => {
    const sp = document.createElement("span");
    sp.className = p.cls;
    sp.textContent = p.text;
    row.appendChild(sp);
  });

  cont.appendChild(row);
}

function coincideVista(categoria) {
  if (state.vistaFeed === "Todos") return true;
  return state.vistaFeed === categoria;
}

function setVistaFeed(vista, btn) {
  state.vistaFeed = vista;
  document.querySelectorAll("#segVistaFeed .seg-btn").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");

  const cont = document.getElementById("feedContainer");
  cont.innerHTML = "";
  state.historial.filter((it) => coincideVista(it.categoria)).forEach(renderLinea);
  cont.scrollTop = cont.scrollHeight;
}

function actualizarStats() {
  const { mensajes, regalos, seguidores, niveles } = state.stats;
  document.getElementById("lblStats").innerHTML =
    `💬 ${mensajes}  |  🎁 ${regalos}  |  ➕ ${seguidores}  |  🆙 ${niveles}`;
}

function setEstadoConexion(conectado, texto, avatarUrl = "", nickname = "", uniqueId = "") {
  state.conectado = conectado;
  const badge = document.getElementById("badgeEstado");
  const txt = document.getElementById("textoEstado");
  const btn = document.getElementById("btnConectar");
  const inp = document.getElementById("inputUsuario");
  const hostPill = document.getElementById("hostProfilePill");
  const hostImg = document.getElementById("imgHostAvatar");

  badge.classList.remove("live", "connecting", "offline");

  if (conectado) {
    badge.classList.add("live");
    txt.textContent = "EN VIVO";
    btn.textContent = "⏹ Desconectar";
    inp.classList.add("hidden");

    const cleanId = (uniqueId || inp.value.replace("@", "")).trim();
    document.getElementById("lblHostNickname").textContent = nickname || cleanId;
    document.getElementById("lblHostHandle").textContent = `@${cleanId}`;

    if (avatarUrl) {
      hostImg.style.display = "block";
      hostImg.src = avatarUrl;
    } else {
      hostImg.style.display = "none";
    }
    hostPill.classList.remove("hidden");
  } else if (texto && texto.toLowerCase().includes("conectando")) {
    badge.classList.add("connecting");
    txt.textContent = "CONECTANDO...";
    btn.textContent = "⏹ Desconectar";
    inp.disabled = true;
    hostPill.classList.add("hidden");
  } else {
    badge.classList.add("offline");
    txt.textContent = "OFFLINE";
    btn.textContent = "▶ Conectar al Live";
    inp.classList.remove("hidden");
    inp.disabled = false;
    hostPill.classList.add("hidden");
  }
}

function toggleConexion() {
  const usuario = document.getElementById("inputUsuario").value.trim();
  if (!state.conectado) {
    if (!usuario) return;
    guardarTodosLosAjustes();
    setEstadoConexion(false, "Conectando");
    window.pywebview.api.conectar_live(usuario);
  } else {
    window.pywebview.api.desconectar_live();
  }
}

function cambiarTab(tabId, btn) {
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
  document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
  btn.classList.add("active");
  document.getElementById(tabId).classList.add("active");
}

function onVozChange() {
  const voz = document.getElementById("selectVoz").value;
  const pitchDefault = state.pitchesPorVoz[voz] ?? 0;
  document.getElementById("sliderPitch").value = pitchDefault;
  const signo = pitchDefault >= 0 ? "+" : "";
  document.getElementById("lblPitch").textContent = `${signo}${pitchDefault}Hz`;
  actualizarTTS(true);
}

function onVelocidadChange(val) {
  const num = parseInt(val, 10);
  const signo = num >= 0 ? "+" : "";
  document.getElementById("lblVelocidad").textContent = `${signo}${num}%`;
  actualizarTTS(true);
}

function onPitchChange(val) {
  const num = parseInt(val, 10);
  const signo = num >= 0 ? "+" : "";
  document.getElementById("lblPitch").textContent = `${signo}${num}Hz`;
  actualizarTTS(true);
}

function onVolumenChange(val) {
  document.getElementById("lblVolumen").textContent = `${val}%`;
  actualizarTTS(true);
}

function actualizarTTS(persistir = true) {
  window.pywebview.api.configurar_tts(
    document.getElementById("selectVoz").value,
    parseInt(document.getElementById("sliderVelocidad").value, 10),
    parseInt(document.getElementById("sliderPitch").value, 10),
    parseInt(document.getElementById("sliderVolumen").value, 10),
    document.getElementById("chkTtsActivo").checked
  );
  if (persistir) guardarTodosLosAjustes();
}

function setIgnorarEmojis(ignorar) {
  window.pywebview.api.set_ignorar_emojis(Boolean(ignorar));
  guardarTodosLosAjustes();
}

function setFiltroVoz(valor, btn) {
  state.filtroVoz = valor;
  marcarSegmentoActivo("segFiltroVoz", valor);
  window.pywebview.api.set_filtro_voz(valor);
  guardarTodosLosAjustes();
}

function setFiltroMusica(valor, btn) {
  state.filtroMusica = valor;
  marcarSegmentoActivo("segFiltroMusica", valor);
  window.pywebview.api.set_filtro_musica(valor);
  guardarTodosLosAjustes();
}

function probarVoz() {
  actualizarTTS(true);
  window.pywebview.api.probar_voz();
}

function vaciarCola() {
  window.pywebview.api.vaciar_cola();
}

function limpiarConsola() {
  state.historial = [];
  document.getElementById("feedContainer").innerHTML = "";
}

function saltarCancion() {
  window.pywebview.api.saltar_cancion();
}

function asignarSticker() {
  window.pywebview.api.asignar_sticker();
}

function actualizarEstadoSpotify(info) {
  const lbl = document.getElementById("lblSpotifyCuenta");
  if (info && info.habilitado && info.usuario) {
    lbl.textContent = `● Conectado como: ${info.usuario}`;
    lbl.style.color = "";
  } else {
    lbl.textContent = "● Spotify sin vincular";
    lbl.style.color = "var(--text-secondary)";
  }
}

async function abrirModalSpotify() {
  const creds = await window.pywebview.api.obtener_credenciales_spotify();
  document.getElementById("spClientId").value = creds.client_id || "";
  document.getElementById("spClientSecret").value = creds.client_secret || "";
  document.getElementById("modalSpotify").classList.remove("hidden");
}

function cerrarModalSpotify() {
  document.getElementById("modalSpotify").classList.add("hidden");
}

function guardarSpotify() {
  const cid = document.getElementById("spClientId").value.trim();
  const csec = document.getElementById("spClientSecret").value.trim();
  if (!cid || !csec) return;
  cerrarModalSpotify();
  window.pywebview.api.guardar_y_conectar_spotify(cid, csec);
}

function desvincularSpotify() {
  cerrarModalSpotify();
  window.pywebview.api.desvincular_spotify();
}