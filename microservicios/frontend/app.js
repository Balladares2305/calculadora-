// El frontend se comunica con cada servicio usando su API REST independiente.
const API = {
  usuarios: "http://127.0.0.1:8001/api/usuarios",
  libros: "http://127.0.0.1:8002/api/libros",
  prestamos: "http://127.0.0.1:8003/api/prestamos",
};

const $ = (selector) => document.querySelector(selector);
let toastTimer;

async function llamarApi(url, opciones = {}) {
  const respuesta = await fetch(url, {
    ...opciones,
    headers: { "Content-Type": "application/json", ...opciones.headers },
  });
  const datos = await respuesta.json();
  if (!respuesta.ok) throw new Error(datos.error || `Error HTTP ${respuesta.status}`);
  return datos;
}

function mostrarMensaje(mensaje, error = false) {
  const toast = $("#toast");
  toast.hidden = false;
  toast.textContent = mensaje;
  toast.classList.toggle("error", error);
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => { toast.hidden = true; }, 5000);
}

function agregarTexto(elemento, etiqueta, texto) {
  const nuevo = document.createElement(etiqueta);
  nuevo.textContent = texto;
  elemento.append(nuevo);
  return nuevo;
}

function cargarOpciones(select, elementos, propiedad, vacio) {
  select.replaceChildren();
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = elementos.length ? "Selecciona una opción" : vacio;
  select.append(placeholder);
  for (const elemento of elementos) {
    const opcion = document.createElement("option");
    opcion.value = elemento.id;
    opcion.textContent = elemento[propiedad];
    select.append(opcion);
  }
}

function renderizarUsuarios(usuarios) {
  const lista = $("#users-list");
  lista.replaceChildren();
  $("#user-count").textContent = usuarios.length;
  for (const usuario of usuarios) {
    const item = document.createElement("li");
    const datos = document.createElement("div");
    agregarTexto(datos, "strong", usuario.nombre);
    agregarTexto(datos, "span", usuario.correo);
    item.append(datos);
    lista.append(item);
  }
  cargarOpciones($("#loan-user"), usuarios, "nombre", "Registra un usuario primero");
}

function renderizarLibros(libros) {
  const lista = $("#books-list");
  lista.replaceChildren();
  $("#book-count").textContent = libros.length;
  for (const libro of libros) {
    const item = document.createElement("li");
    const datos = document.createElement("div");
    agregarTexto(datos, "strong", libro.titulo);
    agregarTexto(datos, "span", libro.autor || "Autor no indicado");
    const estado = agregarTexto(item, "span", libro.disponible ? "Disponible" : "Prestado");
    estado.className = libro.disponible ? "available" : "unavailable";
    item.prepend(datos);
    lista.append(item);
  }
  cargarOpciones($("#loan-book"), libros.filter((libro) => libro.disponible), "titulo", "No hay libros disponibles");
}

function renderizarPrestamos(prestamos) {
  const cuerpo = $("#loans-list");
  cuerpo.replaceChildren();
  $("#loan-count").textContent = prestamos.length;
  $("#empty").hidden = prestamos.length > 0;
  for (const prestamo of prestamos) {
    const fila = document.createElement("tr");
    const quien = document.createElement("td");
    agregarTexto(quien, "strong", prestamo.usuario_nombre);
    agregarTexto(quien, "span", prestamo.libro_titulo);
    const fecha = document.createElement("td");
    fecha.textContent = new Date(prestamo.fecha_prestamo).toLocaleDateString("es");
    const estado = document.createElement("td");
    const badge = agregarTexto(estado, "span", prestamo.estado);
    badge.className = `badge ${prestamo.estado}`;
    const acciones = document.createElement("td");
    if (prestamo.estado === "activo") {
      const boton = agregarTexto(acciones, "button", "Devolver");
      boton.type = "button";
      boton.className = "return-button";
      boton.addEventListener("click", () => devolverPrestamo(prestamo.id));
    }
    fila.append(quien, fecha, estado, acciones);
    cuerpo.append(fila);
  }
}

async function actualizarVista() {
  const indicador = $("#connection");
  indicador.textContent = "Consultando servicios…";
  indicador.classList.remove("online");
  try {
    const [usuarios, libros, prestamos] = await Promise.all([
      llamarApi(API.usuarios),
      llamarApi(API.libros),
      llamarApi(API.prestamos),
    ]);
    renderizarUsuarios(usuarios);
    renderizarLibros(libros);
    renderizarPrestamos(prestamos);
    indicador.textContent = "Los tres servicios están conectados.";
    indicador.classList.add("online");
  } catch (error) {
    indicador.textContent = `No se pudieron cargar los datos: ${error.message}`;
    mostrarMensaje(error.message, true);
  }
}

async function enviarFormulario(formulario, url, exito, convertir = (datos) => datos) {
  try {
    const datos = Object.fromEntries(new FormData(formulario));
    await llamarApi(url, {
      method: "POST",
      body: JSON.stringify(convertir(datos)),
    });
    formulario.reset();
    mostrarMensaje(exito);
    await actualizarVista();
  } catch (error) {
    mostrarMensaje(error.message, true);
  }
}

async function devolverPrestamo(id) {
  try {
    await llamarApi(`${API.prestamos}/${id}`, { method: "POST", body: "{}" });
    mostrarMensaje("Devolución registrada; el libro vuelve a estar disponible.");
    await actualizarVista();
  } catch (error) {
    mostrarMensaje(error.message, true);
  }
}

$("#user-form").addEventListener("submit", (evento) => {
  evento.preventDefault();
  enviarFormulario(evento.currentTarget, API.usuarios, "Usuario registrado.");
});

$("#book-form").addEventListener("submit", (evento) => {
  evento.preventDefault();
  enviarFormulario(evento.currentTarget, API.libros, "Libro registrado.");
});

$("#loan-form").addEventListener("submit", (evento) => {
  evento.preventDefault();
  enviarFormulario(evento.currentTarget, API.prestamos, "Préstamo registrado.", (datos) => ({
    usuario_id: Number(datos.usuario_id),
    libro_id: Number(datos.libro_id),
  }));
});

$("#refresh").addEventListener("click", actualizarVista);
actualizarVista();
