'use strict';
const CACHE = 'martin-remote-shell-v1';
const SHELL = ['/', '/app.js', '/style.css', '/manifest.json', '/icon-192.png', '/icon-512.png'];
self.addEventListener('install', event => event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener('activate', event => event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  // Only the shell is cached. Never persist replies, artifacts, audio or tokens.
  if (url.origin !== self.location.origin || !SHELL.includes(url.pathname) || event.request.method !== 'GET' || url.search) return;
  event.respondWith(fetch(event.request).catch(() => caches.match(url.pathname)));
});
