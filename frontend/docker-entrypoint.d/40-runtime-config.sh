#!/bin/sh
set -eu

json_escape() {
  printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

api_base_url="$(json_escape "${VITE_API_BASE_URL:-}")"
backend_url="$(json_escape "${VITE_BACKEND_URL:-}")"

cat > /usr/share/nginx/html/runtime-config.js <<EOF
window.__VPSTUDY_CONFIG__ = {
  VITE_API_BASE_URL: "${api_base_url}",
  VITE_BACKEND_URL: "${backend_url}",
};
EOF
