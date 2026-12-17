const API = '/api';
export class RequestError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export async function request(path: string, method = 'GET', body?: unknown) {
  const unavailable =
    'The server is unavailable. Please try again in a moment.';
  let response: Response;
  try {
    response = await fetch(API + path, {
      method,
      credentials: 'same-origin',
      headers:
        body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error(unavailable);
  }
  if (response.status === 204) return null;

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    let message =
      response.status >= 500 || !data
        ? unavailable
        : 'Request failed. Please try again.';
    if (typeof detail === 'string') message = detail;
    if (Array.isArray(detail)) {
      message =
        detail
          .map(({ loc, msg }) => {
            const field = loc?.[1]?.replaceAll('_', ' ');
            return field
              ? `${field[0].toUpperCase()}${field.slice(1)} — ${msg}`
              : msg;
          })
          .join('. ') || message;
    }
    throw new RequestError(message, response.status);
  }
  if (data === null)
    throw new Error(
      'The server returned an unexpected response. Please try again.',
    );
  return data;
}
