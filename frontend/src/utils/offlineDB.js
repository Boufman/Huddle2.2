// frontend/src/utils/offlineDB.js
/**
 * IndexedDB wrapper for offline work order storage
 * Stores work orders locally when offline, syncs when connection returns
 */

import { openDB } from 'idb';

const DB_NAME = 'huddle-offline';
const DB_VERSION = 1;

const STORES = {
  WORK_ORDERS: 'work_orders',
  PHOTOS: 'photos',
  QUEUE: 'sync_queue',
  USER_DATA: 'user_data',
};

/**
 * Initialize IndexedDB
 */
export async function initDB() {
  return openDB(DB_NAME, DB_VERSION, {
    upgrade(db, oldVersion, newVersion, transaction) {
      // Work Orders store
      if (!db.objectStoreNames.contains(STORES.WORK_ORDERS)) {
        const woStore = db.createObjectStore(STORES.WORK_ORDERS, {
          keyPath: 'id',
          autoIncrement: false,
        });
        woStore.createIndex('status', 'status');
        woStore.createIndex('created_at', 'created_at');
        woStore.createIndex('synced', 'synced');
      }

      // Photos store
      if (!db.objectStoreNames.contains(STORES.PHOTOS)) {
        const photoStore = db.createObjectStore(STORES.PHOTOS, {
          keyPath: 'id',
          autoIncrement: false,
        });
        photoStore.createIndex('work_order_id', 'work_order_id');
        photoStore.createIndex('synced', 'synced');
      }

      // Sync queue store
      if (!db.objectStoreNames.contains(STORES.QUEUE)) {
        db.createObjectStore(STORES.QUEUE, {
          keyPath: 'id',
          autoIncrement: true,
        });
      }

      // User data store (for caching user profile, equipment history)
      if (!db.objectStoreNames.contains(STORES.USER_DATA)) {
        db.createObjectStore(STORES.USER_DATA, {
          keyPath: 'key',
        });
      }
    },
  });
}

// ══════════════════════════════════════════════════════════════════════════════
// WORK ORDERS
// ══════════════════════════════════════════════════════════════════════════════

/**
 * Save work order to IndexedDB
 */
export async function saveWorkOrderOffline(workOrder) {
  const db = await initDB();
  const tx = db.transaction(STORES.WORK_ORDERS, 'readwrite');

  await tx.store.put({
    ...workOrder,
    synced: false,
    offline_created: true,
    last_modified: new Date().toISOString(),
  });

  await tx.done;
  return workOrder.id;
}

/**
 * Get all work orders from IndexedDB
 */
export async function getAllWorkOrders() {
  const db = await initDB();
  return db.getAll(STORES.WORK_ORDERS);
}

/**
 * Get work order by ID
 */
export async function getWorkOrder(id) {
  const db = await initDB();
  return db.get(STORES.WORK_ORDERS, id);
}

/**
 * Get unsynced work orders
 */
export async function getUnsyncedWorkOrders() {
  const db = await initDB();
  const allWOs = await db.getAll(STORES.WORK_ORDERS);
  return allWOs.filter((wo) => !wo.synced);
}

/**
 * Mark work order as synced
 */
export async function markWorkOrderSynced(id) {
  const db = await initDB();
  const wo = await db.get(STORES.WORK_ORDERS, id);

  if (wo) {
    await db.put(STORES.WORK_ORDERS, {
      ...wo,
      synced: true,
      synced_at: new Date().toISOString(),
    });
  }
}

/**
 * Delete work order from IndexedDB
 */
export async function deleteWorkOrder(id) {
  const db = await initDB();
  await db.delete(STORES.WORK_ORDERS, id);
}

// ══════════════════════════════════════════════════════════════════════════════
// PHOTOS
// ══════════════════════════════════════════════════════════════════════════════

/**
 * Save photo to IndexedDB
 */
export async function savePhotoOffline(photo) {
  const db = await initDB();
  await db.put(STORES.PHOTOS, {
    ...photo,
    synced: false,
    offline_created: true,
  });
}

/**
 * Get photos for work order
 */
export async function getPhotosForWorkOrder(workOrderId) {
  const db = await initDB();
  const tx = db.transaction(STORES.PHOTOS, 'readonly');
  const index = tx.store.index('work_order_id');
  return index.getAll(workOrderId);
}

/**
 * Get unsynced photos
 */
export async function getUnsyncedPhotos() {
  const db = await initDB();
  const allPhotos = await db.getAll(STORES.PHOTOS);
  return allPhotos.filter((photo) => !photo.synced);
}

/**
 * Mark photo as synced
 */
export async function markPhotoSynced(id) {
  const db = await initDB();
  const photo = await db.get(STORES.PHOTOS, id);

  if (photo) {
    await db.put(STORES.PHOTOS, {
      ...photo,
      synced: true,
      synced_at: new Date().toISOString(),
    });
  }
}

// ══════════════════════════════════════════════════════════════════════════════
// SYNC QUEUE
// ══════════════════════════════════════════════════════════════════════════════

/**
 * Add request to sync queue
 */
export async function addToSyncQueue(request) {
  const db = await initDB();
  await db.add(STORES.QUEUE, {
    url: request.url,
    method: request.method,
    headers: request.headers,
    body: request.body,
    timestamp: new Date().toISOString(),
  });
}

