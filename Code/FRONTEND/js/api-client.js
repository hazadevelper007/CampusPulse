const api = {
  async request(path, options = {}) {
    let response;
    try {
      response = await fetch(CONFIG.API_BASE_URL + path, {
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        ...options,
        body: options.body ? JSON.stringify(options.body) : undefined,
      });
    } catch (error) {
      throw new Error("Cannot reach the server.");
    }

    let data = {};
    try {
      data = await response.json();
    } catch (error) {
      if (response.ok) throw new Error("The server returned an invalid response.");
    }
    if (!response.ok) {
      throw Object.assign(new Error(data.error || "Request failed (" + response.status + ")"), {
        status: response.status,
        fields: data.fields || {},
      });
    }
    return data;
  },
  get: path => api.request(path),
  post: (path, body) => api.request(path, { method: "POST", body: body || {} }),
  put: (path, body) => api.request(path, { method: "PUT", body }),
};
