// Service worker : réseau d'abord pour la page et les nouvelles, cache d'abord pour les assets versionnés.
const CACHE = 'la-vie-en-rose-v1'

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(['/', '/news.json'])))
  self.skipWaiting()
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))),
  )
  self.clients.claim()
})

const networkFirst = async (request, key) => {
  const cache = await caches.open(CACHE)
  try {
    const res = await fetch(request)
    if (res.ok) cache.put(key, res.clone())
    return res
  } catch {
    return (await cache.match(key)) ?? Response.error()
  }
}

const cacheFirst = async (request) => {
  const cache = await caches.open(CACHE)
  const hit = await cache.match(request)
  if (hit) return hit
  const res = await fetch(request)
  if (res.ok) cache.put(request, res.clone())
  return res
}

self.addEventListener('fetch', (event) => {
  const { request } = event
  if (request.method !== 'GET') return
  const url = new URL(request.url)
  if (url.origin !== location.origin) return

  if (request.mode === 'navigate') {
    event.respondWith(networkFirst(request, '/'))
  } else if (url.pathname === '/news.json') {
    // L'app ajoute ?t=… pour contourner le cache HTTP : on stocke sous une clé sans paramètre.
    event.respondWith(networkFirst(request, '/news.json'))
  } else if (url.pathname.startsWith('/assets/') || /\.(png|svg|webmanifest)$/.test(url.pathname)) {
    event.respondWith(cacheFirst(request))
  }
})
