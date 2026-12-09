// Service Worker for 비니stock Dashboard PWA
const CACHE_NAME = 'binistock-cache-v2';
const ASSETS_TO_CACHE = [
  './',
  './index.html',
  './manifest.json'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(ASSETS_TO_CACHE);
    })
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((name) => {
          if (name !== CACHE_NAME) {
            return caches.delete(name);
          }
        })
      );
    })
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  // 동일 출처 GET만 처리 (GitHub API POST, 외부 폰트/아이콘은 브라우저 기본 동작)
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // ?nocache= 등 쿼리를 제거한 주소를 캐시 키로 사용 (캐시 누적 방지)
  const cacheKey = url.origin + url.pathname;

  // Network first (HTTP 캐시 우회), 오프라인이면 마지막 캐시
  event.respondWith(
    fetch(req, { cache: 'no-store' })
      .then((response) => {
        if (response && response.status === 200) {
          const responseToCache = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(cacheKey, responseToCache));
        }
        return response;
      })
      .catch(() => caches.match(cacheKey))
  );
});
