const base = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');
let refreshPending;

function refreshSession() {
  refreshPending ??= fetch(base + '/auth/refresh', { method: 'POST', credentials: 'include' })
    .then(response => response.ok)
    .finally(() => { refreshPending = undefined; });
  return refreshPending;
}

export function query(params = {}) {
  const entries = Object.entries(params).filter(([, value]) => value !== '' && value != null);
  return entries.length ? '?' + new URLSearchParams(entries) : '';
}

export async function request(path, { method = 'GET', body, signal } = {}) {
  const json = body != null && !(body instanceof FormData);
  const options = {
    method, signal, credentials: 'include',
    headers: json ? { 'Content-Type': 'application/json' } : undefined,
    body: json ? JSON.stringify(body) : body,
  };
  let response;
  try {
    response = await fetch(base + path, options);
    if (response.status === 401 && !path.startsWith('/auth/') && await refreshSession()) {
      response = await fetch(base + path, options);
    }
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new Error('Không thể kết nối đến máy chủ. Hãy kiểm tra kết nối và thử lại.', { cause: error });
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    const detail = data?.detail;
    const error = new Error(Array.isArray(detail)
      ? detail.map(item => [item.loc?.slice(1).join('.'), item.msg].filter(Boolean).join(' · ')).join('\n')
      : detail || 'Không thể hoàn tất yêu cầu. Vui lòng thử lại.');
    error.status = response.status;
    if (response.status === 401 && path !== '/auth/login' && !(path === '/me' && method === 'GET')) {
      window.dispatchEvent(new Event('session-expired'));
    }
    throw error;
  }
  return response;
}

export async function api(path, options) {
  const response = await request(path, options);
  return response.status === 204 ? null : response.json();
}

export function multipart(entries) {
  const form = new FormData();
  for (const [key, value] of entries) form.append(key, value);
  return form;
}

export async function download(path, fallback, signal) {
  const response = await request(path, { signal });
  const name = response.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1] || fallback;
  const blob = await response.blob();
  signal?.throwIfAborted();
  const url = URL.createObjectURL(blob);
  const link = Object.assign(document.createElement('a'), { href: url, download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return name;
}

export async function streamBatch(path, body, progress, { signal, connected } = {}) {
  const response = await request(path + '?stream=true', { method: 'POST', body, signal });
  connected?.();
  const reader = response.body.pipeThrough(new TextDecoderStream('utf-8', { fatal: true })).getReader();
  let buffer = '';
  let previous;
  try {
    while (true) {
      const { done, value = '' } = await reader.read();
      const lines = (buffer + value).split('\n');
      buffer = done ? '' : lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.error) throw new Error(event.error);
        if (Array.isArray(event.results)) {
          if (previous && event.results.length !== previous.total) throw new Error('Kết quả chưa đủ số mục.');
          return event.results;
        }
        if (!Number.isSafeInteger(event.done) || !Number.isSafeInteger(event.total)
          || event.total <= 0 || event.done < 0 || event.done > event.total
          || (previous && (event.total !== previous.total || event.done < previous.done))) {
          throw new Error('Tiến độ không hợp lệ.');
        }
        previous = event;
        progress(event);
      }
      if (done) throw new Error('Kết nối kết thúc trước khi nhận kết quả.');
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
