import apiClient from "./apiClient";

/** Fetch a file from the API (with the login token) and hand it to the browser as a download. */
export async function download(url, params, filename) {
  let res;
  try {
    res = await apiClient.get(url, { params, responseType: "blob" });
  } catch (err) {
    const d = err?.response?.data;
    if (d && typeof d.text === "function") {
      try { err.response.data = JSON.parse(await d.text()); } catch { /* keep as is */ }
    }
    throw err;
  }
  const href = URL.createObjectURL(res.data);
  const a = document.createElement("a");
  a.href = href;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 10000);
}

/** Save text the browser already has (for example a list of temporary passwords). */
export function saveText(text, filename, type = "text/csv") {
  const href = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = href;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 10000);
}
