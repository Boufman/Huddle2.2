// frontend/public/service-worker.js
/**
 * Huddle PWA Service Worker - Offline Support for FSEs
 * Enables offline work order creation and syncs when connection returns
 */

import { precacheAndRoute } from 'workbox-precaching';
import { registerRoute } from 'workbox-routing';
import { NetworkFirst, CacheFirst, StaleWhileRevalidate } from 'workbox-strategies';
import { ExpirationPlugin } from 'workbox-expiration';
import { CacheableResponsePlugin } from 'workbox-cacheable-response';
import { Queue } from 'workbox-background-sync';

const CACHE_VERSION = 'huddle-v2.3';
const STATIC_CACHE = `${CACHE_VERSION}-static`;
const DYNAMIC_CACHE = `${CACHE_VERSION}-dynamic`;
const IMAGE_CACHE = `${CACHE_VERSION}-images`;

// Precache all build assets
precacheAndRoute(self.__WB_MANIFEST);

// ══════════════════════════════════════════════════════════════════════════════
// OFFLINE QUEUE - Sync failed requests when connection returns
// ══════════════════════════════════════════════════════════════════════════════

const workOrderQueue = new Queue('work-order-queue', {
  onSync: async ({ queue }) => {
    let entry;
    while ((entry = await queue.shiftRequest())) {
      try {
        await fetch(entry.request);
        console.log('✅ Synced queued work order:', entry.request.url);
      } catch (error) {
        console.error('❌ Failed to sync work order:', error);
        await queue.unshiftRequest(entry);
        throw error;
      }
    }
  },
});

// ══════════════════════════════════════════════════════════════════════════════
// CACHING STRATEGIES
// ══════════════════════════════════════════════════════════════════════════════

// 1. API Requests - Network First (fresh data preferred, fallback to cache)
registerRoute(
  ({ url }) => url.pathname.startsWith('/api/'),
  new NetworkFirst({
    cacheName: DYNAMIC_CACHE,
    plugins: [
      new CacheableResponsePlugin({
        statuses: [0, 200],
      }),
      new ExpirationPlugin({
        maxEntries: 100,
        maxAgeSeconds: 60 * 60, // 1 hour
      }),
    ],
    networkTimeoutSeconds: 10,
  })
);

// 2. Work Order POST requests - Queue for background sync if offline
registerRoute(
  ({ url, request }) =>
    url.pathname.startsWith('/api/workorders') && request.method === 'POST',
  async ({ event }) => {
    try {
      const response = await fetch(event.request.clone());
      return response;
    } catch (error) {
      // Network failed - queue for later sync
      await workOrderQueue.pushRequest({ request: event.request });

      // Return a synthetic response indicating queued status
      return new Response(
        JSON.stringify({
          queued: true,
          message: 'Work order queued for sync when online',
          timestamp: new Date().toISOString(),
        }),
        {
          status: 202, // Accepted
          headers: { 'Content-Type': 'application/json' },
        }
      );
    }
  }
);

// 3. Static Assets - Cache First (immutable files)
registerRoute(
  ({ request }) =>
    request.destination === 'script' ||
    request.destination === 'style' ||
    request.destination === 'font',
  new CacheFirst({
    cacheName: STATIC_CACHE,
    plugins: [
      new CacheableResponsePlugin({
        statuses: [0, 200],
      }),
      new ExpirationPlugin({
        maxEntries: 60,
        maxAgeSeconds: 30 * 24 * 60 * 60, // 30 days
      }),
    ],
  })
);

// 4. Images - Cache First with Stale While Revalidate
registerRoute(
  ({ request }) => request.destination === 'image',
  new StaleWhileRevalidate({
    cacheName: IMAGE_CACHE,
    plugins: [
      new CacheableResponsePlugin({
        statuses: [0, 200],
      }),
      new ExpirationPlugin({
        maxEntries: 100,
        maxAgeSeconds: 7 * 24 * 60 * 60, // 7 days
      }),
    ],
  })
);

// 5. Equipment History - Cache with network fallback
registerRoute(
  ({ url }) => url.pathname.includes('/api/assets/'),
  new NetworkFirst({
    cacheName: `${CACHE_VERSION}-equipment`,
    plugins: [
      new ExpirationPlugin({
        maxEntries: 50,
        maxAgeSeconds: 24 * 60 * 60, // 24 hours
      }),
    ],
  })
);

// ══════════════════════════════════════════════════════════════════════════════
// OFFLINE FALLBACK PAGE
// ══════════════════════════════════════════════════════════════════════════════

const OFFLINE_PAGE = '/offline.html';

// Cache offline page on install
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE).then((cache) => {
      return cache.addAll([
        OFFLINE_PAGE,
        '/favicon.ico',
        '/logo192.png',
      ]);
    })
  );
  self.skipWaiting();
});

// Serve offline page for navigation requests that fail
self.addEventListener('fetch', (event) => {
  if (event.request.mode === 'navigate') {
    event.respondWith(
      fetch(event.request).catch(() => {
        return caches.match(OFFLINE_PAGE);
      })
    );
  }
});

// ══════════════════════════════════════════════════════════════════════════════
// CACHE CLEANUP
// ══════════════════════════════════════════════════════════════════════════════

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((cacheName) => {
          if (!cacheName.startsWith(CACHE_VERSION)) {
            console.log('🗑️ Deleting old cache:', cacheName);
            return caches.delete(cacheName);
          }
        })
      );
    })
  );
  self.clients.claim();
});

// ══════════════════════════════════════════════════════════════════════════════
// BACKGROUND SYNC EVENT
// ══════════════════════════════════════════════════════════════════════════════

self.addEventListener('sync', (event) => {
  if (event.tag === 'sync-work-orders') {
    event.waitUntil(
      workOrderQueue.replayRequests().then(() => {
        console.log('✅ Background sync completed');

        // Notify all clients about sync completion
        self.clients.matchAll().then((clients) => {
          clients.forEach((client) => {
            client.postMessage({
              type: 'SYNC_COMPLETE',
              timestamp: new Date().toISOString(),
            });
          });
        });
      })
    );
  }
});

// ══════════════════════════════════════════════════════════════════════════════
// PUSH NOTIFICATIONS (Future: notify FSE of urgent work orders)
// ══════════════════════════════════════════════════════════════════════════════

self.addEventListener('push', (event) => {
  const data = event.data ? event.data.json() : {};
  const title = data.title || 'Huddle Notification';
  const options = {
    body: data.body || 'You have a new notification',
    icon: '/logo192.png',
    badge: '/badge72.png',
    data: data.url || '/',
    actions: [
      { action: 'open', title: 'Open' },
      { action: 'close', title: 'Dismiss' },
    ],
  };

  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();

  if (event.action === 'open') {
    event.waitUntil(
      clients.openWindow(event.notification.data || '/')
    );
  }
});

// ══════════════════════════════════════════════════════════════════════════════
// NETWORK STATUS MONITORING
// ══════════════════════════════════════════════════════════════════════════════

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }

  if (event.data && event.data.type === 'GET_QUEUE_SIZE') {
    workOrderQueue.size().then((size) => {
      event.ports[0].postMessage({ queueSize: size });
    });
  }
});

console.log(`🔧 Huddle Service Worker ${CACHE_VERSION} loaded - Offline mode ready`);