/**
 * Get all queued requests
 */
export async function getSyncQueue() {
  const db = await initDB();
  return db.getAll(STORES.QUEUE);
}

/**
 * Remove from sync queue
 */
export async function removeFromSyncQueue(id) {
  const db = await initDB();
  await db.delete(STORES.QUEUE, id);
}

/**
 * Clear sync queue
 */
export async function clearSyncQueue() {
  const db = await initDB();
  const tx = db.transaction(STORES.QUEUE, 'readwrite');
  await tx.store.clear();
  await tx.done;
}

// ══════════════════════════════════════════════════════════════════════════════
// USER DATA CACHING
// ══════════════════════════════════════════════════════════════════════════════

/**
 * Cache user data
 */
export async function cacheUserData(key, data) {
  const db = await initDB();
  await db.put(STORES.USER_DATA, {
    key,
    data,
    cached_at: new Date().toISOString(),
  });
}

/**
 * Get cached user data
 */
export async function getCachedUserData(key) {
  const db = await initDB();
  const record = await db.get(STORES.USER_DATA, key);
  return record ? record.data : null;
}

/**
 * Clear all cached user data
 */
export async function clearUserDataCache() {
  const db = await initDB();
  const tx = db.transaction(STORES.USER_DATA, 'readwrite');
  await tx.store.clear();
  await tx.done;
}

// ══════════════════════════════════════════════════════════════════════════════
// SYNC ORCHESTRATION
// ══════════════════════════════════════════════════════════════════════════════

/**
 * Sync all offline data with server
 */
export async function syncAllOfflineData(apiClient) {
  if (!navigator.onLine) {
    console.log('⚠️ Cannot sync - device is offline');
    return { success: false, reason: 'offline' };
  }

  const results = {
    work_orders: { synced: 0, failed: 0 },
    photos: { synced: 0, failed: 0 },
  };

  try {
    // 1. Sync work orders
    const unsyncedWOs = await getUnsyncedWorkOrders();
    console.log(`📤 Syncing ${unsyncedWOs.length} work orders...`);

    for (const wo of unsyncedWOs) {
      try {
        const response = await apiClient.post('/api/workorders', wo);
        if (response.status === 200) {
          await markWorkOrderSynced(wo.id);
          results.work_orders.synced++;
        }
      } catch (error) {
        console.error(`❌ Failed to sync work order ${wo.id}:`, error);
        results.work_orders.failed++;
      }
    }

    // 2. Sync photos
    const unsyncedPhotos = await getUnsyncedPhotos();
    console.log(`📤 Syncing ${unsyncedPhotos.length} photos...`);

    for (const photo of unsyncedPhotos) {
      try {
        const formData = new FormData();
        formData.append('file', photo.blob, photo.filename);

        const response = await apiClient.post(
          `/api/workorders/${photo.work_order_id}/photos`,
          formData
        );

        if (response.status === 200) {
          await markPhotoSynced(photo.id);
          results.photos.synced++;
        }
      } catch (error) {
        console.error(`❌ Failed to sync photo ${photo.id}:`, error);
        results.photos.failed++;
      }
    }

    console.log('✅ Sync complete:', results);
    return { success: true, results };
  } catch (error) {
    console.error('❌ Sync failed:', error);
    return { success: false, error: error.message };
  }
}

/**
 * Get offline data statistics
 */
export async function getOfflineStats() {
  const workOrders = await getAllWorkOrders();
  const unsyncedWOs = workOrders.filter((wo) => !wo.synced);
  const photos = await getUnsyncedPhotos();

  return {
    total_work_orders: workOrders.length,
    unsynced_work_orders: unsyncedWOs.length,
    unsynced_photos: photos.length,
    offline_storage_used: await estimateStorageUsage(),
  };
}

/**
 * Estimate storage usage
 */
async function estimateStorageUsage() {
  if ('storage' in navigator && 'estimate' in navigator.storage) {
    const estimate = await navigator.storage.estimate();
    return {
      usage: estimate.usage,
      quota: estimate.quota,
      percentage: ((estimate.usage / estimate.quota) * 100).toFixed(2),
    };
  }
  return null;
}

// ── Complico offline WO helpers ──────────────────────────────────────────────

const OFFLINE_KEY = "complico_offline_wos";

export async function saveOfflineWO(wo) {
  try {
    const existing = JSON.parse(localStorage.getItem(OFFLINE_KEY) || "[]");
    const idx = existing.findIndex((w) => w.offline_id === wo.offline_id);
    if (idx >= 0) existing[idx] = wo;
    else existing.push(wo);
    localStorage.setItem(OFFLINE_KEY, JSON.stringify(existing));
  } catch (e) {
    console.warn("saveOfflineWO failed", e);
  }
}

export async function getOfflineWOs() {
  try {
    return JSON.parse(localStorage.getItem(OFFLINE_KEY) || "[]").filter((w) => !w._draft);
  } catch {
    return [];
  }
}

export async function clearOfflineWO(offline_id) {
  try {
    const existing = JSON.parse(localStorage.getItem(OFFLINE_KEY) || "[]");
    localStorage.setItem(OFFLINE_KEY, JSON.stringify(existing.filter((w) => w.offline_id !== offline_id)));
  } catch (e) {
    console.warn("clearOfflineWO failed", e);
  }
}
