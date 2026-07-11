#!/bin/sh
set -eu

config_path="/etc/nginx/conf.d/default.conf"

write_proxy_locations() {
  prefix="$1"
  upstream="$2"

  if [ -z "$upstream" ]; then
    return
  fi

  cat >> "$config_path" <<EOF

  location = ${prefix} {
    return 308 ${prefix}/;
  }

  location ${prefix}/ {
    proxy_pass ${upstream}/;
    proxy_http_version 1.1;
    proxy_ssl_server_name on;
    proxy_set_header Host \$proxy_host;
    proxy_set_header X-Real-IP \$remote_addr;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
    proxy_buffering off;
  }
EOF
}

cat > "$config_path" <<'EOF'
server {
  listen 80;
  server_name _;

  root /usr/share/nginx/html;
  index index.html;

  location /assets/ {
    try_files $uri =404;
    access_log off;
    expires 1y;
    add_header Cache-Control "public, immutable";
  }
EOF

write_proxy_locations "/ai" "${NGINX_AI_PROXY_PASS:-}"
write_proxy_locations "/backend" "${NGINX_BACKEND_PROXY_PASS:-}"

cat >> "$config_path" <<'EOF'

  location / {
    try_files $uri $uri/ /index.html;
  }
}
EOF
