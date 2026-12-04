/**
 * Public configuration, compiled into the bundle from EXPO_PUBLIC_* variables
 * (see .env.example). Nothing here is secret.
 */
function clean(url: string): string {
  return url.replace(/\/+$/, "");
}

export const config = {
  apiUrl: clean(process.env.EXPO_PUBLIC_ARCHNOVA_API_URL ?? "http://127.0.0.1:8000/api/v1"),
  siteUrl: clean(process.env.EXPO_PUBLIC_ARCHNOVA_SITE_URL ?? "http://127.0.0.1:3100"),
};
