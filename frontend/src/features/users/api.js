// Auth & users API calls matching docs/openapi.json (tag "auth and users").

const settings = {
  baseUrl: "/api/v1",
  getToken: () => null,
};

export function configureUsersApi(options) {
  Object.assign(settings, options);
}

export class UsersApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.name = "UsersApiError";
    this.status = status;
    this.code = code;
  }
}

async function request(path, { method = "GET", body, isFormData = false } = {}) {
  const url = `${settings.baseUrl}${path}`;
  const headers = { Accept: "application/json" };
  const token = settings.getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body && !isFormData) {
    headers["Content-Type"] = "application/json";
  }

  let response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: body ? (isFormData ? body : JSON.stringify(body)) : undefined,
    });
  } catch {
    throw new UsersApiError(0, "NETWORK_ERROR", "Could not reach the server.");
  }

  if (response.status === 204) return null;

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = data?.error ?? {};
    const detail = typeof data?.detail === "string" ? data.detail : null;
    throw new UsersApiError(
      response.status,
      error.code ?? "UNKNOWN_ERROR",
      error.message ?? detail ?? `Request failed (${response.status})`,
    );
  }
  return data;
}

export function getMe() {
  return request("/me");
}

export function updateMe(payload) {
  return request("/me", { method: "PUT", body: payload });
}

export function changePassword(payload) {
  return request("/me/password", { method: "PUT", body: payload });
}

export function uploadMyPhoto(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request("/me/photo", { method: "POST", body: formData, isFormData: true });
}

export function getPublicUser(userId) {
  return request(`/users/${userId}`);
}
