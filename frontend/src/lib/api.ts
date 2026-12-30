// Helper pemanggilan API backend dengan autentikasi internal Tristan.
//
// Menerapkan AGENTS.md rule #2:
//   - Setiap panggilan ke /api/* menyertakan header `X-Tristan-Internal-Key`.
//   - Tanda tangan HMAC-SHA256 dihitung dari timestamp + method + path + body.
//
// Kunci internal dibaca dari variabel lingkungan Vite `VITE_TRISTAN_INTERNAL_KEY`.
// Di lingkungan development dapat dikosongkan (backend masih menerima jika
// netmap_internal_key kosong di sisi server, kecuali app_env=production).

const INTERNAL_KEY = import.meta.env.VITE_TRISTAN_INTERNAL_KEY ?? '';
const API_BASE = '';

/** Konversi string ke Uint8Array. */
function strToBuf(str: string): Uint8Array {
  return new TextEncoder().encode(str);
}

/** Konversi Uint8Array ke hex string. */
function bufToHex(buf: ArrayBuffer): string {
  return Array.from(new Uint8Array(buf))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

/** Hitung HMAC-SHA256 hex dengan Web Crypto API. */
async function hmacSha256Hex(message: string, key: string): Promise<string> {
  const keyBuf = strToBuf(key);
  const msgBuf = strToBuf(message);

  const cryptoKey = await crypto.subtle.importKey(
    'raw',
    keyBuf,
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign'],
  );
  const sig = await crypto.subtle.sign('HMAC', cryptoKey, msgBuf);
  return bufToHex(sig);
}

/** Header dasar yang disertakan pada setiap panggilan API internal. */
async function baseHeaders(
  method: string,
  path: string,
  body?: unknown,
): Promise<Record<string, string>> {
  const ts = String(Math.floor(Date.now() / 1000));
  const bodyStr = body !== undefined ? JSON.stringify(body) : '';
  const message = `${ts}.${method}.${path}.${bodyStr}`;
  const signature = await hmacSha256Hex(message, INTERNAL_KEY);

  return {
    'Content-Type': 'application/json',
    'X-Tristan-Internal-Key': INTERNAL_KEY,
    'X-Tristan-Timestamp': ts,
    'X-Tristan-Signature': signature,
  };
}

/** Wrapper fetch yang otomatis menambahkan header autentikasi internal. */
export async function apiFetch(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const method = (init.method ?? 'GET').toUpperCase();
  let body: unknown = undefined;

  if (init.body !== undefined) {
    if (init.body instanceof FormData) {
      // FormData tidak didukung untuk signing body; tetap lanjut tanpa body-signing
    } else if (typeof init.body === 'string') {
      try {
        body = JSON.parse(init.body);
      } catch {
        body = init.body;
      }
    } else {
      body = init.body;
    }
  }

  // Kumpulkan header sebagai objek sederhana
  const base = (await baseHeaders(method, path, body)) as Record<string, string>;
  const extra = (init.headers ?? {}) as Record<string, string>;
  const headers: Record<string, string> = { ...base, ...extra };

  const isFormData = init.body instanceof FormData;
  if (!isFormData && init.body) {
    headers['Content-Type'] = 'application/json';
  }

  return fetch(`${API_BASE}${path}`, {
    ...init,
    method,
    headers,
  } as RequestInit);
}

/** Convenience method GET. */
export async function apiGet(path: string, init?: RequestInit): Promise<Response> {
  return apiFetch(path, { ...init, method: 'GET' });
}

/** Convenience method POST. */
export async function apiPost(
  path: string,
  body?: unknown,
  init?: RequestInit,
): Promise<Response> {
  return apiFetch(path, {
    ...init,
    method: 'POST',
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
}

/** Convenience method DELETE. */
export async function apiDelete(path: string, init?: RequestInit): Promise<Response> {
  return apiFetch(path, { ...init, method: 'DELETE' });
}
