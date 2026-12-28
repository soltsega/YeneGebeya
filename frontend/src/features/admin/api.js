// Reports & admin moderation API calls matching docs/openapi.json.

const settings = {
  baseUrl: "/api/v1",
  getToken: () => null,
};

export function configureAdminApi(options) {
  Object.assign(settings, options);
}

export class AdminApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.name = "AdminApiError";
    this.status = status;
    this.code = code;
  }
}

async function request(path, { method = "GET", query, body } = {}) {
  const url = new URL(`${settings.baseUrl}${path}`, window.location.origin);
  Object.entries(query ?? {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, String(value));
    }
  });

  const headers = { Accept: "application/json" };
  const token = settings.getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new AdminApiError(0, "NETWORK_ERROR", "Could not reach the server.");
  }

  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = data?.error ?? {};
    throw new AdminApiError(
      response.status,
      error.code ?? "UNKNOWN_ERROR",
      error.message ?? `Request failed (${response.status})`,
    );
  }
  return data;
}

export function createReport(payload) {
  return request("/reports", { method: "POST", body: payload });
}

export function listAdminReports(query) {
  return request("/admin/reports", { query });
}

export function getAdminReport(reportId) {
  return request(`/admin/reports/${reportId}`);
}

export function removeReportedContent(reportId, reason) {
  return request(`/admin/reports/${reportId}/remove`, {
    method: "POST",
    body: { reason },
  });
}

export function dismissAdminReport(reportId) {
  return request(`/admin/reports/${reportId}/dismiss`, { method: "POST" });
}

export function listAdminUsers(query) {
  return request("/admin/users", { query });
}

export function suspendAdminUser(userId, payload) {
  return request(`/admin/users/${userId}/suspend`, {
    method: "POST",
    body: payload,
  });
}

export function reinstateAdminUser(userId) {
  return request(`/admin/users/${userId}/reinstate`, { method: "POST" });
}

export function listAdminCategories() {
  return request("/admin/categories");
}

export function addAdminCategory(name) {
  return request("/admin/categories", { method: "POST", body: { name } });
}

export function updateAdminCategory(categoryId, payload) {
  return request(`/admin/categories/${categoryId}`, {
    method: "PUT",
    body: payload,
  });
}

export function listAdminActions(query) {
  return request("/admin/actions", { query });
}
