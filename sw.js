// ===== Service worker de "Gastos de la Empresa" =====
// Es un mini programa que el navegador corre APARTE de la página.
// Se pone "en medio" de cada archivo que pide la app y decide:
// ¿lo traigo de internet o uso la copia guardada?

// Nombre de la "caja" donde guardamos las copias.
// Si algún día cambias mucho la app, súbele el número (v2, v3...) para empezar con una caja limpia.
// OJO: el nombre empieza con "gastos-empresa-" para no confundirse con la caja de la app personal
// ("mis-gastos-v1"), porque en GitHub Pages las dos apps comparten el mismo origen y la misma caché
const PREFIJO = "gastos-empresa-";
const CAJA = PREFIJO + "v2"; // v2: ya no se mete con peticiones a otros sitios

// Los archivos que necesita la app para funcionar sin internet
const ARCHIVOS = [
  "./",
  "./index.html",
  "./manifest.json",
  "./icono-192.png",
  "./icono-512.png",
  "./logo-eurus.png",
];

// 1) INSTALAR: la primera vez, guardar una copia de todos los archivos
self.addEventListener("install", function (evento) {
  evento.waitUntil(guardarArchivos());
  self.skipWaiting(); // activarse de inmediato, sin esperar a que cierres la app
});

async function guardarArchivos() {
  const caja = await caches.open(CAJA);
  await caja.addAll(ARCHIVOS);
}

// 2) ACTIVAR: borrar cajas viejas DE ESTA APP (nunca las de otras apps del mismo sitio)
self.addEventListener("activate", function (evento) {
  evento.waitUntil(borrarCajasViejas());
  self.clients.claim(); // empezar a controlar la página que ya está abierta
});

async function borrarCajasViejas() {
  const nombres = await caches.keys();
  for (const nombre of nombres) {
    if (nombre.startsWith(PREFIJO) && nombre !== CAJA) {
      await caches.delete(nombre);
    }
  }
}

// 3) CADA VEZ que la app pide un archivo...
self.addEventListener("fetch", function (evento) {
  if (evento.request.method !== "GET") {
    return; // solo nos interesan las lecturas normales
  }
  // Solo los archivos de ESTA app. Las peticiones a otros sitios (como Banxico) pasan
  // directo, sin guardarse en la caché: así un error de conexión llega como error de verdad
  // (y no disfrazado de index.html), y el token nunca se queda guardado en la caché
  if (new URL(evento.request.url).origin !== self.location.origin) {
    return;
  }
  evento.respondWith(primeroInternet(evento.request));
});

// Estrategia "primero internet": así siempre tienes la versión más nueva cuando hay señal,
// y si no hay, usas la copia guardada
async function primeroInternet(pedido) {
  const caja = await caches.open(CAJA);
  try {
    const respuesta = await fetch(pedido);      // intentar traerlo de internet
    if (respuesta.ok) {
      caja.put(pedido, respuesta.clone());      // guardar una copia actualizada (solo si salió bien)
    }
    return respuesta;
  } catch (error) {
    // Sin internet: usar la copia guardada (o la página principal como último recurso)
    const copia = await caja.match(pedido);
    return copia || caja.match("./index.html");
  }
}
