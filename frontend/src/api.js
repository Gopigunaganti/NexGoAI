const API_URL = "/api/v1";

export async function apiFetch(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    credentials: "include",
  });

  if (response.status === 401 && !path.startsWith("/auth/")) {
    window.dispatchEvent(new Event("nexgoai:unauthorized"));
  }

  return response;
}

export async function responseError(response, fallback) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
  } catch {
    return fallback;
  }
  return fallback;
}
